#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

struct AUTOPILOTPLAYTEST_API FPlaytestRunPick
{
	FString Agent;
	FString Model;
	bool IsSet() const { return !Agent.IsEmpty() && !Model.IsEmpty(); }
};

struct AUTOPILOTPLAYTEST_API FPlaytestRunModel
{
	FString Agent;
	TArray<FString> Agents;
	FString Model;
	FString Label;
	bool bPlayable = true;
	FString Reason;
};

struct AUTOPILOTPLAYTEST_API FPlaytestRunChoices
{
	bool bOffered = false;
	bool bCommandLine = false;
	TArray<FPlaytestRunModel> Items;
	FPlaytestRunPick Chosen;
};

struct AUTOPILOTPLAYTEST_API FPlaytestAccount
{
	bool bKnown = false;
	FString Mode;
	bool bJevConfigured = false;
	FString JevProvider;
	FString JevBaseUrl;
	FString JevModel;
	FString JevKey;
	FString JevError;
	FString DecisionKey;
	FString LlmKey;
	FString CodingAgent = TEXT("opencode");
	bool bCodingAgentSent = false;
	FString LlmProvider = TEXT("anthropic");
	bool bLlmProviderSent = false;
	FPlaytestRunChoices RunChoices;
};

enum class EPlaytestAccountKind : uint8
{
	NotSetUp,
	OwnKeys,
};

namespace PlaytestAccount
{
	AUTOPILOTPLAYTEST_API EPlaytestAccountKind UsageKind(const FPlaytestAccount& Account);
	AUTOPILOTPLAYTEST_API bool ParseAccount(const TSharedPtr<FJsonObject>& Message, FPlaytestAccount& Out);
	constexpr int32 MaxRunModels = 250;
	AUTOPILOTPLAYTEST_API bool ParseRunChoices(const TSharedPtr<FJsonObject>& Json, FPlaytestRunChoices& Out);
	AUTOPILOTPLAYTEST_API int32 FindRunModel(const FPlaytestRunChoices& Choices, const FPlaytestRunPick& Pick);
	AUTOPILOTPLAYTEST_API int32 StartRunModel(const FPlaytestRunChoices& Choices, const FPlaytestRunPick& Project, bool bPickedHere, bool& bOutProjectMissing);
	AUTOPILOTPLAYTEST_API FPlaytestRunPick PickOf(const FPlaytestRunModel& Item);
	AUTOPILOTPLAYTEST_API void AddRunPick(const TSharedRef<FJsonObject>& Frame, const FPlaytestRunChoices& Choices, const FPlaytestRunModel& Item);
	AUTOPILOTPLAYTEST_API const TArray<FString>& CodingAgents();
	AUTOPILOTPLAYTEST_API FString AgentName(const FString& Agent);
	AUTOPILOTPLAYTEST_API FString AgentProvider(const FString& Agent);
	AUTOPILOTPLAYTEST_API const TArray<FString>& LlmProviders();
	AUTOPILOTPLAYTEST_API FString ProviderName(const FString& Provider);
	AUTOPILOTPLAYTEST_API FString PickAgent(const FPlaytestAccount& Account, const FString& Saved);
	AUTOPILOTPLAYTEST_API FString PickProvider(const FPlaytestAccount& Account, const FString& Saved);
	AUTOPILOTPLAYTEST_API FString SavedKeysLine(const FPlaytestAccount& Account);
}
