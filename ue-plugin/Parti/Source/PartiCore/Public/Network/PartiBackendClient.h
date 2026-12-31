#pragma once

#include "CoreMinimal.h"
#include "Data/PartiHybridTypes.h"
#include "Data/PartiSitePolygonTypes.h"
#include "Interfaces/IHttpRequest.h"

DECLARE_DELEGATE_ThreeParams(FOnPartiSceneReceived, bool /*bSuccess*/, const FPartiHybridScene& /*Scene*/, const FString& /*ErrorMessage*/);
DECLARE_DELEGATE_TwoParams(FOnPartiTextReceived, bool /*bSuccess*/, const FString& /*SummaryText*/);
/** Increment 220: session state export. StateJson is the
 *  backend's state document serialized verbatim (empty on
 *  failure, with the backend detail named in Message --
 *  an unknown session is a named 404, never an empty
 *  document presented as a saved session). */
DECLARE_DELEGATE_ThreeParams(FOnPartiSessionStateReceived, bool /*bSuccess*/, const FString& /*StateJson*/, const FString& /*Message*/);
/** Increment 220: session state restore. bLiveSessionConflict
 *  is true only for the backend's named 409 (same id already
 *  live, untouched); overwriting it requires a second,
 *  explicit architect confirmation with
 *  bReplaceExisting=true -- this client never retries a
 *  conflict on its own. */
DECLARE_DELEGATE_FourParams(FOnPartiSessionRestoreReceived, bool /*bSuccess*/, bool /*bLiveSessionConflict*/, int32 /*RestoredVersion*/, const FString& /*Message*/);
/** Increment 183: panel dropdown options served by /health
 *  from the backend registries (single source; the panel no
 *  longer hardcodes these lists). An empty array means the
 *  backend did not provide that list -- the panel keeps its
 *  named offline default and says so, never invents options. */
struct FPartiPanelOptions
{
	TArray<FString> Programs;
	TArray<FString> Typologies;
	TArray<FString> Styles;
	TArray<FString> Layouts;
	TArray<FString> FormPresets;
	TArray<FString> RoofForms;
};
struct FPartiCandidateInfo
{
	FString CandidateId;
	FString Strategy;
	FString Typology;
	FString StyleId;
	FString MasterplanLayout;
	FString Rationale;
	double FloorAreaM2 = 0.0;
	int32 UnmetAdjacencies = 0;
	int32 DegradationCount = 0;
};
DECLARE_DELEGATE_ThreeParams(FOnPartiHealthReceived, bool /*bSuccess*/, const FString& /*SummaryText*/, const FPartiPanelOptions& /*Options*/);
DECLARE_DELEGATE_ThreeParams(FOnPartiCandidatesReceived, bool /*bSuccess*/, const TArray<FPartiCandidateInfo>& /*Candidates*/, const FString& /*SummaryOrError*/);
/** Increment 165: critique report text plus the proposals array
 *  serialized verbatim (empty when the response carried no
 *  proposals field -- named in the text, never silently
 *  dropped). Proposals are confirm-gated: receiving them
 *  applies nothing; only an explicit architect confirmation
 *  through RequestCritiqueApply may act on one. */
DECLARE_DELEGATE_ThreeParams(FOnPartiCritiqueReceived, bool /*bSuccess*/, const FString& /*ReportText*/, const FString& /*ProposalsJson*/);
DECLARE_DELEGATE_ThreeParams(FOnPartiEnvelopeReceived, bool /*bSuccess*/, const FPartiBuildableEnvelope& /*Envelope*/, const FString& /*ErrorMessage*/);
DECLARE_DELEGATE_ThreeParams(FOnPartiCamerasReceived, bool /*bSuccess*/, const TArray<FPartiCameraView>& /*Views*/, const FString& /*ErrorMessage*/);
/** WP-6 form compile: scene plus the exact compiled recipe JSON (empty
 *  when an older backend did not return one -- named, not invented). */
DECLARE_DELEGATE_FiveParams(FOnPartiFormCompileReceived, bool /*bSuccess*/, const FPartiHybridScene& /*Scene*/, const FString& /*RecipeJson*/, const FString& /*HandlesJson*/, const FString& /*ErrorMessage*/);
/** WP-6 sculpt round trip: bSuccess is transport+parse only; Status is
 *  the backend receipt status (applied/rejected/noop). A rejected or
 *  HandlesJson is the sculpt_handles manifest for the recipe the
 *  caller now holds (anchors pre-converted to UE cm by the backend;
 *  empty from an older backend, named by the caller). A rejected or
 *  noop batch carries no scene and the untouched recipe -- the caller
 *  must not apply the scene unless Status == "applied". Message joins
 *  the receipt notes and degradation details verbatim. */
DECLARE_DELEGATE_SixParams(FOnPartiSculptReceived, bool /*bSuccess*/, const FString& /*Status*/, const FString& /*RecipeJson*/, const FString& /*HandlesJson*/, const FPartiHybridScene& /*Scene*/, const FString& /*Message*/);

/** Localhost HTTP client talking to parti.server (127.0.0.1:18765). */
class PARTICORE_API FPartiBackendClient
{
public:
	/** Create an HTTP request that bypasses system proxy (e.g. Clash/VPN) for 127.0.0.1/localhost. */
	static TSharedRef<IHttpRequest, ESPMode::ThreadSafe> CreateLocalAwareRequest(const FString& Url);

	/** Increment 182: per-launch backend token. The panel
	 *  generates a random token when it launches the backend,
	 *  passes it to the child via the PARTI_BACKEND_TOKEN
	 *  environment variable (never the command line), and
	 *  every loopback request then carries X-Parti-Token.
	 *  Empty (backend started manually) sends no header --
	 *  the backend names that state in /health instead of
	 *  pretending to authenticate local processes. The
	 *  token is never logged or shown in the panel. */
	static void SetBackendToken(const FString& Token);
	static bool HasBackendToken();
	// Increment 158: ExternalAssetMappingText is the panel's
	// WP-9 mapping text ("semantic = /Game/..." per line).
	// Empty sends no mapping field (payload unchanged);
	// malformed text fails the callback by name and sends
	// nothing; parsed text rides as external_asset_mapping.
	static void RequestSingleBuilding(
		const FString& BackendUrl,
		const FString& ExampleName,
		const FString& Typology,
		const FString& StyleId,
		int32 Seed,
		FOnPartiSceneReceived OnComplete,
		const FString& ExternalAssetMappingText = FString());

	static void RequestFormRecipeCompile(
		const FString& BackendUrl,
		const FString& PresetName,
		const FString& StyleId,
		const FString& RoofFormOverride,
		FOnPartiFormCompileReceived OnComplete,
		const FString& ExternalAssetMappingText = FString());

	/** WP-6: one face/move/rotate drag on a recipe node via
	 *  POST /v1/form/sculpt. RecipeJson is the recipe object returned
	 *  by the last form compile / sculpt response, sent back verbatim;
	 *  the backend owns all drag semantics (locks, collapse rejection,
	 *  snap) -- this client never clamps or pre-validates the delta.
	 *  Increment 161: ExternalAssetMappingText rides along like
	 *  the compile requests (empty = no field, malformed = named
	 *  refusal, nothing sent); without it the sculpt recompile
	 *  silently dropped declared external materials on drag. */
	static void RequestFormSculpt(
		const FString& BackendUrl,
		const FString& RecipeJson,
		const FString& NodeId,
		const FString& Handle,
		double Delta,
		const TArray<FString>& LockedNodeIds,
		double SnapM,
		FOnPartiSculptReceived OnComplete,
		const FString& ExternalAssetMappingText = FString());

	static void RequestMasterplan(
		const FString& BackendUrl,
		const FString& Layout,
		const FString& StyleFamily,
		float SiteWidthM,
		float SiteDepthM,
		int32 Seed,
		FOnPartiSceneReceived OnComplete,
		const FString& OptionalTerrainJson = FString(),
		const FString& OptionalNeighborsJson = FString(),
		const FString& ExternalAssetMappingText = FString());

	static void RequestCameraPlan(
		const FString& BackendUrl,
		const FString& VolumesJson,
		const FString& OptionalNeighborsJson,
		const FString& StreetEdge,
		FOnPartiCamerasReceived OnComplete);

	static void RequestDesignFromPrompt(
		const FString& BackendUrl,
		const FString& Prompt,
		const FString& SessionId,
		int32 Seed,
		FOnPartiSceneReceived OnComplete,
		const FString& ExternalAssetMappingText = FString());

	static void RequestHealthCheck(
		const FString& BackendUrl,
		FOnPartiHealthReceived OnComplete);

	static void RequestRollback(
		const FString& BackendUrl,
		const FString& SessionId,
		int32 TargetVersion,
		FOnPartiSceneReceived OnComplete);

	static void RequestCandidatesSummary(
		const FString& BackendUrl,
		const FString& ExampleName,
		int32 Seed,
		FOnPartiTextReceived OnComplete);

	static void RequestLockElement(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& ElementId,
		const FString& Kind,
		const FString& PinnedValue,
		FOnPartiTextReceived OnComplete);

	static void RequestUnlockElement(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& ElementId,
		FOnPartiTextReceived OnComplete);

	/** Increment 220: export the session state document via
	 *  POST /v1/session/export so the panel can persist it
	 *  across a backend restart. Empty SessionId fails by
	 *  name and sends nothing. */
	static void RequestSessionExport(
		const FString& BackendUrl,
		const FString& SessionId,
		FOnPartiSessionStateReceived OnComplete);

	/** Increment 220: restore an exported state document via
	 *  POST /v1/session/restore. StateJson must parse as a
	 *  JSON object client-side or the call fails by name and
	 *  sends nothing; schema validation stays with the
	 *  backend. bReplaceExisting is sent verbatim -- the
	 *  panel sets it only after the architect explicitly
	 *  confirms overwriting the live session. */
	static void RequestSessionRestore(
		const FString& BackendUrl,
		const FString& StateJson,
		bool bReplaceExisting,
		FOnPartiSessionRestoreReceived OnComplete);

	static void RequestDesignCandidates(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& Prompt,
		const FString& StyleId,
		const FString& Typology,
		bool bIsMasterplan,
		const FString& MasterplanLayout,
		int32 Seed,
		FOnPartiCandidatesReceived OnComplete);

	static void RequestSelectCandidate(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& Prompt,
		const FString& StyleId,
		const FString& Typology,
		bool bIsMasterplan,
		const FString& MasterplanLayout,
		int32 Seed,
		const FString& SelectedCandidateId,
		const FString& SelectionReason,
		FOnPartiSceneReceived OnComplete);

	static void RequestCritique(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& SceneName,
		const FString& Typology,
		const FString& StyleId,
		const FString& CapturePath,
		FOnPartiCritiqueReceived OnComplete);

	/** Increment 165: apply ONE critique proposal via
	 *  POST /v1/critique/apply. The confirmation gate is
	 *  mirrored client-side: bConfirmedByArchitect=false
	 *  fails by name and sends nothing (the panel button
	 *  click is the confirmation act; this client never
	 *  auto-confirms). Unknown actions and malformed
	 *  ArgsJson likewise fail by name, nothing sent.
	 *  ExternalAssetMappingText rides along like the other
	 *  scene requests (increment 160 server side). */
	static void RequestCritiqueApply(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& Action,
		const FString& ArgsJson,
		const FString& Prompt,
		const FString& Typology,
		const FString& StyleId,
		int32 Seed,
		bool bConfirmedByArchitect,
		FOnPartiSceneReceived OnComplete,
		const FString& ExternalAssetMappingText = FString());

	static void RequestSolveSitePolygon(
		const FString& BackendUrl,
		const FString& PlotPolygonJson,
		FOnPartiEnvelopeReceived OnComplete);

private:
	static void PostJsonAndParseScene(
		const FString& Url,
		const FString& PayloadJson,
		FOnPartiSceneReceived OnComplete);
};
