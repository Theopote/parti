#pragma once

// WP-6 live-drag recompile throttle, C++ mirror (increment 148).
//
// This mirrors parti.sculpt.LiveRecompileThrottle (increment 141)
// decision for decision: leading edge due immediately, interval /
// unchanged / would-collapse suppressions named, trailing edge at
// Finish always dues the final position, Cancel names the inverse
// a live-sending caller owes. A due caller sends
// DeltaSinceLastDue, never the absolute delta again (that would
// double-apply).
//
// Deliberately dependency-free (no CoreMinimal, no UE types) so
// the logic compiles and runs outside the editor: the Python test
// suite builds this header with the host C++ compiler and
// differential-tests it against the Python contract on the same
// scripted inputs. That is the first Parti C++ that is compiled
// anywhere; it is still not compiled inside UE. Since increment
// 151 the EdMode calls it through the composed pipeline (offer
// on MouseMove, send_now on due, swap on applied), with drag
// feel judged on Navi's UE 5.8.4 machine.
//
// One named divergence from the Python contract: Python raises
// ValueError on bad input, UE builds disable exceptions, so here
// bad input returns a receipt whose Status is InvalidInput and
// Error names the cause, and no state is mutated. Delta fields
// are raw doubles; Python rounds its receipt fields to 6 dp for
// display, decisions use the same unrounded comparisons.

#include <cmath>

namespace PartiLiveDrag
{

enum class EThrottleStatus
{
	Due,
	SuppressedWouldCollapse,
	SuppressedUnchangedDelta,
	SuppressedInterval,
	DueFinal,
	NotNeededAlreadyDue,
	Cancelled,
	InvalidInput, // C++-only: Python raises instead, see header
};

inline const char* ThrottleStatusName(EThrottleStatus Status)
{
	switch (Status)
	{
	case EThrottleStatus::Due: return "due";
	case EThrottleStatus::SuppressedWouldCollapse:
		return "suppressed_would_collapse";
	case EThrottleStatus::SuppressedUnchangedDelta:
		return "suppressed_unchanged_delta";
	case EThrottleStatus::SuppressedInterval:
		return "suppressed_interval";
	case EThrottleStatus::DueFinal: return "due_final";
	case EThrottleStatus::NotNeededAlreadyDue:
		return "not_needed_already_due";
	case EThrottleStatus::Cancelled: return "cancelled";
	case EThrottleStatus::InvalidInput: return "invalid_input";
	}
	return "invalid_input";
}

struct FThrottleReceipt
{
	EThrottleStatus Status = EThrottleStatus::InvalidInput;
	bool bDue = false;
	double NowMs = 0.0;
	double Delta = 0.0;
	double DeltaSinceLastDue = 0.0;
	double LastDueDelta = 0.0;
	double NextDueAtMs = -1.0; // -1: none, Python receipt null
	int Offered = 0;
	int DueCount = 0;
	int SuppressedCount = 0;
	// Cancel only: what a caller that actually sent the due live
	// increments owes to restore the pre-drag recipe.
	double LiveDeltaAlreadyDue = 0.0;
	double InverseDeltaNeeded = 0.0;
	const char* Error = ""; // named cause when InvalidInput
};

class FLiveRecompileThrottle
{
public:
	FLiveRecompileThrottle(double InMinIntervalMs,
		double InMinDeltaChange = 0.0)
		: MinIntervalMs(InMinIntervalMs)
		, MinDeltaChange(InMinDeltaChange)
	{
		if (!std::isfinite(MinIntervalMs) || MinIntervalMs <= 0.0)
		{
			ConstructionError =
				"min_interval_ms must be > 0; a zero interval is "
				"unthrottled recompilation, say so by not using "
				"a throttle";
		}
		else if (!std::isfinite(MinDeltaChange)
			|| MinDeltaChange < 0.0)
		{
			ConstructionError = "min_delta_change must be >= 0";
		}
	}

	bool IsValid() const { return ConstructionError[0] == '\0'; }

	FThrottleReceipt Offer(double NowMs, double Delta,
		bool bWouldCollapse = false)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bFinished)
			return Invalid("cannot offer to a finished throttle; "
				"one throttle per drag");
		if (const char* Err = CheckNowAndDelta(NowMs, Delta))
			return Invalid(Err);
		++Offered;
		if (bWouldCollapse)
		{
			++SuppressedCount;
			return Receipt(
				EThrottleStatus::SuppressedWouldCollapse,
				false, NowMs, Delta);
		}
		if (std::abs(Delta - LastDueDelta) <= MinDeltaChange)
		{
			++SuppressedCount;
			return Receipt(
				EThrottleStatus::SuppressedUnchangedDelta,
				false, NowMs, Delta);
		}
		if (bHasDue && NowMs - LastDueAtMs < MinIntervalMs)
		{
			++SuppressedCount;
			FThrottleReceipt R = Receipt(
				EThrottleStatus::SuppressedInterval,
				false, NowMs, Delta);
			R.NextDueAtMs = LastDueAtMs + MinIntervalMs;
			return R;
		}
		LastDueAtMs = NowMs;
		bHasDue = true;
		FThrottleReceipt R = Receipt(EThrottleStatus::Due,
			true, NowMs, Delta);
		LastDueDelta = Delta;
		++DueCount;
		R.DueCount = DueCount;
		R.LastDueDelta = LastDueDelta;
		return R;
	}

	// Trailing edge: the final position is never throttled away.
	FThrottleReceipt Finish(double NowMs, double Delta,
		bool bWouldCollapse = false)
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bFinished)
			return Invalid("throttle already finished; one "
				"throttle per drag");
		if (const char* Err = CheckNowAndDelta(NowMs, Delta))
			return Invalid(Err);
		bFinished = true;
		if (bWouldCollapse)
		{
			++SuppressedCount;
			return Receipt(
				EThrottleStatus::SuppressedWouldCollapse,
				false, NowMs, Delta);
		}
		if (Delta == LastDueDelta)
			return Receipt(EThrottleStatus::NotNeededAlreadyDue,
				false, NowMs, Delta);
		FThrottleReceipt R = Receipt(EThrottleStatus::DueFinal,
			true, NowMs, Delta);
		LastDueDelta = Delta;
		LastDueAtMs = NowMs;
		bHasDue = true;
		++DueCount;
		R.DueCount = DueCount;
		R.LastDueDelta = LastDueDelta;
		return R;
	}

	// Name the inverse a live-sending caller owes on cancel. The
	// throttle sent nothing itself; a caller that sent nothing
	// owes nothing.
	FThrottleReceipt Cancel()
	{
		if (!IsValid()) return Invalid(ConstructionError);
		if (bFinished)
			return Invalid("throttle already finished; one "
				"throttle per drag");
		bFinished = true;
		FThrottleReceipt R;
		R.Status = EThrottleStatus::Cancelled;
		R.LiveDeltaAlreadyDue = LastDueDelta;
		R.InverseDeltaNeeded = -LastDueDelta;
		R.Offered = Offered;
		R.DueCount = DueCount;
		R.SuppressedCount = SuppressedCount;
		return R;
	}

private:
	double MinIntervalMs;
	double MinDeltaChange;
	const char* ConstructionError = "";
	bool bHasNow = false;
	double LastNowMs = 0.0;
	bool bHasDue = false;
	double LastDueAtMs = 0.0;
	double LastDueDelta = 0.0; // drag baseline: nothing sent
	bool bFinished = false;
	int Offered = 0;
	int DueCount = 0;
	int SuppressedCount = 0;

	const char* CheckNowAndDelta(double NowMs, double Delta)
	{
		if (!std::isfinite(NowMs))
			return "now_ms must be a finite number";
		if (bHasNow && NowMs < LastNowMs)
			return "now_ms went backwards; timestamps must be "
				"monotonic, a wall clock that jumps cannot "
				"drive the throttle";
		if (!std::isfinite(Delta))
			return "delta must be a finite number";
		LastNowMs = NowMs;
		bHasNow = true;
		return nullptr;
	}

	FThrottleReceipt Receipt(EThrottleStatus Status, bool bDue,
		double NowMs, double Delta) const
	{
		FThrottleReceipt R;
		R.Status = Status;
		R.bDue = bDue;
		R.NowMs = NowMs;
		R.Delta = Delta;
		R.DeltaSinceLastDue = Delta - LastDueDelta;
		R.LastDueDelta = LastDueDelta;
		R.Offered = Offered;
		R.DueCount = DueCount;
		R.SuppressedCount = SuppressedCount;
		return R;
	}

	FThrottleReceipt Invalid(const char* Error) const
	{
		FThrottleReceipt R;
		R.Status = EThrottleStatus::InvalidInput;
		R.Error = Error;
		R.Offered = Offered;
		R.DueCount = DueCount;
		R.SuppressedCount = SuppressedCount;
		return R;
	}
};

} // namespace PartiLiveDrag
