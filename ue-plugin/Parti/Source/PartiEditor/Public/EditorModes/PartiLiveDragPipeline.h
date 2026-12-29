#pragma once

// WP-6 live-drag pipeline, C++ mirror (increment 150).
//
// This mirrors parti.sculpt.LiveDragPipeline (increment 147),
// composing the throttle mirror (148) and the scene-swap gate
// mirror (149) with one reconciled ledger per drag:
//
//   hand = applied + in_flight + pending + uncommitted
//   uncommitted = throttle_remainder + lost_delta
//
// A due increment the backend rejects/fails is not absorbed into
// the next due increment (that one is delta_since_last_due only,
// so the hand's final position would silently never be reached):
// Finish re-covers the lost amount as a named
// divergence_correction, and if the correction itself is
// rejected the loss reappears by name. Finish while a response
// is in flight or pending is finished_awaiting_responses, never
// drag-complete. Cancel reports the gate's single applied-based
// inverse_owed; the throttle's due-based inverse over the same
// drag is an upper bound and must NOT be added to it.
//
// Deliberately dependency-free (only the two sibling headers) so
// the logic compiles and runs outside the editor: the Python
// test suite builds this header with the host C++ compiler and
// differential-tests it against the Python contract on the same
// scripted drags. It is still not compiled inside UE.
// Since increment 151 the EdMode wires it (offer on MouseMove,
// send_now on due, swap_scene on applied, finish on release,
// cancel+inverse on Esc), with drag feel judged on Navi's
// UE 5.8.4 machine. The
// pipeline sends nothing and swaps nothing itself; a receipt
// says send_now / swap_scene, the UE caller does both, with
// CoalesceKey = the drag id.
//
// Named divergences from the Python contract, same as 148/149:
// Python raises ValueError on bad input, UE builds disable
// exceptions, so here bad input returns a receipt whose Status
// is InvalidInput and Error names the cause, and no state is
// mutated (a bad offer/finish does not finish the pipeline, a
// bad seq/outcome never consumes the in-flight request).
// Python's prose notes become machine-readable fields
// (bDivergenceCorrectionSubmitted, bFinalPositionReached /
// bFinalPositionNotReached, bCancelledInFlightUnknown,
// ThrottleInverseUpperBound); ledger fields follow Python's
// 6-dp rounding so the two ledgers agree exactly.

#include "PartiLiveDragThrottle.h"
#include "PartiLiveSceneSwapGate.h"

#include <map>

namespace PartiLiveDrag
{

enum class EPipelineStatus
{
	DueSubmitted,
	DueQueuedPending,
	SuppressedNamed,
	SwapScene,
	SceneKeptRejected,
	SceneKeptFailed,
	DiscardedStaleResponse,
	DiscardedCancelledResponse,
	FinishedAwaitingResponses,
	FinishedDrained,
	Cancelled,
	InvalidInput, // C++-only: Python raises instead, see header
};

inline const char* PipelineStatusName(EPipelineStatus Status)
{
	switch (Status)
	{
	case EPipelineStatus::DueSubmitted: return "due_submitted";
	case EPipelineStatus::DueQueuedPending:
		return "due_queued_pending";
	case EPipelineStatus::SuppressedNamed:
		return "suppressed_named";
	case EPipelineStatus::SwapScene: return "swap_scene";
	case EPipelineStatus::SceneKeptRejected:
		return "scene_kept_rejected";
	case EPipelineStatus::SceneKeptFailed:
		return "scene_kept_failed";
	case EPipelineStatus::DiscardedStaleResponse:
		return "discarded_stale_response";
	case EPipelineStatus::DiscardedCancelledResponse:
		return "discarded_cancelled_response";
	case EPipelineStatus::FinishedAwaitingResponses:
		return "finished_awaiting_responses";
	case EPipelineStatus::FinishedDrained:
		return "finished_drained";
	case EPipelineStatus::Cancelled: return "cancelled";
	case EPipelineStatus::InvalidInput: return "invalid_input";
	}
	return "invalid_input";
}

struct FPipelineReceipt
{
	EPipelineStatus Status = EPipelineStatus::InvalidInput;
	// The one reconciled ledger, Python field for field.
	double HandDelta = 0.0;
	double AppliedDeltaTotal = 0.0;
	double InFlightDelta = 0.0;
	double PendingDelta = 0.0;
	double UncommittedDelta = 0.0;
	double ThrottleRemainder = 0.0;
	double LostDelta = 0.0;
	int CorrectionsSubmitted = 0;
	// The caller's to perform, CoalesceKey = the drag id.
	bool bHasSendNow = false;
	int SendSeq = -1;
	double SendDelta = 0.0;
	// Swap verdict complete-only, inverse complete/cancel
	// (Python offer/finish receipts have neither key, and
	// its cancel receipt has inverse_owed but no swap_scene;
	// the nested gate receipt carries that verdict).
	bool bHasSwapScene = false;
	bool bSwapScene = false;
	bool bHasInverseOwed = false;
	double InverseOwed = 0.0;
	// Complete/finish only.
	bool bHasDrained = false;
	bool bDrained = false;
	// Sub-receipt statuses, named like Python's nested dicts:
	// throttle on offer/finish/cancel; gate on due offers,
	// complete, cancel, and up to two on finish (trailing edge
	// then divergence correction, in that order).
	bool bHasThrottleStatus = false;
	EThrottleStatus ThrottleStatus =
		EThrottleStatus::InvalidInput;
	int GateStatusCount = 0;
	EGateStatus GateStatuses[2] = {EGateStatus::InvalidInput,
		EGateStatus::InvalidInput};
	// Named states Python carries as prose notes:
	bool bDivergenceCorrectionSubmitted = false; // this finish
	bool bFinalPositionReached = false;  // drained after finish
	bool bFinalPositionNotReached = false;
	bool bCancelledInFlightUnknown = false; // cancel only
	double ThrottleInverseUpperBound = 0.0; // cancel only:
		// due-based, over the same drag; never add to
		// InverseOwed (that double-counts)
	const char* Error = ""; // named cause when InvalidInput
};

class FLiveDragPipeline
{
public:
	FLiveDragPipeline(const char* InDragId,
		double InMinIntervalMs, double InMinDeltaChange = 0.0)
		: Throttle(InMinIntervalMs, InMinDeltaChange)
		, Gate(InDragId)
	{
		// Python constructs the throttle first, so its error
		// is named before a blank drag_id.
		if (!Throttle.IsValid())
		{
			// Re-run the throttle's own validation through a
			// probe offer on a copy would mutate; instead
			// restate by checking the same conditions.
			ConstructionError =
				(!std::isfinite(InMinIntervalMs)
					|| InMinIntervalMs <= 0.0)
				? "min_interval_ms must be > 0; a zero "
				  "interval is unthrottled recompilation, "
				  "say so by not using a throttle"
				: "min_delta_change must be >= 0";
		}
		else if (!Gate.IsValid())
		{
			ConstructionError =
				"drag_id must be a non-empty string naming "
				"the drag (it is also the undo coalesce_key)";
		}
	}

	bool IsValid() const { return ConstructionError[0] == '\0'; }
	const std::string& GetDragId() const
	{
		return Gate.GetDragId();
	}

	FPipelineReceipt Offer(double NowMs, double Delta,
		bool bWouldCollapse = false)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bCancelled)
			return Invalid("cannot offer to cancelled "
				"pipeline; one pipeline per drag");
		if (bFinished)
			return Invalid("cannot offer after finish; one "
				"pipeline per drag");
		const FThrottleReceipt T =
			Throttle.Offer(NowMs, Delta, bWouldCollapse);
		if (T.Status == EThrottleStatus::InvalidInput)
			return Invalid(T.Error);
		HandDelta = T.Delta;
		LastDueDelta = T.LastDueDelta;
		FPipelineReceipt R;
		R.bHasThrottleStatus = true;
		R.ThrottleStatus = T.Status;
		if (!T.bDue)
		{
			R.Status = EPipelineStatus::SuppressedNamed;
			FillLedger(R);
			return R;
		}
		const FGateReceipt G = Submit(T.DeltaSinceLastDue);
		R.GateStatusCount = 1;
		R.GateStatuses[0] = G.Status;
		FillSendNow(R, G);
		R.Status = G.bHasSendNow
			? EPipelineStatus::DueSubmitted
			: EPipelineStatus::DueQueuedPending;
		FillLedger(R);
		return R;
	}

	FPipelineReceipt Complete(int Seq, const char* Outcome)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		const FGateReceipt G = Gate.Complete(Seq, Outcome);
		if (G.Status == EGateStatus::InvalidInput)
			return Invalid(G.Error);
		RefreshGate(G);
		// The gate status is the authority: only a consumed
		// in-flight seq leaves the sent ledger. A discarded
		// duplicate/late response must not double-count.
		if (G.Status == EGateStatus::SwapScene
			|| G.Status == EGateStatus::SceneKeptRejected
			|| G.Status == EGateStatus::SceneKeptFailed)
		{
			Sent.erase(Seq);
		}
		if (G.bHasSendNow) Sent[G.SendSeq] = G.SendDelta;
		FPipelineReceipt R;
		R.Status = MapGateStatus(G.Status);
		R.GateStatusCount = 1;
		R.GateStatuses[0] = G.Status;
		R.bHasSwapScene = true;
		R.bSwapScene = G.bSwapScene;
		R.bHasInverseOwed = true;
		R.InverseOwed = G.InverseOwed;
		FillSendNow(R, G);
		FillLedger(R);
		R.bHasDrained = true;
		R.bDrained = Sent.empty() && G.PendingCount == 0;
		if (bFinished && R.bDrained)
		{
			if (R.LostDelta == 0.0)
				R.bFinalPositionReached = true;
			else
				R.bFinalPositionNotReached = true;
		}
		return R;
	}

	FPipelineReceipt Finish(double NowMs, double Delta,
		bool bWouldCollapse = false)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bCancelled)
			return Invalid("cannot finish cancelled "
				"pipeline");
		const FThrottleReceipt T =
			Throttle.Finish(NowMs, Delta, bWouldCollapse);
		if (T.Status == EThrottleStatus::InvalidInput)
			return Invalid(T.Error);
		bFinished = true;
		HandDelta = T.Delta;
		LastDueDelta = T.LastDueDelta;
		FPipelineReceipt R;
		R.bHasThrottleStatus = true;
		R.ThrottleStatus = T.Status;
		if (T.bDue)
		{
			const FGateReceipt G =
				Submit(T.DeltaSinceLastDue);
			R.GateStatuses[R.GateStatusCount++] = G.Status;
			FillSendNow(R, G);
		}
		// Re-cover whatever due increments were
		// rejected/failed: the absolute final position is
		// the contract. A would-collapse final position
		// gets no correction -- it cannot exist.
		FPipelineReceipt Probe;
		FillLedger(Probe);
		const double Lost = Probe.LostDelta;
		if (Lost != 0.0 && !bWouldCollapse)
		{
			const FGateReceipt G = Submit(Lost);
			R.GateStatuses[R.GateStatusCount++] = G.Status;
			++CorrectionsSubmitted;
			R.bDivergenceCorrectionSubmitted = true;
			if (!R.bHasSendNow) FillSendNow(R, G);
		}
		FillLedger(R);
		R.bHasDrained = true;
		R.bDrained = Sent.empty() && PendingCount() == 0;
		R.Status = R.bDrained
			? EPipelineStatus::FinishedDrained
			: EPipelineStatus::FinishedAwaitingResponses;
		return R;
	}

	FPipelineReceipt Cancel()
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bFinished)
			return Invalid("cannot cancel finished "
				"pipeline; finish already committed the "
				"final position");
		const FThrottleReceipt T = Throttle.Cancel();
		if (T.Status == EThrottleStatus::InvalidInput)
			return Invalid(T.Error);
		const FGateReceipt G = Gate.Cancel();
		if (G.Status == EGateStatus::InvalidInput)
			return Invalid(G.Error);
		RefreshGate(G);
		bCancelled = true;
		Sent.clear();
		FPipelineReceipt R;
		R.Status = EPipelineStatus::Cancelled;
		R.bHasThrottleStatus = true;
		R.ThrottleStatus = T.Status;
		R.ThrottleInverseUpperBound = T.InverseDeltaNeeded;
		R.GateStatusCount = 1;
		R.GateStatuses[0] = G.Status;
		R.bHasInverseOwed = true;
		R.InverseOwed = G.InverseOwed;
		R.bCancelledInFlightUnknown = G.CancelledSeq >= 0;
		FillLedger(R);
		return R;
	}

private:
	FLiveRecompileThrottle Throttle;
	FLiveSceneSwapGate Gate;
	const char* ConstructionError = "";
	double HandDelta = 0.0;
	double LastDueDelta = 0.0;
	std::map<int, double> Sent; // seq -> delta, in-flight only
	bool bFinished = false;
	bool bCancelled = false;
	int CorrectionsSubmitted = 0;
	// Gate ledger snapshot for PendingCount outside a gate
	// receipt (finish's drained check); refreshed on submit.
	int LastGatePendingCount = 0;

	int PendingCount() const { return LastGatePendingCount; }

	static double Round6(double V)
	{
		return std::round(V * 1e6) / 1e6;
	}

	static EPipelineStatus MapGateStatus(EGateStatus Status)
	{
		switch (Status)
		{
		case EGateStatus::SwapScene:
			return EPipelineStatus::SwapScene;
		case EGateStatus::SceneKeptRejected:
			return EPipelineStatus::SceneKeptRejected;
		case EGateStatus::SceneKeptFailed:
			return EPipelineStatus::SceneKeptFailed;
		case EGateStatus::DiscardedStaleResponse:
			return EPipelineStatus::DiscardedStaleResponse;
		case EGateStatus::DiscardedCancelledResponse:
			return EPipelineStatus::
				DiscardedCancelledResponse;
		default:
			return EPipelineStatus::InvalidInput;
		}
	}

	void RefreshGate(const FGateReceipt& G)
	{
		AppliedDeltaTotal = G.AppliedDeltaTotal;
		PendingDelta = G.PendingDelta;
		LastGatePendingCount = G.PendingCount;
	}

	FGateReceipt Submit(double Delta)
	{
		const FGateReceipt G = Gate.Submit(Delta);
		RefreshGate(G);
		if (G.bHasSendNow) Sent[G.SendSeq] = G.SendDelta;
		return G;
	}

	static void FillSendNow(FPipelineReceipt& R,
		const FGateReceipt& G)
	{
		if (!G.bHasSendNow) return;
		R.bHasSendNow = true;
		R.SendSeq = G.SendSeq;
		R.SendDelta = G.SendDelta;
	}

	void FillLedger(FPipelineReceipt& R) const
	{
		double InFlight = 0.0;
		for (const auto& Pair : Sent) InFlight += Pair.second;
		// Applied/pending mirror the gate's own ledger,
		// refreshed from every gate receipt (RefreshGate).
		R.HandDelta = Round6(HandDelta);
		R.AppliedDeltaTotal = Round6(AppliedDeltaTotal);
		R.InFlightDelta = Round6(InFlight);
		R.PendingDelta = Round6(PendingDelta);
		R.UncommittedDelta = Round6(HandDelta
			- AppliedDeltaTotal - InFlight - PendingDelta);
		R.ThrottleRemainder =
			Round6(HandDelta - LastDueDelta);
		R.LostDelta =
			Round6(R.UncommittedDelta - R.ThrottleRemainder);
		R.CorrectionsSubmitted = CorrectionsSubmitted;
	}

	FPipelineReceipt Invalid(const char* Error) const
	{
		FPipelineReceipt R;
		R.Status = EPipelineStatus::InvalidInput;
		R.Error = Error;
		FillLedger(R);
		return R;
	}

	// Gate ledger mirrors, refreshed from every gate receipt
	// (the gate exposes no const getters by design in 149).
	double AppliedDeltaTotal = 0.0;
	double PendingDelta = 0.0;
};

} // namespace PartiLiveDrag
