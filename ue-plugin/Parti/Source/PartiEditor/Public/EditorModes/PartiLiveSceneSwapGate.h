#pragma once

// WP-6 async send + scene-swap gate, C++ mirror (increment 149).
//
// This mirrors parti.sculpt.LiveSceneSwapGate (increment 146)
// decision for decision: one live recompile in flight, further due
// increments queue as pending and *accumulate* (never replace --
// replacing would lose the middle of the drag, these are deltas,
// not absolute positions), only the in-flight sequence may swap
// the scene, duplicate/late/cancelled responses are discarded by
// name and never swap, a rejected/failed response keeps the
// current scene by name and still promotes the pending increment,
// and cancel names the dropped pending amount plus the inverse
// owed for what already swapped -- which grows by name if the
// cancelled in-flight request turns out to have been applied.
//
// Deliberately dependency-free (no CoreMinimal, no UE types) so
// the logic compiles and runs outside the editor: the Python test
// suite builds this header with the host C++ compiler and
// differential-tests it against the Python contract on the same
// scripted inputs, as increment 148 did for the throttle. It is
// still not compiled inside UE, and the EdMode
// does not call it yet -- wiring (send_now on due, swap_scene
// on applied) is the named next step, with drag feel judged
// on Navi's UE 5.8.4
// machine. The gate sends nothing and swaps nothing itself; a
// receipt says send_now / swap_scene, the UE caller does both.
//
// Named divergences from the Python contract, same as 148: Python
// raises ValueError on bad input, UE builds disable exceptions,
// so here bad input returns a receipt whose Status is
// InvalidInput and Error names the cause, and no state is mutated
// (a bad seq/outcome never consumes the in-flight request).
// Python's prose notes become machine-readable fields here
// (bPendingAccumulatedToZero, DroppedPending*, CancelledSeq);
// delta fields follow Python's 6-dp rounding of its ledger so
// the two ledgers agree exactly, not approximately.

#include <cmath>
#include <cstring>
#include <string>

namespace PartiLiveDrag
{

enum class EGateStatus
{
	SendNow,
	QueuedPendingAccumulated,
	NoopZeroDeltaNotSent,
	SwapScene,
	SceneKeptRejected,
	SceneKeptFailed,
	DiscardedStaleResponse,
	DiscardedCancelledResponse,
	Cancelled,
	InvalidInput, // C++-only: Python raises instead, see header
};

inline const char* GateStatusName(EGateStatus Status)
{
	switch (Status)
	{
	case EGateStatus::SendNow: return "send_now";
	case EGateStatus::QueuedPendingAccumulated:
		return "queued_pending_accumulated";
	case EGateStatus::NoopZeroDeltaNotSent:
		return "noop_zero_delta_not_sent";
	case EGateStatus::SwapScene: return "swap_scene";
	case EGateStatus::SceneKeptRejected:
		return "scene_kept_rejected";
	case EGateStatus::SceneKeptFailed: return "scene_kept_failed";
	case EGateStatus::DiscardedStaleResponse:
		return "discarded_stale_response";
	case EGateStatus::DiscardedCancelledResponse:
		return "discarded_cancelled_response";
	case EGateStatus::Cancelled: return "cancelled";
	case EGateStatus::InvalidInput: return "invalid_input";
	}
	return "invalid_input";
}

struct FGateReceipt
{
	EGateStatus Status = EGateStatus::InvalidInput;
	int InFlightSeq = -1;      // -1: none, Python receipt null
	double PendingDelta = 0.0;
	int PendingCount = 0;
	int AppliedSceneSeq = -1;  // -1: none yet
	double AppliedDeltaTotal = 0.0;
	double InverseOwed = 0.0;
	int Submitted = 0;
	int CoalescedPending = 0;
	int DiscardedResponses = 0;
	// Complete/cancel only; submit receipts carry no swap verdict
	// (Python submit receipts have no swap_scene key either).
	bool bHasSwapScene = false;
	bool bSwapScene = false;
	// The caller's to perform, with CoalesceKey = the drag id.
	bool bHasSendNow = false;
	int SendSeq = -1;
	double SendDelta = 0.0;
	// Named states Python carries as prose notes:
	bool bPendingAccumulatedToZero = false;
	double DroppedPendingDelta = 0.0; // cancel only
	int DroppedPendingCount = 0;      // cancel only
	int CancelledSeq = -1; // cancel with a request still flying:
	                       // its outcome is unknown until Complete
	const char* Error = ""; // named cause when InvalidInput
};

class FLiveSceneSwapGate
{
public:
	explicit FLiveSceneSwapGate(const char* InDragId)
		: DragId(InDragId ? InDragId : "")
	{
		bool bAllSpace = true;
		for (char C : DragId)
		{
			if (C != ' ' && C != '\t' && C != '\n' && C != '\r')
				bAllSpace = false;
		}
		if (DragId.empty() || bAllSpace)
		{
			ConstructionError =
				"drag_id must be a non-empty string naming the "
				"drag (it is also the undo coalesce_key)";
		}
	}

	bool IsValid() const { return ConstructionError[0] == '\0'; }
	const std::string& GetDragId() const { return DragId; }

	// Offer one due live increment (delta_since_last_due).
	FGateReceipt Submit(double Delta)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bCancelled)
			return Invalid("cannot submit to cancelled gate; "
				"one gate per drag");
		if (!std::isfinite(Delta))
			return Invalid("delta must be a finite number");
		if (Delta == 0.0)
			return Receipt(EGateStatus::NoopZeroDeltaNotSent);
		++Submitted;
		if (InFlightSeq >= 0)
		{
			PendingDelta = Round6(PendingDelta + Delta);
			++PendingCount;
			if (PendingCount > 1) ++CoalescedPending;
			return Receipt(
				EGateStatus::QueuedPendingAccumulated);
		}
		FGateReceipt R = Receipt(EGateStatus::SendNow);
		Launch(R, Delta);
		return R;
	}

	// Record a backend response; only the in-flight seq may swap.
	// Outcome is the Python vocabulary: applied/rejected/failed.
	FGateReceipt Complete(int Seq, const char* Outcome)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (Seq < 1)
			return Invalid("seq must be a positive int");
		const bool bApplied = Outcome
			&& std::strcmp(Outcome, "applied") == 0;
		const bool bRejected = Outcome
			&& std::strcmp(Outcome, "rejected") == 0;
		const bool bFailed = Outcome
			&& std::strcmp(Outcome, "failed") == 0;
		if (!bApplied && !bRejected && !bFailed)
			return Invalid("outcome must be "
				"applied/rejected/failed; an unclassified "
				"response cannot swap the scene");
		if (Seq == CancelledSeq)
		{
			++DiscardedResponses;
			if (bApplied)
			{
				// Discarding the response does not undo an
				// increment the backend already applied.
				InverseOwed = Round6(
					InverseOwed - CancelledDelta);
			}
			CancelledSeq = -1;
			FGateReceipt R = Receipt(
				EGateStatus::DiscardedCancelledResponse);
			R.bHasSwapScene = true;
			R.bSwapScene = false;
			return R;
		}
		if (Seq != InFlightSeq)
		{
			++DiscardedResponses;
			FGateReceipt R = Receipt(
				EGateStatus::DiscardedStaleResponse);
			R.bHasSwapScene = true;
			R.bSwapScene = false;
			return R;
		}
		const double Delta = InFlightDelta;
		InFlightSeq = -1;
		InFlightDelta = 0.0;
		EGateStatus Status;
		if (bApplied)
		{
			AppliedSceneSeq = Seq;
			AppliedDeltaTotal = Round6(
				AppliedDeltaTotal + Delta);
			Status = EGateStatus::SwapScene;
		}
		else
		{
			// Scene kept by name; the increment was not
			// applied, so the applied total diverges from
			// the hand until a later increment covers it.
			Status = bRejected
				? EGateStatus::SceneKeptRejected
				: EGateStatus::SceneKeptFailed;
		}
		FGateReceipt R = Receipt(Status);
		R.bHasSwapScene = true;
		R.bSwapScene = bApplied;
		PromotePending(R);
		// PromotePending may have launched; refresh the ledger
		// fields it changed without losing the verdict above.
		FillLedger(R);
		return R;
	}

	// Cancel the drag; name what is still owed, honestly.
	FGateReceipt Cancel()
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bCancelled)
			return Invalid("gate already cancelled; one gate "
				"per drag");
		bCancelled = true;
		FGateReceipt R;
		if (PendingCount > 0)
		{
			R.DroppedPendingDelta = Round6(PendingDelta);
			R.DroppedPendingCount = PendingCount;
			PendingDelta = 0.0;
			PendingCount = 0;
		}
		if (InFlightSeq >= 0)
		{
			CancelledSeq = InFlightSeq;
			CancelledDelta = InFlightDelta;
			InFlightSeq = -1;
			InFlightDelta = 0.0;
			R.CancelledSeq = CancelledSeq;
		}
		if (AppliedDeltaTotal != 0.0)
			InverseOwed = Round6(-AppliedDeltaTotal);
		R.Status = EGateStatus::Cancelled;
		R.bHasSwapScene = true;
		R.bSwapScene = false;
		FillLedger(R);
		return R;
	}

private:
	std::string DragId;
	const char* ConstructionError = "";
	int NextSeq = 1;
	int InFlightSeq = -1;
	double InFlightDelta = 0.0;
	double PendingDelta = 0.0;
	int PendingCount = 0;
	bool bCancelled = false;
	int CancelledSeq = -1;
	double CancelledDelta = 0.0;
	int AppliedSceneSeq = -1;
	double AppliedDeltaTotal = 0.0;
	double InverseOwed = 0.0;
	int Submitted = 0;
	int CoalescedPending = 0;
	int DiscardedResponses = 0;

	static double Round6(double V)
	{
		return std::round(V * 1e6) / 1e6;
	}

	void Launch(FGateReceipt& R, double Delta)
	{
		InFlightSeq = NextSeq++;
		InFlightDelta = Delta;
		R.bHasSendNow = true;
		R.SendSeq = InFlightSeq;
		R.SendDelta = Round6(Delta);
		FillLedger(R);
	}

	void PromotePending(FGateReceipt& R)
	{
		if (PendingCount == 0 || PendingDelta == 0.0)
		{
			if (PendingCount > 0)
			{
				// Accumulated to zero: nothing to send,
				// named, not dropped silently.
				R.bPendingAccumulatedToZero = true;
			}
			PendingDelta = 0.0;
			PendingCount = 0;
			return;
		}
		const double Delta = PendingDelta;
		PendingDelta = 0.0;
		PendingCount = 0;
		Launch(R, Delta);
	}

	void FillLedger(FGateReceipt& R) const
	{
		R.InFlightSeq = InFlightSeq;
		R.PendingDelta = Round6(PendingDelta);
		R.PendingCount = PendingCount;
		R.AppliedSceneSeq = AppliedSceneSeq;
		R.AppliedDeltaTotal = Round6(AppliedDeltaTotal);
		R.InverseOwed = Round6(InverseOwed);
		R.Submitted = Submitted;
		R.CoalescedPending = CoalescedPending;
		R.DiscardedResponses = DiscardedResponses;
	}

	FGateReceipt Receipt(EGateStatus Status) const
	{
		FGateReceipt R;
		R.Status = Status;
		FillLedger(R);
		return R;
	}

	FGateReceipt Invalid(const char* Error) const
	{
		FGateReceipt R;
		R.Status = EGateStatus::InvalidInput;
		R.Error = Error;
		FillLedger(R);
		return R;
	}
};

} // namespace PartiLiveDrag
