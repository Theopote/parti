#include "Network/PartiLlmSettingsClient.h"
#include "Dom/JsonObject.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

void FPartiLlmSettingsClient::RequestConfigureLlm(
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

