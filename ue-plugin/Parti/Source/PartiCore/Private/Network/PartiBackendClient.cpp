#include "Network/PartiBackendClient.h"
#include "Data/PartiHybridParser.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonWriter.h"
#include "Serialization/JsonSerializer.h"

void FPartiBackendClient::RequestSingleBuilding(
	const FString& BackendUrl,
	const FString& ExampleName,
	const FString& Typology,
	const FString& StyleId,
	int32 Seed,
	FOnPartiSceneReceived OnComplete)
{
	const FString Payload = FString::Printf(
		TEXT("{\"example\":\"%s\",\"typology\":\"%s\",\"style_id\":\"%s\",\"seed\":%d}"),
		*ExampleName, *Typology, *StyleId, Seed);
	PostJsonAndParseScene(BackendUrl + TEXT("/v1/compile"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestMasterplan(
	const FString& BackendUrl,
	const FString& Layout,
	const FString& StyleFamily,
	float SiteWidthM,
	float SiteDepthM,
	int32 Seed,
	FOnPartiSceneReceived OnComplete,
	const FString& OptionalTerrainJson)
{
	FString Payload;
	if (!OptionalTerrainJson.IsEmpty())
	{
		Payload = FString::Printf(
			TEXT("{\"layout\":\"%s\",\"style_family\":\"%s\",\"site_width_m\":%.2f,\"site_depth_m\":%.2f,\"seed\":%d,\"terrain\":%s}"),
			*Layout, *StyleFamily, SiteWidthM, SiteDepthM, Seed, *OptionalTerrainJson);
	}
	else
	{
		Payload = FString::Printf(
			TEXT("{\"layout\":\"%s\",\"style_family\":\"%s\",\"site_width_m\":%.2f,\"site_depth_m\":%.2f,\"seed\":%d}"),
			*Layout, *StyleFamily, SiteWidthM, SiteDepthM, Seed);
	}
	PostJsonAndParseScene(BackendUrl + TEXT("/v1/masterplan"), Payload, MoveTemp(OnComplete));
}

void FPartiBackendClient::RequestHealthCheck(
	const FString& BackendUrl,
	FOnPartiTextReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(BackendUrl + TEXT("/health"));
	Req->SetVerb(TEXT("GET"));
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid() || Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, TEXT("Offline — click 'Start Local Backend' or run: python -m parti --serve 18765"));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) && Root.IsValid())
			{
				const bool bLlm = Root->GetBoolField(TEXT("llm_configured"));
				Callback.ExecuteIfBound(true, FString::Printf(
					TEXT("Connected (Hybrid v%s | Planner: %s)"),
					*Root->GetStringField(TEXT("hybrid_schema_version")),
					bLlm ? TEXT("BYOK LLM Active") : TEXT("Deterministic Rule Planner")));
				return;
			}
			Callback.ExecuteIfBound(true, TEXT("Connected."));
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
	FOnPartiSceneReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("prompt"), Prompt);
	Body->SetStringField(TEXT("session_id"), SessionId);
	Body->SetNumberField(TEXT("seed"), Seed);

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
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(BackendUrl + TEXT("/v1/candidates"));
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

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(BackendUrl + TEXT("/v1/session/lock"));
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

void FPartiBackendClient::RequestConfigureLlm(
	const FString& BackendUrl,
	const FString& Provider,
	const FString& BaseUrl,
	const FString& Model,
	const FString& ApiKey,
	bool bClear,
	FOnPartiTextReceived OnComplete)
{
	TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
	Body->SetStringField(TEXT("provider"), Provider);
	Body->SetStringField(TEXT("base_url"), BaseUrl);
	Body->SetStringField(TEXT("model"), Model);
	Body->SetStringField(TEXT("api_key"), ApiKey);
	Body->SetBoolField(TEXT("clear"), bClear);

	FString Payload;
	FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(BackendUrl + TEXT("/v1/settings/llm"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, TEXT("Failed to reach local backend to update LLM settings."));
				return;
			}
			if (Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, FString::Printf(TEXT("LLM settings rejected (HTTP %d): %s"), Resp->GetResponseCode(), *Resp->GetContentAsString()));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) && Root.IsValid())
			{
				const TSharedPtr<FJsonObject>* LlmObj = nullptr;
				if (Root->TryGetObjectField(TEXT("llm"), LlmObj) && LlmObj && LlmObj->IsValid())
				{
					const bool bCfg = (*LlmObj)->GetBoolField(TEXT("configured"));
					if (!bCfg)
					{
						Callback.ExecuteIfBound(true, TEXT("LLM API Key cleared. Using deterministic rule planner."));
						return;
					}
					Callback.ExecuteIfBound(true, FString::Printf(
						TEXT("LLM Active: %s / %s (key %s, in-memory only)"),
						*(*LlmObj)->GetStringField(TEXT("provider")),
						*(*LlmObj)->GetStringField(TEXT("model")),
						*(*LlmObj)->GetStringField(TEXT("api_key_masked"))));
					return;
				}
			}
			Callback.ExecuteIfBound(true, TEXT("LLM settings updated."));
		});
	Req->ProcessRequest();
}

void FPartiBackendClient::PostJsonAndParseScene(
	const FString& Url,
	const FString& PayloadJson,
	FOnPartiSceneReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req = FHttpModule::Get().CreateRequest();
	Req->SetURL(Url);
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
