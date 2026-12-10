#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "PlaytestJson.h"
#include "PlaytestPreferences.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FPlaytestPreferencesJevTest, "AutopilotPlaytest.Preferences.Jev",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FPlaytestPreferencesJevTest::RunTest(const FString& Parameters)
{
	const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"), TEXT("JevPreferences"), FGuid::NewGuid().ToString());
	IFileManager::Get().MakeDirectory(*Dir, true);
	FPlaytestJevConfig Jev;
	Jev.Provider = TEXT("custom-jev");
	Jev.BaseUrl = TEXT("https://jev.example.com");
	Jev.ApiKey = TEXT("secret123");
	Jev.Model = TEXT("jev-model");
	FString Error;
	TestTrue(TEXT("valid configuration"), PlaytestPreferences::ValidateJev(Jev, false, Error));
	TestFalse(TEXT("base URL is required"), PlaytestPreferences::ValidateJev(FPlaytestJevConfig(), false, Error));
	TestTrue(TEXT("validation explains failure"), !Error.IsEmpty());
	Jev.BaseUrl = TEXT("https://jev.example.com");
	Jev.ApiKey.Reset();
	TestTrue(TEXT("blank key can keep an existing key"), PlaytestPreferences::ValidateJev(Jev, true, Error));
	TestFalse(TEXT("blank first key rejected"), PlaytestPreferences::ValidateJev(Jev, false, Error));
	Jev.ApiKey = TEXT("bad key");
	TestFalse(TEXT("whitespace in key rejected"), PlaytestPreferences::ValidateJev(Jev, true, Error));
	Jev.ApiKey = TEXT("secret123");
	const FString Initial = TEXT("{\"custom_root\":42,\"jev\":{\"custom_jev\":\"keep\"}}\n");
	FFileHelper::SaveStringToFile(Initial, *PlaytestPreferences::PreferencesPath(Dir));
	TestTrue(TEXT("saved"), PlaytestPreferences::SaveJev(Jev, Dir));
	FString SavedText;
	FFileHelper::LoadFileToString(SavedText, *PlaytestPreferences::PreferencesPath(Dir));
	const TSharedPtr<FJsonObject> Json = PlaytestJson::Parse(SavedText);
	TestTrue(TEXT("unknown root key kept"), Json.IsValid() && Json->HasField(TEXT("custom_root")));
	const TSharedPtr<FJsonObject>* SavedJev = nullptr;
	TestTrue(TEXT("Jev object saved"), Json.IsValid() && Json->TryGetObjectField(TEXT("jev"), SavedJev) && SavedJev);
	if (SavedJev && SavedJev->IsValid())
	{
		TestTrue(TEXT("unknown Jev key kept"), (*SavedJev)->HasField(TEXT("custom_jev")));
		TestEqual(TEXT("provider saved"), (*SavedJev)->GetStringField(TEXT("provider")), FString(TEXT("custom-jev")));
	}
	IFileManager::Get().DeleteDirectory(*Dir, false, true);
	return true;
}

#endif
