// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine). Declaration only: the external concept's "complete"
// WebSocket client .cpp is not adopted as code; API names
// (FWebSocketsModule, IWebSocket callbacks, FTSTicker) are verified
// at spike S0/S1. Contract corrections vs the source concept are in
// docs/ue-plugin-skeleton.md (thirteenth concept); the load-bearing
// ones are encoded in this interface so they cannot be lost:
// reconnect budget+backoff, send results never silently dropped,
// unknown actions surfaced, heartbeat + sequence + resync on
// reconnect.
#pragma once

#include "CoreMinimal.h"

class FJsonObject;

// Multicast delegates decouple transport from editor UI/compiler.
DECLARE_MULTICAST_DELEGATE_TwoParams(FPartiOnJsonPatch,
	const TSharedPtr<FJsonObject>& /*Payload*/, int64 /*Seq*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FPartiOnThoughtStream,
	const FString& /*Text*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FPartiOnConnectionState,
	bool /*bConnected*/, const FString& /*Detail*/);
// Unknown actions and parse failures are surfaced, not ignored.
DECLARE_MULTICAST_DELEGATE_TwoParams(FPartiOnProtocolError,
	const FString& /*Action*/, const FString& /*Detail*/);
// Fired after a reconnect: owner must re-send init_session with the
// last known state_version so the backend can resync or reject.
DECLARE_MULTICAST_DELEGATE(FPartiOnResyncRequired);

enum class EPartiSendResult : uint8
{
	Sent,
	Queued,   // offline; will flush on reconnect, UI shows pending
	Rejected  // queue full / not started; caller must tell the user
};

struct FPartiReconnectPolicy
{
	// su2mc lesson: unbounded fixed-interval retry is a self-
	// sustaining busy loop. Budget + exponential backoff + a
	// visible connection state, or no reconnect at all.
	int32 MaxAttempts = 8;
	double InitialDelaySec = 1.0;
	double MaxDelaySec = 30.0;
	double BackoffFactor = 2.0;
};

class PARTICORE_API FPartiWebSocketClient
	: public TSharedFromThis<FPartiWebSocketClient>
{
public:
	// CONTRACT: caller must hold this object in a TSharedPtr before
	// Connect() (AsShared inside callbacks); creating it on the
	// stack and connecting is a crash the type system will not catch.
	void Connect(const FString& Url = TEXT("ws://127.0.0.1:8765/ws/parti"),
		const FPartiReconnectPolicy& Policy = FPartiReconnectPolicy());
	void Disconnect(); // stops reconnect, clears delegates
	bool IsConnected() const;

	// Sends return a result; a user directive is never dropped with
	// only a log line. Envelope carries msg_id/type/action/
	// timestamp/payload plus seq + state_version for ordering and
	// version alignment (patch applied out of order is rejected
	// by the receiver, by name).
	EPartiSendResult SendInitSession(int64 LastKnownStateVersion);
	EPartiSendResult SendUserDirective(const FString& Text,
		const TArray<FString>& SelectedSegmentIds);
	EPartiSendResult SendRollbackSync(int64 StateVersion);
	EPartiSendResult SendCritiqueViewsReady(
		const TArray<FString>& ImagePaths);

	FPartiOnJsonPatch OnJsonPatch;
	FPartiOnThoughtStream OnThoughtStream;
	FPartiOnConnectionState OnConnectionState;
	FPartiOnProtocolError OnProtocolError;
	FPartiOnResyncRequired OnResyncRequired;

private:
	// Heartbeat: ping on the ticker; missed pongs count as a
	// disconnect and enter the same budgeted reconnect path.
	// (Interval/threshold set at S1 against the real backend.)
};
