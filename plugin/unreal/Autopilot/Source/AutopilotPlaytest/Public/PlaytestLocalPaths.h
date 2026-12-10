#pragma once

#include "CoreMinimal.h"

namespace PlaytestLocalPaths
{
	/** The local Autopilot settings directory shared with the agent service. */
	AUTOPILOTPLAYTEST_API FString SettingsDir();

	/** URL in a local agent-service announcement, or empty when it is unavailable. */
	AUTOPILOTPLAYTEST_API FString AnnouncedUrl(const TCHAR* File);
}
