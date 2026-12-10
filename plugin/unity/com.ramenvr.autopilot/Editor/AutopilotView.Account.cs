// The Settings page's account card shows the local Jev configuration and agent service status.

using UnityEditor;
using UnityEngine.UIElements;
using static Autopilot.Playtest.Editor.AutopilotUI;

namespace Autopilot.Playtest.Editor
{
    public sealed partial class AutopilotView
    {
        public const string ServiceRunning = "Agent service: running";

        static VisualElement ServiceLine()
        {
            var row = Box("account-line wrap");
            switch (AgentService.Current)
            {
                case AgentService.Phase.Running:
                    row.Add(Dot(Success, 6));
                    row.Add(L(ServiceRunning, "account-words"));
                    row.Add(L(AgentService.Url, "account-url nowrap"));
                    break;
                case AgentService.Phase.Starting:
                    row.Add(new Spinner());
                    row.Add(Para("Starting the agent service…", "account-words grow"));
                    break;
                case AgentService.Phase.Installing:
                    row.Add(new Spinner());
                    row.Add(Para("Installing the agent service…", "account-words grow"));
                    break;
                case AgentService.Phase.NotInstalled:
                case AgentService.Phase.NoInstaller:
                    row.Add(Dot(Amber, 6));
                    row.Add(Para("Agent service: not installed", "account-words t-amber grow"));
                    break;
                case AgentService.Phase.Failed:
                case AgentService.Phase.InstallFailed:
                    row.Add(Dot(Red, 6));
                    row.Add(Para(ServiceDidntStart, "account-words t-red grow"));
                    row.tooltip = AgentService.Problem ?? "";
                    row.Add(Btn(ViewLogs, AgentService.OpenLog, "small"));
                    break;
                default:
                    row.Add(Dot(Muted, 6));
                    row.Add(Para("Agent service: starts when Autopilot connects", "account-words grow"));
                    break;
            }
            return row;
        }

        static string AccountCornerKind(AccountInfo account) => account != null && account.JevConfigured ? "jev" : "none";

        VisualElement AccountCorner()
        {
            var account = EditorHost.Client?.Account;
            var config = JevConfig.Read();
            var configured = config.Validate(out _);
            var card = Card("plate stack-10 account");
            var head = Row("wrap");
            head.Add(Lbl("Local configuration"));
            var tag = Tag(configured ? "Jev ready" : "Jev not configured", configured ? "lime" : "amber");
            tag.style.marginLeft = 8;
            head.Add(tag);
            card.Add(head);
            if (configured)
            {
                card.Add(Para(config.Provider, "big breaks"));
                card.Add(Para(config.BaseUrl + " · " + config.Model, "t-sec2 breaks"));
                if (!string.IsNullOrEmpty(account?.JevApiKey)) card.Add(Para("Saved on this computer: " + account.JevApiKey, "keys-line breaks"));
            }
            else
            {
                card.Add(Para("Set the provider, base URL, model, and API key in Unity Preferences.", "t-sec2 breaks"));
                if (!string.IsNullOrEmpty(account?.JevError)) card.Add(Problem("red", account.JevError));
            }
            card.Add(ServiceLine());
            var buttons = Box("buttons ruled");
            buttons.Add(Btn("Open Jev settings", () => SettingsService.OpenUserPreferences("Preferences/Autopilot"), "small"));
            buttons.Add(RerunSetupButton("quiet small"));
            card.Add(buttons);
            return card;
        }
    }
}
