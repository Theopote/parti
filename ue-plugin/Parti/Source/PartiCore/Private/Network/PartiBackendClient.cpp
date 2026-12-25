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
	FOnPartiSceneReceived OnComplete)
{
	const FString Payload = FString::Printf(
		TEXT("{\"layout\":\"%s\",\"style_family\":\"%s\",\"site_width_m\":%.2f,\"site_depth_m\":%.2f,\"seed\":%d}"),
		*Layout, *StyleFamily, SiteWidthM, SiteDepthM, Seed);
	PostJsonAndParseScene(BackendUrl + TEXT("/v1/masterplan"), Payload, MoveTemp(OnComplete));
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
