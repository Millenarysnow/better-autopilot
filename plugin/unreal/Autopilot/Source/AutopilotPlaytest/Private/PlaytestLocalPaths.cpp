#include "PlaytestLocalPaths.h"

#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Misc/Paths.h"
#include "PlaytestAgentService.h"

namespace PlaytestLocalPaths
{
	FString SettingsDir()
	{
#if PLATFORM_WINDOWS
		const FString Base = FPlatformProcess::UserSettingsDir();
#elif PLATFORM_MAC
		const FString Base = FPaths::Combine(FPlatformProcess::UserHomeDir(), TEXT("Library"), TEXT("Application Support"));
#else
		const FString Xdg = FPlatformMisc::GetEnvironmentVariable(TEXT("XDG_CONFIG_HOME"));
		const FString Base = Xdg.IsEmpty() ? FPaths::Combine(FPlatformProcess::UserHomeDir(), TEXT(".config")) : Xdg;
#endif
		return FPaths::Combine(Base, TEXT("Autopilot"));
	}

	FString AnnouncedUrl(const TCHAR* File)
	{
		FPlaytestAnnouncement Announcement;
		return PlaytestAgentService::ReadAnnouncement(SettingsDir(), File, Announcement) ? Announcement.Url : FString();
	}
}
