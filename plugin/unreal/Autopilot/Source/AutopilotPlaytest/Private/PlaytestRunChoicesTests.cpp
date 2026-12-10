#include "Misc/AutomationTest.h"
#include "PlaytestAccount.h"
#include "PlaytestJson.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FPlaytestRunChoicesProtocolTest, "AutopilotPlaytest.RunChoices.Protocol",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FPlaytestRunChoicesProtocolTest::RunTest(const FString& Parameters)
{
	FPlaytestAccount Account;
	const TSharedPtr<FJsonObject> Frame = PlaytestJson::Parse(TEXT(
		"{\"type\":\"account\",\"mode\":\"own_keys\",\"jev\":{\"configured\":true,\"provider\":\"custom\","
		"\"base_url\":\"https://jev.example\",\"model\":\"model-a\",\"api_key\":\"••••1234\"},"
		"\"keys\":{\"decision\":\"••••1234\",\"llm\":\"••••5678\"},\"coding_agent\":\"opencode\","
		"\"llm_provider\":\"openai\",\"run_choices\":{\"agents\":[{\"id\":\"opencode\",\"label\":\"OpenCode\","
		"\"models\":[{\"id\":\"model-a\",\"label\":\"Model A\"},{\"id\":\"model-b\"}]}],"
		"\"chosen\":{\"agent\":\"opencode\",\"model\":\"model-b\"}}}"));
	TestTrue(TEXT("account frame parsed"), PlaytestAccount::ParseAccount(Frame, Account));
	TestTrue(TEXT("Jev configured"), Account.bJevConfigured);
	TestEqual(TEXT("Jev endpoint"), Account.JevBaseUrl, FString(TEXT("https://jev.example")));
	TestEqual(TEXT("masked Jev key"), Account.JevKey, FString(TEXT("••••1234")));
	TestEqual(TEXT("LLM provider"), Account.LlmProvider, FString(TEXT("openai")));
	TestEqual(TEXT("two model choices"), Account.RunChoices.Items.Num(), 2);
	TestEqual(TEXT("chosen model"), Account.RunChoices.Chosen.Model, FString(TEXT("model-b")));
	bool bMissing = false;
	const int32 Selected = PlaytestAccount::StartRunModel(Account.RunChoices, FPlaytestRunPick(), false, bMissing);
	TestEqual(TEXT("saved choice selected"), Account.RunChoices.Items[Selected].Model, FString(TEXT("model-b")));
	TestFalse(TEXT("no missing project choice"), bMissing);
	TSharedRef<FJsonObject> Start = MakeShared<FJsonObject>();
	PlaytestAccount::AddRunPick(Start, Account.RunChoices, Account.RunChoices.Items[0]);
	TestEqual(TEXT("agent in start frame"), Start->GetStringField(TEXT("agent")), FString(TEXT("opencode")));
	TestFalse(TEXT("no legacy choice flag"), Start->HasField(TEXT("own")));
	return true;
}

#endif
