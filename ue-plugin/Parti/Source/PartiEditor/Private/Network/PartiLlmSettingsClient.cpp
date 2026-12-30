#include "Network/PartiLlmSettingsClient.h"
#include "Dom/JsonObject.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
	FString FormatHttpFailure(int32 Code, const FString& Body, bool bChinese)
	{
		FString Detail = Body.TrimStartAndEnd();
		TSharedPtr<FJsonObject> ErrObj;
		if (!Detail.IsEmpty() && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Detail), ErrObj) && ErrObj.IsValid())
		{
			FString ParsedDetail;
			if (ErrObj->TryGetStringField(TEXT("detail"), ParsedDetail) && !ParsedDetail.IsEmpty())
			{
				Detail = ParsedDetail;
			}
		}
		if (Code == 502 && Detail.IsEmpty())
		{
			return bChinese
				? TEXT("HTTP 502：本地后端未响应或被系统代理（如 Clash）拦截。请先点击“启动后端”并确认 127.0.0.1 走直连。")
				: TEXT("HTTP 502: Local backend unreachable or intercepted by system proxy (e.g. Clash). Click 'Start Backend' and ensure 127.0.0.1 bypasses proxy.");
		}
		return bChinese
			? FString::Printf(TEXT("请求失败 (HTTP %d)：%s"), Code, Detail.IsEmpty() ? TEXT("无详细返回") : *Detail)
			: FString::Printf(TEXT("Request rejected (HTTP %d): %s"), Code, Detail.IsEmpty() ? TEXT("empty response") : *Detail);
	}
}

void FPartiLlmSettingsClient::RequestConfigureLlm(
	const FString& BackendUrl,
	const FString& Provider,
	const FString& BaseUrl,
	const FString& Model,
	const FString& ApiKey,
	bool bClear,
	bool bChinese,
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

	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req =
		FPartiBackendClient::CreateLocalAwareRequest(BackendUrl + TEXT("/v1/settings/llm"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(Payload);
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete), bChinese](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, bChinese
					? TEXT("无法连接本地 Parti 后端（请先点击上方“启动后端”或运行 python -m parti --serve 18765）。")
					: TEXT("Failed to reach local Parti backend (click 'Start Backend' or run: python -m parti --serve 18765)."));
				return;
			}
			if (Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, FormatHttpFailure(Resp->GetResponseCode(), Resp->GetContentAsString(), bChinese));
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
						Callback.ExecuteIfBound(true, bChinese
							? TEXT("已清除 API Key，当前使用离线确定性建筑规划引擎。")
							: TEXT("LLM API Key cleared. Using deterministic rule planner."));
						return;
					}
					const FString Prov = (*LlmObj)->GetStringField(TEXT("provider"));
					const FString Mod = (*LlmObj)->GetStringField(TEXT("model"));
					const FString Masked = (*LlmObj)->GetStringField(TEXT("api_key_masked"));
					Callback.ExecuteIfBound(true, bChinese
						? FString::Printf(TEXT("已保存 LLM 配置：%s / %s（密钥 %s，仅存内存）。点击“测试连接”可验证真实连通性。"), *Prov, *Mod, *Masked)
						: FString::Printf(TEXT("LLM Saved: %s / %s (key %s, in-memory only). Click 'Test Connection' to verify live access."), *Prov, *Mod, *Masked));
					return;
				}
			}
			Callback.ExecuteIfBound(true, bChinese ? TEXT("LLM 配置已更新。") : TEXT("LLM settings updated."));
		});
	Req->ProcessRequest();
}

void FPartiLlmSettingsClient::RequestTestLlm(
	const FString& BackendUrl,
	bool bChinese,
	FOnPartiTextReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req =
		FPartiBackendClient::CreateLocalAwareRequest(BackendUrl + TEXT("/v1/settings/llm/test"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(TEXT("{\"timeout_s\":15}"));
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete), bChinese](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, bChinese
					? TEXT("无法连接本地 Parti 后端以执行 LLM 测试，请确认后端已启动。")
					: TEXT("Could not reach local Parti backend to run LLM connection test."));
				return;
			}
			if (Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, FormatHttpFailure(Resp->GetResponseCode(), Resp->GetContentAsString(), bChinese));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) && Root.IsValid())
			{
				const TSharedPtr<FJsonObject>* TestObj = nullptr;
				if (Root->TryGetObjectField(TEXT("test"), TestObj) && TestObj && TestObj->IsValid())
				{
					const bool bPass = (*TestObj)->GetBoolField(TEXT("ok"));
					const FString Msg = (*TestObj)->GetStringField(bChinese ? TEXT("detail_zh") : TEXT("detail_en"));
					Callback.ExecuteIfBound(bPass, Msg);
					return;
				}
			}
			Callback.ExecuteIfBound(false, bChinese ? TEXT("无法解析 LLM 测试结果。") : TEXT("Could not parse LLM test response."));
		});
	Req->ProcessRequest();
}

void FPartiLlmSettingsClient::RequestListLlmModels(
	const FString& BackendUrl,
	bool bChinese,
	FOnPartiModelsReceived OnComplete)
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Req =
		FPartiBackendClient::CreateLocalAwareRequest(BackendUrl + TEXT("/v1/settings/llm/models"));
	Req->SetVerb(TEXT("POST"));
	Req->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Req->SetContentAsString(TEXT("{\"timeout_s\":10}"));
	Req->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete), bChinese](FHttpRequestPtr, FHttpResponsePtr Resp, bool bOk)
		{
			TArray<FString> Models;
			if (!bOk || !Resp.IsValid())
			{
				Callback.ExecuteIfBound(false, Models, bChinese
					? TEXT("无法连接本地 Parti 后端以拉取模型列表。")
					: TEXT("Could not reach local Parti backend to list models."));
				return;
			}
			if (Resp->GetResponseCode() >= 300)
			{
				Callback.ExecuteIfBound(false, Models, FormatHttpFailure(Resp->GetResponseCode(), Resp->GetContentAsString(), bChinese));
				return;
			}
			TSharedPtr<FJsonObject> Root;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Resp->GetContentAsString()), Root) && Root.IsValid())
			{
				const bool bPass = Root->GetBoolField(TEXT("ok"));
				const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
				if (Root->TryGetArrayField(TEXT("models"), Arr) && Arr)
				{
					for (const TSharedPtr<FJsonValue>& V : *Arr)
					{
						FString Id;
						if (V.IsValid() && V->TryGetString(Id) && !Id.IsEmpty())
						{
							Models.Add(Id);
						}
					}
				}
				FString Msg;
				Root->TryGetStringField(bChinese ? TEXT("detail_zh") : TEXT("detail_en"), Msg);
				Callback.ExecuteIfBound(bPass, Models, Msg);
				return;
			}
			Callback.ExecuteIfBound(false, Models, bChinese ? TEXT("无法解析模型列表响应。") : TEXT("Could not parse model list response."));
		});
	Req->ProcessRequest();
}

