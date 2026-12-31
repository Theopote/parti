#include "Network/PartiBackendClient.h"
#include "Data/PartiExternalAssetMappingText.h"
#include "Data/PartiHybridParser.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/ConfigCacheIni.h"
#include "Serialization/JsonWriter.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	FString& BackendTokenStorage()
	{
		static FString Token;
		return Token;
	}
}

void FPartiBackendClient::SetBackendToken(const FString& Token)
{
	BackendTokenStorage() = Token;
}

bool FPartiBackendClient::HasBackendToken()
{
	return !BackendTokenStorage().IsEmpty();
}

TSharedRef<IHttpRequest, ESPMode::ThreadSafe> FPartiBackendClient::CreateLocalAwareRequest(const FString& Url)
{
	FHttpModule& Http = FHttpModule::Get();
	const bool bIsLoopback =
		Url.Contains(TEXT("://127.0.0.1")) ||
		Url.Contains(TEXT("://localhost")) ||
		Url.Contains(TEXT("://[::1]"));
	if (bIsLoopback)
	{
		// UE 5.8 reads HttpNoProxy -> CURLOPT_NOPROXY on the HTTP worker thread
		// inside FCurlHttpRequest::SetupRequest(). Ensuring 127.0.0.1/localhost
		// is in HttpNoProxy guarantees loopback never gets routed to system
		// proxies like Clash (127.0.0.1:7890) while keeping external proxies intact.
		const FString CurrentNoProxy = Http.GetHttpNoProxy();
		if (!CurrentNoProxy.Contains(TEXT("127.0.0.1")) || !CurrentNoProxy.Contains(TEXT("localhost")))
		{
			FString Updated = CurrentNoProxy;
			if (!Updated.IsEmpty() && !Updated.EndsWith(TEXT(",")))
			{
				Updated += TEXT(",");
			}
			Updated += TEXT("127.0.0.1,localhost,::1");
			if (GConfig)
			{
				GConfig->SetString(TEXT("HTTP"), TEXT("HttpNoProxy"), *Updated, GEngineIni);
			}
			Http.UpdateConfigs();
		}
	}
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = Http.CreateRequest();
	// Increment 182: attach the per-launch token only to
	// loopback requests -- a user-typed non-loopback
	// BackendUrl must never receive it.
	if (bIsLoopback && HasBackendToken())
	{
		Req->SetHeader(TEXT("X-Parti-Token"), BackendTokenStorage());
	}
	Req->SetURL(Url);
	Req->SetTimeout(30.0f);
	return Req;
}


namespace
{
	/** Increment 158: parse panel mapping text for a request.
	 *  Returns false with a named error when the text is
	 *  invalid_named (caller must send nothing); on success
	 *  OutMapping is null for absent text (omit the field,
	 *  payload unchanged) or the declared mapping object. */
	bool ParseMappingTextForRequest(const FString& MappingText,
		TSharedPtr<FJsonObject>& OutMapping, FString& OutError)
	{
		OutMapping.Reset();
		const PartiExternalAssetMappingText::FMappingTextReceipt
			Receipt = PartiExternalAssetMappingText::Parse(
				std::string(TCHAR_TO_UTF8(*MappingText)));
		if (Receipt.Status == "invalid_named")
		{
			TArray<FString> Lines;
			for (const auto& Error : Receipt.Errors)
			{
				Lines.Add(FString::Printf(TEXT("line %d: %s"),
					Error.Line,
					*FString(UTF8_TO_TCHAR(
						Error.Problem.c_str()))));
			}
			OutError = FString::Printf(
				TEXT("External asset mapping text invalid, "
					"nothing sent: %s"),
				*FString::Join(Lines, TEXT("; ")));
			return false;
		}
		if (Receipt.bHasMapping)
		{
			OutMapping = MakeShared<FJsonObject>();
			for (const auto& Pair : Receipt.Mapping)
			{
				OutMapping->SetStringField(
					FString(UTF8_TO_TCHAR(Pair.first.c_str())),
					FString(UTF8_TO_TCHAR(Pair.second.c_str())));
			}
		}
		return true;
	}
}

void FPartiBackendClient::RequestSingleBuilding(
	const FString& BackendUrl,
	const FString& ExampleName,
	const FString& Typology,
	const FString& StyleId,
	int32 Seed,
	FOnPartiSceneReceived OnComplete,
	const FString& ExternalAssetMappingText)
{
	TSharedPtr<FJsonObject> Mapping;
	FString MappingError;
	if (!ParseMappingTextForRequest(ExternalAssetMappingText,
			Mapping, MappingError))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene, MappingError);
		return;
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("example"), ExampleName);
	Body->SetStringField(TEXT("typology"), Typology);
	Body->SetStringField(TEXT("style_id"), StyleId);
	Body->SetNumberField(TEXT("seed"), Seed);
	if (Mapping.IsValid())
	{
		Body->SetObjectField(TEXT("external_asset_mapping"),
			Mapping.ToSharedRef());
	}
	FString Payload;
	FJsonSerializer::Serialize(Body,
		TJsonWriterFactory<>::Create(&Payload));
	PostJsonAndParseScene(BackendUrl + TEXT("/v1/compile"), Payload, MoveTemp(OnComplete));
}

namespace
{
	/** Re-serialize a nested JSON object field verbatim (recipe echo). */
	FString ExtractObjectFieldJson(const TSharedPtr<FJsonObject>& Root,
		const TCHAR* Field)
	{
		const TSharedPtr<FJsonObject>* Obj = nullptr;
		if (!Root.IsValid() || !Root->TryGetObjectField(Field, Obj)
			|| !Obj || !Obj->IsValid())
		{
			return FString();
		}
		FString Out;
		FJsonSerializer::Serialize(Obj->ToSharedRef(),
			TJsonWriterFactory<>::Create(&Out));
		return Out;
	}
}

void FPartiBackendClient::RequestFormRecipeCompile(
	const FString& BackendUrl,
	const FString& PresetName,
	const FString& StyleId,
	const FString& RoofFormOverride,
	FOnPartiFormCompileReceived OnComplete,
	const FString& ExternalAssetMappingText)
{
	TSharedPtr<FJsonObject> Mapping;
	FString MappingError;
	if (!ParseMappingTextForRequest(ExternalAssetMappingText,
			Mapping, MappingError))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene, FString(),
			FString(), MappingError);
		return;
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("preset"), PresetName);
	if (!StyleId.IsEmpty())
	{
		Body->SetStringField(TEXT("style_id"), StyleId);
	}
	if (!RoofFormOverride.IsEmpty() && RoofFormOverride != TEXT("preset_default"))
	{
		Body->SetStringField(TEXT("roof_form"), RoofFormOverride);
	}
	if (Mapping.IsValid())
	{
		Body->SetObjectField(TEXT("external_asset_mapping"),
			Mapping.ToSharedRef());
	}
	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req =
		CreateLocalAwareRequest(BackendUrl + TEXT("/v1/form/compile"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Response, bool bConnected)
		{
			FPartiHybridScene Scene;
			if (!bConnected || !Response.IsValid())
			{
				Callback.ExecuteIfBound(false, Scene, FString(), FString(),
					TEXT("Failed to reach local Parti backend (start via: python -m parti --serve)."));
				return;
			}
			if (Response->GetResponseCode() < 200 || Response->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, Scene, FString(), FString(),
					FString::Printf(TEXT("Backend HTTP %d: %s"),
						Response->GetResponseCode(), *Response->GetContentAsString()));
				return;
			}
			TArray<FString> Errors;
			if (!FPartiHybridParser::ParseSceneJson(Response->GetContentAsString(), Scene, Errors))
			{
				Callback.ExecuteIfBound(false, Scene, FString(), FString(),
					FString::Join(Errors, TEXT("; ")));
				return;
			}
			// WP-6: keep the exact compiled recipe so the viewport can
			// sculpt what it is looking at. An older backend without
			// the field yields an empty RecipeJson, named by the caller.
			TSharedPtr<FJsonObject> Root;
			FJsonSerializer::Deserialize(
				TJsonReaderFactory<>::Create(Response->GetContentAsString()), Root);
			Callback.ExecuteIfBound(true, Scene,
				ExtractObjectFieldJson(Root, TEXT("recipe")),
				ExtractObjectFieldJson(Root, TEXT("sculpt_handles")),
				FString());
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestFormSculpt(
	const FString& BackendUrl,
	const FString& RecipeJson,
	const FString& NodeId,
	const FString& Handle,
	double Delta,
	const TArray<FString>& LockedNodeIds,
	double SnapM,
	FOnPartiSculptReceived OnComplete,
	const FString& ExternalAssetMappingText)
{
	// Increment 161: mapping text pre-validated like the compile
	// requests; malformed sends nothing, named in the callback.
	TSharedPtr<FJsonObject> Mapping;
	FString MappingError;
	if (!ParseMappingTextForRequest(ExternalAssetMappingText,
			Mapping, MappingError))
	{
		FPartiHybridScene Empty;
		OnComplete.ExecuteIfBound(false, FString(), FString(),
			FString(), Empty, MappingError);
		return;
	}
	// Parse the stored recipe back into an object; a malformed stored
	// recipe is a named local failure, never a silent empty drag.
	TSharedPtr<FJsonObject> RecipeObj;
	if (!FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(RecipeJson), RecipeObj)
		|| !RecipeObj.IsValid())
	{
		FPartiHybridScene Empty;
		OnComplete.ExecuteIfBound(false, FString(), FString(), FString(), Empty,
			TEXT("Stored FormRecipe JSON is missing or malformed; "
				 "compile a FormRecipe first, then sculpt."));
		return;
	}
	TSharedRef<FJsonObject> Op = MakeShared<FJsonObject>();
	Op->SetStringField(TEXT("node_id"), NodeId);
	Op->SetStringField(TEXT("handle"), Handle);
	Op->SetNumberField(TEXT("delta"), Delta);
	TArray<TSharedPtr<FJsonValue>> Ops;
	Ops.Add(MakeShared<FJsonValueObject>(Op));
	TArray<TSharedPtr<FJsonValue>> Locked;
	for (const FString& Id : LockedNodeIds)
	{
		Locked.Add(MakeShared<FJsonValueString>(Id));
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetObjectField(TEXT("recipe"), RecipeObj);
	Body->SetArrayField(TEXT("ops"), Ops);
	Body->SetArrayField(TEXT("locked_node_ids"), Locked);
	Body->SetNumberField(TEXT("snap_m"), SnapM);
	if (Mapping.IsValid())
	{
		Body->SetObjectField(TEXT("external_asset_mapping"),
			Mapping.ToSharedRef());
	}
	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req =
		CreateLocalAwareRequest(BackendUrl + TEXT("/v1/form/sculpt"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Response, bool bConnected)
		{
			FPartiHybridScene Scene;
			if (!bConnected || !Response.IsValid())
			{
				Callback.ExecuteIfBound(false, FString(), FString(), FString(), Scene,
					TEXT("Failed to reach local Parti backend (start via: python -m parti --serve)."));
				return;
			}
			if (Response->GetResponseCode() < 200 || Response->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, FString(), FString(), FString(), Scene,
					FString::Printf(TEXT("Backend HTTP %d: %s"),
						Response->GetResponseCode(), *Response->GetContentAsString()));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (!FJsonSerializer::Deserialize(
					TJsonReaderFactory<>::Create(Response->GetContentAsString()), Root)
				|| !Root.IsValid())
			{
				Callback.ExecuteIfBound(false, FString(), FString(), FString(), Scene,
					TEXT("Invalid sculpt receipt JSON."));
				return;
			}
			FString Status;
			Root->TryGetStringField(TEXT("status"), Status);
			// Receipt notes + degradation details, verbatim: a rejected
			// drag (locked node, collapsing dimension) must say why.
			TArray<FString> Lines;
			const TArray<TSharedPtr<FJsonValue>>* Notes = nullptr;
			if (Root->TryGetArrayField(TEXT("notes"), Notes) && Notes)
			{
				for (const TSharedPtr<FJsonValue>& N : *Notes)
				{
					Lines.Add(N->AsString());
				}
			}
			const TArray<TSharedPtr<FJsonValue>>* Degs = nullptr;
			if (Root->TryGetArrayField(TEXT("degradations"), Degs) && Degs)
			{
				for (const TSharedPtr<FJsonValue>& D : *Degs)
				{
					const TSharedPtr<FJsonObject> DObj = D->AsObject();
					if (DObj.IsValid())
					{
						Lines.Add(FString::Printf(TEXT("[%s] %s: %s"),
							*DObj->GetStringField(TEXT("kind")),
							*DObj->GetStringField(TEXT("element_id")),
							*DObj->GetStringField(TEXT("detail"))));
					}
				}
			}
			const FString Message = FString::Join(Lines, TEXT("\n"));
			const FString NewRecipeJson =
				ExtractObjectFieldJson(Root, TEXT("recipe"));
			const FString NewHandlesJson =
				ExtractObjectFieldJson(Root, TEXT("sculpt_handles"));
			if (Status != TEXT("applied"))
			{
				// rejected/noop: scene is null by contract; do not parse
				// or apply anything, hand back the untouched recipe.
				Callback.ExecuteIfBound(true, Status, NewRecipeJson, NewHandlesJson, Scene, Message);
				return;
			}
			TArray<FString> Errors;
			if (!FPartiHybridParser::ParseSceneJson(Response->GetContentAsString(), Scene, Errors))
			{
				Callback.ExecuteIfBound(false, Status, NewRecipeJson, NewHandlesJson, Scene,
					FString::Join(Errors, TEXT("; ")));
				return;
			}
			Callback.ExecuteIfBound(true, Status, NewRecipeJson, NewHandlesJson, Scene, Message);
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestCameraPlan(
	const FString& BackendUrl,
	const FString& VolumesJson,
	const FString& OptionalNeighborsJson,
	const FString& StreetEdge,
	FOnPartiCamerasReceived OnComplete)
{
	FString Payload = FString::Printf(
		TEXT("{\"volumes\":%s,\"street_edge\":\"%s\""),
		*VolumesJson,
		StreetEdge.IsEmpty() ? TEXT("south") : *StreetEdge);
	if (!OptionalNeighborsJson.IsEmpty())
	{
		Payload += FString::Printf(TEXT(",\"neighbors\":%s"), *OptionalNeighborsJson);
	}
	Payload += TEXT("}");

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/cameras/plan"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			TArray<FPartiCameraView> Views;
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, Views, TEXT("Camera plan request failed to connect."));
				return;
			}
			if (Resp->GetResponseCode() < 200 || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, Views,
					FString::Printf(TEXT("HTTP %d: %s"), Resp->GetResponseCode(), *Resp->GetContentAsString()));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) || !Root.IsValid())
			{
				Callback.ExecuteIfBound(false, Views, TEXT("Invalid camera plan JSON."));
				return;
			}
			const TArray<TSharedPtr<FJsonValue>>* ViewsArr = nullptr;
			if (Root->TryGetArrayField(TEXT("views"), ViewsArr) && ViewsArr)
			{
				for (const TSharedPtr<FJsonValue>& Val : *ViewsArr)
				{
					const TSharedPtr<FJsonObject> VObj = Val->AsObject();
					if (!VObj.IsValid()) continue;
					FPartiCameraView View;
					VObj->TryGetStringField(TEXT("name"), View.Name);
					VObj->TryGetStringField(TEXT("purpose"), View.Purpose);
					double Focal = 35.0;
					if (VObj->TryGetNumberField(TEXT("focal_mm"), Focal))
					{
						View.FocalMm = static_cast<float>(Focal);
					}
					VObj->TryGetBoolField(TEXT("clear"), View.bClear);

					const TArray<TSharedPtr<FJsonValue>>* PosArr = nullptr;
					if (VObj->TryGetArrayField(TEXT("position_m"), PosArr) && PosArr && PosArr->Num() == 3)
					{
						View.PositionM = FVector((*PosArr)[0]->AsNumber(), (*PosArr)[1]->AsNumber(), (*PosArr)[2]->AsNumber());
					}
					const TArray<TSharedPtr<FJsonValue>>* LookArr = nullptr;
					if (VObj->TryGetArrayField(TEXT("look_at_m"), LookArr) && LookArr && LookArr->Num() == 3)
					{
						View.LookAtM = FVector((*LookArr)[0]->AsNumber(), (*LookArr)[1]->AsNumber(), (*LookArr)[2]->AsNumber());
					}
					const TArray<TSharedPtr<FJsonValue>>* AdjArr = nullptr;
					if (VObj->TryGetArrayField(TEXT("adjustments"), AdjArr) && AdjArr)
					{
						for (const TSharedPtr<FJsonValue>& A : *AdjArr)
						{
							View.Adjustments.Add(A->AsString());
						}
					}
					const TArray<TSharedPtr<FJsonValue>>* OccArr = nullptr;
					if (VObj->TryGetArrayField(TEXT("occluded_by"), OccArr) && OccArr)
					{
						for (const TSharedPtr<FJsonValue>& O : *OccArr)
						{
							View.OccludedBy.Add(O->AsString());
						}
					}
					Views.Add(MoveTemp(View));
				}
			}
			Callback.ExecuteIfBound(Views.Num() > 0, Views, Views.Num() > 0 ? FString() : TEXT("No camera views returned."));
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestMasterplan(
	const FString& BackendUrl,
	const FString& Layout,
	const FString& StyleFamily,
	float SiteWidthM,
	float SiteDepthM,
	int32 Seed,
	FOnPartiSceneReceived OnComplete,
	const FString& OptionalTerrainJson,
	const FString& OptionalNeighborsJson,
	const FString& ExternalAssetMappingText)
{
	TSharedPtr<FJsonObject> Mapping;
	FString MappingError;
	if (!ParseMappingTextForRequest(ExternalAssetMappingText,
			Mapping, MappingError))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene, MappingError);
		return;
	}
	// Optional context fields are appended only when present:
	// absent terrain/neighbors means "not sampled/scanned" to the
	// backend, which must never read as flat ground / no neighbours.
	FString Payload = FString::Printf(
		TEXT("{\"layout\":\"%s\",\"style_family\":\"%s\",\"site_width_m\":%.2f,\"site_depth_m\":%.2f,\"seed\":%d"),
		*Layout, *StyleFamily, SiteWidthM, SiteDepthM, Seed);
	if (!OptionalTerrainJson.IsEmpty())
	{
		Payload += FString::Printf(TEXT(",\"terrain\":%s"), *OptionalTerrainJson);
	}
	if (!OptionalNeighborsJson.IsEmpty())
	{
		Payload += FString::Printf(TEXT(",\"neighbors\":%s"), *OptionalNeighborsJson);
	}
	// Increment 159 fix: increment 158 parsed this mapping but
	// the append landed in RequestCameraPlan (where Mapping is
	// undefined), so masterplan silently dropped it. The field
	// rides here, in the function that parsed it.
	if (Mapping.IsValid())
	{
		FString MappingJson;
		FJsonSerializer::Serialize(Mapping.ToSharedRef(),
			TJsonWriterFactory<>::Create(&MappingJson));
		Payload += FString::Printf(
			TEXT(",\"external_asset_mapping\":%s"), *MappingJson);
	}
	Payload += TEXT("}");
	PostJsonAndParseScene(BackendUrl + TEXT("/v1/masterplan"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestHealthCheck(
	const FString& BackendUrl,
	FOnPartiHealthReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/health"));
	Req->SetVerb(TEXT("GET"));
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			const FPartiPanelOptions NoOptions;
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, TEXT("Offline — click 'Start Local Backend' or run: python -m parti --serve 18765"), NoOptions);
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) && Root.IsValid())
			{
				const bool bLlm = Root->GetBoolField(TEXT("llm_configured"));
				// Increment 183: panel options from the backend
				// registries. A missing or malformed list stays
				// empty and is named in the summary; the panel
				// keeps its offline default for that list.
				FPartiPanelOptions Options;
				TArray<FString> MissingLists;
				const TSharedPtr<FJsonObject>* OptionsObj = nullptr;
				if (Root->TryGetObjectField(TEXT("panel_options"), OptionsObj)
					&& OptionsObj && (*OptionsObj).IsValid())
				{
					auto ReadList = [&OptionsObj, &MissingLists](
						const TCHAR* Field, TArray<FString>& Out)
					{
						const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
						if (!(*OptionsObj)->TryGetArrayField(Field, Arr) || !Arr)
						{
							MissingLists.Add(Field);
							return;
						}
						for (const TSharedPtr<FJsonValue>& V : *Arr)
						{
							FString Item;
							if (V.IsValid() && V->TryGetString(Item)
								&& !Item.IsEmpty())
							{
								Out.Add(Item);
							}
						}
						if (Out.Num() == 0)
						{
							MissingLists.Add(Field);
						}
					};
					ReadList(TEXT("programs"), Options.Programs);
					ReadList(TEXT("typologies"), Options.Typologies);
					ReadList(TEXT("styles"), Options.Styles);
					ReadList(TEXT("layouts"), Options.Layouts);
					ReadList(TEXT("form_presets"), Options.FormPresets);
					ReadList(TEXT("roof_forms"), Options.RoofForms);
				}
				else
				{
					MissingLists.Add(TEXT("panel_options"));
				}
				FString Summary = FString::Printf(
					TEXT("Connected (Hybrid v%s | Planner: %s)"),
					*Root->GetStringField(TEXT("hybrid_schema_version")),
					bLlm ? TEXT("BYOK LLM Active") : TEXT("Deterministic Rule Planner"));
				Summary += MissingLists.Num() == 0
					? TEXT(" | Panel options: backend")
					: FString::Printf(
						TEXT(" | Panel options not provided by backend: %s (offline defaults kept, named)"),
						*FString::Join(MissingLists, TEXT(", ")));
				Callback.ExecuteIfBound(true, Summary, Options);
				return;
			}
			Callback.ExecuteIfBound(true,
				TEXT("Connected. | Panel options not provided by backend: panel_options (offline defaults kept, named)"),
				NoOptions);
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestRollback(
	const FString& BackendUrl,
	const FString& SessionId,
	int32 TargetVersion,
	FOnPartiSceneReceived OnComplete)
{
	const FString Payload = FString::Printf(
		TEXT("{\"session_id\":\"%s\",\"version\":%d}"),
		*SessionId, TargetVersion);
	PostJsonAndParseScene(BackendUrl + TEXT("/v1/session/rollback"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestDesignFromPrompt(
	const FString& BackendUrl,
	const FString& Prompt,
	const FString& SessionId,
	int32 Seed,
	FOnPartiSceneReceived OnComplete,
	const FString& ExternalAssetMappingText)
{
	// Increment 159: design-from-brief carries the same WP-9
	// mapping as the compile requests; malformed text fails by
	// name and sends nothing, empty text omits the field.
	TSharedPtr<FJsonObject> Mapping;
	FString MappingError;
	if (!ParseMappingTextForRequest(ExternalAssetMappingText,
			Mapping, MappingError))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene, MappingError);
		return;
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("prompt"), Prompt);
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetNumberField(TEXT("seed"), Seed);
	if (Mapping.IsValid())
	{
		Body->SetObjectField(TEXT("external_asset_mapping"),
			Mapping.ToSharedRef());
	}

	FString Payload;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Payload);
	FJsonSerializer::Serialize(Body, Writer);

	PostJsonAndParseScene(BackendUrl + TEXT("/v1/design"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestCandidatesSummary(
	const FString& BackendUrl,
	const FString& ExampleName,
	int32 Seed,
	FOnPartiTextReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/candidates"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(FString::Printf(TEXT("{\"example\":\"%s\",\"seed\":%d}"), *ExampleName, Seed));

	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, TEXT("Failed to fetch 3-candidate comparison from backend."));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) || !Root.IsValid())
			{
				Callback.ExecuteIfBound(false, TEXT("Invalid candidates JSON."));
				return;
			}
			const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
			FString Summary = TEXT("3-Parti Comparison:\n");
			if (Root->TryGetArrayField(TEXT("candidates"), Arr) && Arr)
			{
				for (const TSharedPtr<FJsonValue>& Val : *Arr)
				{
					const TSharedPtr<FJsonObject> C = Val->AsObject();
					if (!C.IsValid()) continue;
					const TSharedPtr<FJsonObject>* M = nullptr;
					if (C->TryGetObjectField(TEXT("metrics"), M) && M && M->IsValid())
					{
						Summary += FString::Printf(
							TEXT("• %s: footprint %.0f m², courtyard %.0f m², GFA %.0f m², degradations %d\n"),
							*C->GetStringField(TEXT("typology")),
							(*M)->GetNumberField(TEXT("footprint_area_m2")),
							(*M)->GetNumberField(TEXT("courtyard_area_m2")),
							(*M)->GetNumberField(TEXT("total_gfa_m2")),
							static_cast<int32>(C->GetNumberField(TEXT("degradation_count"))));
					}
				}
			}
			Callback.ExecuteIfBound(true, Summary);
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestLockElement(
	const FString& BackendUrl,
	const FString& SessionId,
	const FString& ElementId,
	const FString& Kind,
	const FString& PinnedValue,
	FOnPartiTextReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetStringField(TEXT("element_id"), ElementId);
	Body->SetStringField(TEXT("kind"), Kind);
	Body->SetStringField(TEXT("pinned_value"), PinnedValue);

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/session/lock"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete), ElementId, PinnedValue](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, FString::Printf(TEXT("Failed to lock %s."), *ElementId));
				return;
			}
			Callback.ExecuteIfBound(true, FString::Printf(TEXT("Locked %s = '%s' (protected from AI overwrite)."), *ElementId, *PinnedValue));
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestUnlockElement(
	const FString& BackendUrl,
	const FString& SessionId,
	const FString& ElementId,
	FOnPartiTextReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetStringField(TEXT("element_id"), ElementId);

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/session/unlock"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete), ElementId](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, FString::Printf(TEXT("Failed to unlock %s."), *ElementId));
				return;
			}
			Callback.ExecuteIfBound(true, FString::Printf(TEXT("Unlocked %s."), *ElementId));
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestSessionExport(
	const FString& BackendUrl,
	const FString& SessionId,
	FOnPartiSessionStateReceived OnComplete)
{
	// Increment 220: an empty id would export nothing
	// meaningful; fail by name, send nothing.
	if (SessionId.IsEmpty())
	{
		OnComplete.ExecuteIfBound(false, FString(),
			TEXT("Session export refused: empty session id; nothing sent."));
		return;
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("session_id"), SessionId);
	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/session/export"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, FString(),
					TEXT("Session export failed: backend unreachable; nothing saved."));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			const bool bParsed = FJsonSerializer::Deserialize(
				TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root)
				&& Root.IsValid();
			if (Resp->GetResponseCode() >= 300)
			{
				// Backend detail verbatim (e.g. unknown session
				// 404): named, never an empty saved document.
				FString Detail;
				if (bParsed) Root->TryGetStringField(TEXT("detail"), Detail);
				Callback.ExecuteIfBound(false, FString(),
					FString::Printf(TEXT("Session export rejected (HTTP %d): %s"),
						Resp->GetResponseCode(),
						Detail.IsEmpty() ? *Resp->GetContentAsString() : *Detail));
				return;
			}
			const TSharedPtr<FJsonObject>* StateObj = nullptr;
			if (!bParsed || !Root->TryGetObjectField(TEXT("state"), StateObj)
				|| !StateObj || !StateObj->IsValid())
			{
				Callback.ExecuteIfBound(false, FString(),
					TEXT("Session export failed: response carries no state document; nothing saved."));
				return;
			}
			FString StateJson;
			FJsonSerializer::Serialize(StateObj->ToSharedRef(),
				TJsonWriterFactory<>::Create(&StateJson));
			Callback.ExecuteIfBound(true, StateJson, FString());
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestSessionRestore(
	const FString& BackendUrl,
	const FString& StateJson,
	bool bReplaceExisting,
	FOnPartiSessionRestoreReceived OnComplete)
{
	// Increment 220: malformed document fails by name and
	// sends nothing; schema validation stays backend-side.
	TSharedPtr<FJsonObject> StateObj;
	if (!FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(StateJson), StateObj)
		|| !StateObj.IsValid())
	{
		OnComplete.ExecuteIfBound(false, false, 0,
			TEXT("Session restore refused: state document is not a JSON object; nothing sent."));
		return;
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetObjectField(TEXT("state"), StateObj.ToSharedRef());
	Body->SetBoolField(TEXT("replace_existing"), bReplaceExisting);
	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/session/restore"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, false, 0,
					TEXT("Session restore failed: backend unreachable; live session untouched."));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			const bool bParsed = FJsonSerializer::Deserialize(
				TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root)
				&& Root.IsValid();
			if (Resp->GetResponseCode() >= 300)
			{
				FString Detail;
				if (bParsed) Root->TryGetStringField(TEXT("detail"), Detail);
				// 409 = same id already live and untouched;
				// surfaced as a conflict so the panel can ask
				// the architect before any replace_existing.
				Callback.ExecuteIfBound(false,
					Resp->GetResponseCode() == 409, 0,
					FString::Printf(TEXT("Session restore rejected (HTTP %d): %s"),
						Resp->GetResponseCode(),
						Detail.IsEmpty() ? *Resp->GetContentAsString() : *Detail));
				return;
			}
			FString SessionId;
			double Version = 0.0;
			double Snapshots = 0.0;
			double Locks = 0.0;
			bool bReplaced = false;
			FString Note;
			if (bParsed)
			{
				Root->TryGetStringField(TEXT("session_id"), SessionId);
				Root->TryGetNumberField(TEXT("version"), Version);
				Root->TryGetNumberField(TEXT("snapshot_count"), Snapshots);
				Root->TryGetNumberField(TEXT("lock_count"), Locks);
				Root->TryGetBoolField(TEXT("replaced_existing"), bReplaced);
				Root->TryGetStringField(TEXT("restore_note"), Note);
			}
			Callback.ExecuteIfBound(true, false, static_cast<int32>(Version),
				FString::Printf(
					TEXT("Session '%s' restored at v%d (%d snapshots, %d locks%s). %s"),
					*SessionId, static_cast<int32>(Version),
					static_cast<int32>(Snapshots),
					static_cast<int32>(Locks),
					bReplaced ? TEXT(", replaced live session") : TEXT(""),
					*Note));
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestDesignCandidates(
	const FString& BackendUrl,
	const FString& SessionId,
	const FString& Prompt,
	const FString& StyleId,
	const FString& Typology,
	bool bIsMasterplan,
	const FString& MasterplanLayout,
	int32 Seed,
	FOnPartiCandidatesReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetStringField(TEXT("prompt"), Prompt);
	if (!StyleId.IsEmpty()) Body->SetStringField(TEXT("style_id"), StyleId);
	if (!Typology.IsEmpty()) Body->SetStringField(TEXT("typology"), Typology);
	Body->SetBoolField(TEXT("is_masterplan"), bIsMasterplan);
	if (!MasterplanLayout.IsEmpty()) Body->SetStringField(TEXT("masterplan_layout"), MasterplanLayout);
	Body->SetNumberField(TEXT("seed"), Seed);
	Body->SetNumberField(TEXT("count"), 3);

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/design/candidates"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			TArray<FPartiCandidateInfo> Out;
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, Out, TEXT("Failed to fetch design candidates from backend."));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) || !Root.IsValid())
			{
				Callback.ExecuteIfBound(false, Out, TEXT("Invalid candidates JSON response."));
				return;
			}
			const TSharedPtr<FJsonObject>* CompObj = nullptr;
			if (!Root->TryGetObjectField(TEXT("comparison"), CompObj) || !CompObj || !CompObj->IsValid())
			{
				Callback.ExecuteIfBound(false, Out, TEXT("Missing comparison object in candidates response."));
				return;
			}
			const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
			if ((*CompObj)->TryGetArrayField(TEXT("candidates"), Arr) && Arr)
			{
				for (const TSharedPtr<FJsonValue>& Val : *Arr)
				{
					const TSharedPtr<FJsonObject> C = Val->AsObject();
					if (!C.IsValid()) continue;
					FPartiCandidateInfo Info;
					C->TryGetStringField(TEXT("candidate_id"), Info.CandidateId);
					C->TryGetStringField(TEXT("strategy"), Info.Strategy);
					C->TryGetStringField(TEXT("rationale"), Info.Rationale);
					const TSharedPtr<FJsonObject>* Axes = nullptr;
					if (C->TryGetObjectField(TEXT("axes"), Axes) && Axes && Axes->IsValid())
					{
						(*Axes)->TryGetStringField(TEXT("typology"), Info.Typology);
						(*Axes)->TryGetStringField(TEXT("style_id"), Info.StyleId);
						(*Axes)->TryGetStringField(TEXT("masterplan_layout"), Info.MasterplanLayout);
					}
					const TSharedPtr<FJsonObject>* Eval = nullptr;
					if (C->TryGetObjectField(TEXT("evaluation"), Eval) && Eval && Eval->IsValid())
					{
						double DegCount = 0.0;
						if ((*Eval)->TryGetNumberField(TEXT("degradation_count"), DegCount))
						{
							Info.DegradationCount = static_cast<int32>(DegCount);
						}
						const TSharedPtr<FJsonObject>* Metrics = nullptr;
						if ((*Eval)->TryGetObjectField(TEXT("metrics"), Metrics) && Metrics && Metrics->IsValid())
						{
							double Area = 0.0;
							if ((*Metrics)->TryGetNumberField(TEXT("total_floor_area_m2"), Area)
								|| (*Metrics)->TryGetNumberField(TEXT("total_gfa_m2"), Area))
							{
								Info.FloorAreaM2 = Area;
							}
							double Unmet = 0.0;
							if ((*Metrics)->TryGetNumberField(TEXT("unmet_adjacencies"), Unmet))
							{
								Info.UnmetAdjacencies = static_cast<int32>(Unmet);
							}
						}
					}
					Out.Add(MoveTemp(Info));
				}
			}
			Callback.ExecuteIfBound(true, Out, FString::Printf(TEXT("Loaded %d strategy candidates (no auto-selection)."), Out.Num()));
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestSelectCandidate(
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
	FOnPartiSceneReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetStringField(TEXT("prompt"), Prompt);
	if (!StyleId.IsEmpty()) Body->SetStringField(TEXT("style_id"), StyleId);
	if (!Typology.IsEmpty()) Body->SetStringField(TEXT("typology"), Typology);
	Body->SetBoolField(TEXT("is_masterplan"), bIsMasterplan);
	if (!MasterplanLayout.IsEmpty()) Body->SetStringField(TEXT("masterplan_layout"), MasterplanLayout);
	Body->SetNumberField(TEXT("seed"), Seed);
	Body->SetNumberField(TEXT("count"), 3);
	Body->SetStringField(TEXT("selected_candidate_id"), SelectedCandidateId);
	Body->SetStringField(TEXT("selection_reason"), SelectionReason);

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	PostJsonAndParseScene(BackendUrl + TEXT("/v1/design/candidates"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestCritique(
	const FString& BackendUrl,
	const FString& SessionId,
	const FString& SceneName,
	const FString& Typology,
	const FString& StyleId,
	const FString& CapturePath,
	FOnPartiCritiqueReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetStringField(TEXT("scene_name"), SceneName);
	Body->SetStringField(TEXT("typology"), Typology);
	Body->SetStringField(TEXT("style_id"), StyleId);
	if (!CapturePath.IsEmpty())
	{
		TSharedRef<FJsonObject> Cap = MakeShared<FJsonObject>();
		Cap->SetStringField(TEXT("view_name"), TEXT("hero_south"));
		Cap->SetStringField(TEXT("image_path"), CapturePath);
		TArray<TSharedPtr<FJsonValue>> Caps;
		Caps.Add(MakeShared<FJsonValueObject>(Cap));
		Body->SetArrayField(TEXT("captures"), Caps);
	}

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/critique"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, TEXT("Critique request failed (ensure local backend is running)."), FString());
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) || !Root.IsValid())
			{
				Callback.ExecuteIfBound(false, TEXT("Invalid critique JSON."), FString());
				return;
			}
			const TSharedPtr<FJsonObject>* Crit = nullptr;
			if (!Root->TryGetObjectField(TEXT("critique"), Crit) || !Crit || !Crit->IsValid())
			{
				Callback.ExecuteIfBound(false, TEXT("Missing critique object."), FString());
				return;
			}
			FString Out = FString::Printf(TEXT("Architectural Critique (%s):\n"), *(*Crit)->GetStringField(TEXT("source")));
			const TArray<TSharedPtr<FJsonValue>>* Dims = nullptr;
			if ((*Crit)->TryGetArrayField(TEXT("dimensions"), Dims) && Dims)
			{
				for (const TSharedPtr<FJsonValue>& DVal : *Dims)
				{
					const TSharedPtr<FJsonObject> DObj = DVal->AsObject();
					if (!DObj.IsValid()) continue;
					Out += FString::Printf(TEXT("• [%s] %s: %s\n"),
						*DObj->GetStringField(TEXT("status")),
						*DObj->GetStringField(TEXT("dimension")),
						*DObj->GetStringField(TEXT("note")));
				}
			}
			// Increment 165: proposals and degradation notes
			// were silently dropped here; present both, and
			// hand the proposals array to the caller verbatim
			// for confirm-gated apply. Nothing is applied.
			FString ProposalsJson;
			const TArray<TSharedPtr<FJsonValue>>* Props = nullptr;
			if ((*Crit)->TryGetArrayField(TEXT("proposals"), Props) && Props)
			{
				FJsonSerializer::Serialize(*Props,
					TJsonWriterFactory<>::Create(&ProposalsJson));
				if (Props->Num() == 0)
				{
					Out += TEXT("Proposals: none offered by this critique; nothing to confirm-apply.\n");
				}
				for (const TSharedPtr<FJsonValue>& PVal : *Props)
				{
					const TSharedPtr<FJsonObject> PObj = PVal->AsObject();
					if (!PObj.IsValid()) continue;
					bool bRequiresConfirmation = true;
					PObj->TryGetBoolField(TEXT("requires_confirmation"), bRequiresConfirmation);
					Out += FString::Printf(TEXT("Proposal %s [%s] %s (requires_confirmation=%s; not applied)\n"),
						*PObj->GetStringField(TEXT("id")),
						*PObj->GetStringField(TEXT("action")),
						*PObj->GetStringField(TEXT("summary")),
						bRequiresConfirmation ? TEXT("true") : TEXT("false"));
				}
			}
			else
			{
				Out += TEXT("Proposals: field absent in critique response (older backend?); none presented, none applied.\n");
			}
			const TArray<TSharedPtr<FJsonValue>>* Notes = nullptr;
			if ((*Crit)->TryGetArrayField(TEXT("degradation_notes"), Notes) && Notes)
			{
				for (const TSharedPtr<FJsonValue>& NVal : *Notes)
				{
					Out += FString::Printf(TEXT("Degradation: %s\n"), *NVal->AsString());
				}
			}
			Callback.ExecuteIfBound(true, Out, ProposalsJson);
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::RequestCritiqueApply(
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
	const FString& ExternalAssetMappingText)
{
	// Increment 165: the confirmation gate, mirrored
	// client-side. Without an explicit architect
	// confirmation nothing is sent -- this client never
	// auto-confirms a proposal.
	if (!bConfirmedByArchitect)
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene,
			TEXT("Critique proposal NOT applied: explicit architect confirmation required (confirmed gate); nothing sent."));
		return;
	}
	if (Action != TEXT("change_typology")
		&& Action != TEXT("switch_style")
		&& Action != TEXT("adjust_seed"))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene, FString::Printf(
			TEXT("Critique proposal NOT applied: unknown action '%s' (choose change_typology/switch_style/adjust_seed); nothing sent."),
			*Action));
		return;
	}
	TSharedPtr<FJsonObject> Args;
	if (!ArgsJson.IsEmpty()
		&& (!FJsonSerializer::Deserialize(
				TJsonReaderFactory<>::Create(ArgsJson), Args)
			|| !Args.IsValid()))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene,
			TEXT("Critique proposal NOT applied: args JSON malformed; nothing sent."));
		return;
	}
	TSharedPtr<FJsonObject> Mapping;
	FString MappingError;
	if (!ParseMappingTextForRequest(ExternalAssetMappingText,
			Mapping, MappingError))
	{
		FPartiHybridScene Scene;
		OnComplete.ExecuteIfBound(false, Scene, MappingError);
		return;
	}
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetBoolField(TEXT("confirmed"), true);
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetStringField(TEXT("action"), Action);
	Body->SetObjectField(TEXT("args"),
		Args.IsValid() ? Args.ToSharedRef()
			: MakeShared<FJsonObject>());
	Body->SetStringField(TEXT("prompt"), Prompt);
	Body->SetStringField(TEXT("typology"), Typology);
	Body->SetStringField(TEXT("style_id"), StyleId);
	Body->SetNumberField(TEXT("seed"), Seed);
	if (Mapping.IsValid())
	{
		Body->SetObjectField(TEXT("external_asset_mapping"),
			Mapping.ToSharedRef());
	}

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	PostJsonAndParseScene(BackendUrl + TEXT("/v1/critique/apply"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestSolveSitePolygon(
	const FString& BackendUrl,
	const FString& PlotPolygonJson,
	FOnPartiEnvelopeReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(BackendUrl + TEXT("/v1/site/polygon"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(PlotPolygonJson);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			FPartiBuildableEnvelope Env;
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, Env, TEXT("Site polygon solve failed."));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) || !Root.IsValid())
			{
				Callback.ExecuteIfBound(false, Env, TEXT("Invalid envelope JSON."));
				return;
			}
			const TSharedPtr<FJsonObject>* EnvObj = nullptr;
			if (!Root->TryGetObjectField(TEXT("envelope"), EnvObj) || !EnvObj || !EnvObj->IsValid())
			{
				Callback.ExecuteIfBound(false, Env, TEXT("Missing envelope object."));
				return;
			}
			Env.PlotAreaM2 = static_cast<float>((*EnvObj)->GetNumberField(TEXT("plot_area_m2")));
			Env.SetbackAreaM2 = static_cast<float>((*EnvObj)->GetNumberField(TEXT("setback_area_m2")));
			Env.DominantAngleDeg = static_cast<float>((*EnvObj)->GetNumberField(TEXT("dominant_angle_deg")));
			Env.BuildableWidthM = static_cast<float>((*EnvObj)->GetNumberField(TEXT("buildable_width_m")));
			Env.BuildableDepthM = static_cast<float>((*EnvObj)->GetNumberField(TEXT("buildable_depth_m")));
			Env.UtilizationRatio = static_cast<float>((*EnvObj)->GetNumberField(TEXT("utilization_ratio")));
			const TArray<TSharedPtr<FJsonValue>>* OrigArr = nullptr;
			if ((*EnvObj)->TryGetArrayField(TEXT("buildable_origin_m"), OrigArr) && OrigArr && OrigArr->Num() == 2)
			{
				Env.BuildableOriginM = FVector2D((*OrigArr)[0]->AsNumber(), (*OrigArr)[1]->AsNumber());
			}
			Callback.ExecuteIfBound(true, Env, FString());
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::PostJsonAndParseScene(
	const FString& Url,
	const FString& PayloadJson,
	FOnPartiSceneReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = CreateLocalAwareRequest(Url);
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(PayloadJson);

	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr /*Request*/, FHttpResponsePtr Response, bool bConnected)
		{
			FPartiHybridScene Scene;
			if (!bConnected || !Response.IsValid())
			{
				Callback.ExecuteIfBound(false, Scene, TEXT("Failed to reach local Parti backend (start via: python -m parti --serve)."));
				return;
			}
			if (Response->GetResponseCode() < 200 || Response->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, Scene,
					FString::Printf(TEXT("Backend HTTP %d: %s"), Response->GetResponseCode(), *Response->GetContentAsString()));
				return;
			}
			TArray<FString> Errors;
			if (!FPartiHybridParser::ParseSceneJson(Response->GetContentAsString(), Scene, Errors))
			{
				Callback.ExecuteIfBound(false, Scene, FString::Join(Errors, TEXT("; ")));
				return;
			}
			Callback.ExecuteIfBound(true, Scene, FString());
		});

	Req->ProcessRequest();
}
