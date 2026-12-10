// Local setup for the agent service and Jev preferences, followed by the optional first exploration run.

using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;
using static Autopilot.Playtest.Editor.AutopilotUI;

namespace Autopilot.Playtest.Editor
{
    public sealed partial class AutopilotView
    {
        public bool SetupOpen;
        public int SetupStep = 1;
        public string SetupAccess = "";
        public string SetupChoice = "";
        public string SetupEmail = "";
        public bool SigningIn;
        string setupProblem = "";
        static bool finishedThisSession;

        bool ShowsSetup => !Uninstall.Holds && (SetupOpen || (!Application.isBatchMode && !finishedThisSession && !Preferences.Current.Onboarded
                                                              && EditorHost.Client?.Linked != true));

        public void OpenSetup()
        {
            SetupOpen = true;
            SetupStep = 1;
            SetupAccess = "";
            SetupChoice = "";
            SetupEmail = "";
            SigningIn = false;
            setupProblem = "";
            Changed();
            Refresh(true);
        }

        void GoToStep(int step)
        {
            SetupStep = Math.Max(1, Math.Min(4, step));
            setupProblem = "";
            if (SetupStep == 2) StartServiceForSetup();
            Changed();
            Refresh(true);
        }

        string SetupKey()
        {
            var c = EditorHost.Client;
            var s = PlaytestSettings.Get();
            var jev = JevConfig.Read();
            return $"setup|{SetupStep}|{Wide}|{setupProblem}|{jev.Provider}|{jev.BaseUrl}|{jev.Model}|{AgentService.Current}|{AgentService.Version}|{s.ServiceCommand.Length > 0}|{c != null && c.Connected}|{c != null && c.RunActive}|{MemoryHasSomething(c)}|{MemoryEmpty(c)}|{c?.AccountVersion}|{c?.Account?.JevError}|{c?.Problem}";
        }

        void BuildSetup()
        {
            content.Clear();
            var page = PageBox("setup" + (Wide ? " wide" : ""), true);
            page.Add(Stepper());
            if (SetupStep == 1) BuildSetupConfiguration(page);
            else if (SetupStep == 2) BuildSetupService(page);
            else if (SetupStep == 3) BuildSetupFinish(page);
            else BuildSetupFirstRun(page);
            if (!string.IsNullOrEmpty(setupProblem)) page.Add(Problem("red", setupProblem));
        }

        VisualElement Stepper()
        {
            var row = Row("stepper");
            var steps = new List<(string, bool)> { ("1 CONFIGURATION", SetupStep > 1), ("2 AGENT SERVICE", SetupStep > 2), ("3 FINISH", SetupStep > 3) };
            if (SetupStep == 4 || !MemoryHasSomething(EditorHost.Client)) steps.Add(("4 FIRST RUN", false));
            for (var i = 0; i < steps.Count; ++i)
            {
                var state = SetupStep == i + 1 ? "now" : steps[i].Item2 ? "done" : "todo";
                var step = Box("step " + state + (i > 0 ? " next" : ""));
                step.Add(Box("step-bar"));
                step.Add(L(steps[i].Item1, "lbl step-label"));
                row.Add(step);
            }
            return row;
        }

        void BuildSetupConfiguration(VisualElement page)
        {
            page.Add(Title("Configure Jev"));
            var card = Card("plate stack-10 setup-card");
            var config = JevConfig.Read();
            var configured = config.Validate(out _);
            card.Add(Para(configured ? $"Provider {config.Provider} · {config.Model}" : "Set the Jev provider, base URL, model, and API key in Unity Preferences.", "setup-text"));
            var accountError = EditorHost.Client?.Account?.JevError;
            if (!configured && !string.IsNullOrEmpty(accountError)) card.Add(Problem("red", accountError));
            card.Add(Btn("Open Jev settings", () => SettingsService.OpenUserPreferences("Preferences/Autopilot"), "small"));
            page.Add(card);
            StepNav(page, Btn("Continue", () => GoToStep(2), "primary wide-btn"));
        }

        static VisualElement Title(string text)
        {
            var head = Row("setup-head");
            head.Add(new Logo(20));
            head.Add(L(text, "setup-title"));
            return head;
        }

        static Label Para(string text, string classes = "small t-sec2")
        {
            var label = L(text, classes);
            label.style.whiteSpace = WhiteSpace.Normal;
            return label;
        }

        // -- step 2: the agent service ---------------------------------------------------------------------------

        /// <summary>The agent service at another address (the Agent service URL): the editor doesn't start it.</summary>
        static bool ServiceElsewhere(PlaytestSettings s) => !string.IsNullOrEmpty(s.Url) && s.Url != PlaytestClient.DefaultUrl;

        public const string WaitingForServiceLine = "Waiting for the agent service: start it with autopilot serve.";

        void StartServiceForSetup()
        {
            if (ServiceElsewhere(PlaytestSettings.Get())) return;
            if (AgentService.Current == AgentService.Phase.Idle) AgentService.Start();
        }

        void BuildSetupService(VisualElement page)
        {
            var phase = AgentService.Current;
            page.Add(Title("Set up the agent service"));

            VisualElement Later() => Btn("I’ll do it later", () => GoToStep(3), "quiet");
            VisualElement Waiting()
            {
                var b = Btn("Continue", () => GoToStep(3), "primary wide-btn");
                b.SetEnabled(false);
                return b;
            }

            // (the agent service at another address: the editor doesn't start it; Continue once it is connected)
            var client = EditorHost.Client;
            if (ServiceElsewhere(PlaytestSettings.Get()) && (client == null || !client.Connected))
            {
                var wait = Card("plate stack-10 setup-card");
                var head = Row();
                head.Add(Dot(Amber));
                head.Add(L(WaitingForServiceLine, "body-500 grow"));
                wait.Add(head);
                page.Add(wait);
                StepNav(page, Later(), Waiting());
                return;
            }
            if (ServiceElsewhere(PlaytestSettings.Get())) phase = AgentService.Phase.Running;

            switch (phase)
            {
                case AgentService.Phase.Running:
                {
                    var ok = Card("plate plate-row status-ready" + (Wide ? "" : " wrap"));
                    ok.Add(new Check());
                    var words = Box("col grow");
                    words.Add(L("Agent service ready", "ready-title"));
                    words.Add(Para("Starts with your editor", "small t-sec2"));
                    if (!Wide) words.Add(L(AgentService.Url, "ready-url"));
                    ok.Add(words);
                    if (Wide) ok.Add(L(AgentService.Url, "ready-url nowrap"));
                    page.Add(ok);
                    StepNav(page, Btn("Continue", () => GoToStep(3), "primary wide-btn"));
                    return;
                }
                case AgentService.Phase.NotInstalled:
                {
                    var card = Card("plate stack-10 setup-card");
                    var head = Row();
                    head.Add(Dot(Amber));
                    head.Add(L("Not installed on this computer", "body-500 grow"));
                    card.Add(head);
                    card.Add(Para(NotInstalledLine, "setup-text"));
                    page.Add(card);
                    StepNav(page, Later(), Btn("Install", AgentService.Install, "primary wide-btn"));
                    return;
                }
                case AgentService.Phase.Installing:
                    page.Add(StatusLine(Progress("Installing the agent service…", "body-500")));
                    StepNav(page, Waiting());
                    return;
                case AgentService.Phase.Starting:
                    page.Add(StatusLine(Progress("Starting the agent service…", "body-500")));
                    StepNav(page, Waiting());
                    return;
                case AgentService.Phase.Failed:
                case AgentService.Phase.InstallFailed:
                {
                    var card = Card("plate stack-10 setup-card bad");
                    ServiceProblem(card, phase);
                    var b = Box("buttons");
                    b.Add(Btn(ViewLogs, AgentService.OpenLog, "small"));
                    b.Add(Btn("Try again", AgentService.TryAgain, "primary small"));
                    card.Add(b);
                    page.Add(card);
                    StepNav(page, Later());
                    return;
                }
                case AgentService.Phase.NoInstaller:
                {
                    var box = Card("plate stack-10 setup-card");
                    ServiceProblem(box, phase);
                    page.Add(box);
                    StepNav(page, Later());
                    return;
                }
                default:
                    // (opened again after a script reload, or it ended meanwhile: start it)
                    EditorApplication.delayCall += StartServiceForSetup;
                    page.Add(StatusLine(Progress("Starting the agent service…", "body-500")));
                    StepNav(page, Waiting());
                    return;
            }
        }

        /// <summary>Step 2's Not installed line.</summary>
        public const string NotInstalledLine = "One-time installation takes approximately 1 minute.";

        /// <summary>Step 2's buttons, under a rule: Back on the left and the others on the right when wide; when
        /// narrow, the others full width (the last, the main one, first) and Back under them.</summary>
        void StepNav(VisualElement page, params VisualElement[] buttons)
        {
            var back = Btn("Back", () => GoToStep(1), "quiet");
            if (Wide)
            {
                var nav = Row("setup-nav wrap");
                nav.Add(back);
                nav.Add(Spacer());
                foreach (var b in buttons)
                {
                    b.AddToClassList("nav-btn");
                    nav.Add(b);
                }
                page.Add(nav);
                return;
            }
            var col = Box("col setup-nav-narrow");
            for (var i = buttons.Length - 1; i >= 0; --i)
            {
                var b = buttons[i];
                b.AddToClassList("stretch");
                if (b.ClassListContains("quiet")) b.AddToClassList("outline");
                col.Add(b);
            }
            back.AddToClassList("back");
            col.Add(back);
            page.Add(col);
        }

        /// <summary>Something going, on a plate with the info border (installing, starting, checking).</summary>
        static VisualElement StatusLine(VisualElement inner)
        {
            var box = Card("plate plate-row going status-line");
            box.Add(inner);
            inner.style.flexGrow = 1;
            return box;
        }

        /// <summary>Why the agent service isn't running, and what to do (in a card).</summary>
        void ServiceProblem(VisualElement card, AgentService.Phase phase)
        {
            if (phase != AgentService.Phase.NoInstaller)
            {
                // (the board's headline; what the agent service said under it, in mono)
                card.Add(Para(ServiceDidntStart, "t-red"));
                if (!string.IsNullOrEmpty(AgentService.Problem)) card.Add(Para(AutopilotText.Breakable(AgentService.Problem), "mono small t-muted breaks service-detail"));
                return;
            }
            // A repository checkout: no installer in the package; the command that starts it, or autopilot serve
            var head = Row();
            head.Add(Dot(Amber));
            head.Add(L("No agent service found", "body-500 grow"));
            card.Add(head);
            var s = PlaytestSettings.Get();
            var command = Box("col");
            command.Add(Lbl("Agent service command", "field-label"));
            var row = Row();
            var field = Field(s.ServiceCommand, false, v =>
            {
                s.ServiceCommand = v.Trim();
                s.Save();
            }, "e.g. C:\\autopilot\\.venv\\Scripts\\python.exe -m autopilot");
            field.AddToClassList("grow");
            field.AddToClassList("mono-field");
            row.Add(field);
            var start = Btn("Start", () =>
            {
                AgentService.TryAgain();
                Refresh(true);
            });
            start.style.marginLeft = 6;
            row.Add(start);
            command.Add(row);
            card.Add(command);
            var serve = Row("wrap serve-row");
            serve.Add(L("Or run", "t-sec2"));
            serve.Add(L("autopilot serve", "code"));
            serve.Add(Btn("Copy", () => EditorGUIUtility.systemCopyBuffer = "autopilot serve", "quiet small"));
            card.Add(serve);
        }

        void BuildSetupFinish(VisualElement page)
        {
            page.Add(Title("Ready to use Autopilot"));
            var card = Card("plate stack-10 setup-card");
            card.Add(Para("Jev settings are stored in preferences.json for this computer. Run history, recordings, and project memory remain available in their existing locations.", "setup-text"));
            page.Add(card);
            var buttons = Row("setup-nav wrap");
            buttons.Add(Btn("Back", () => GoToStep(2), "quiet"));
            buttons.Add(Spacer());
            buttons.Add(Btn(MemoryHasSomething(EditorHost.Client) ? "Finish" : "Next", FinishSetup, "primary wide-btn"));
            page.Add(buttons);
        }

        void FinishSetup()
        {
            if (!Preferences.Update(new Dictionary<string, object> { ["onboarded"] = true }))
                AutopilotStatus.Say(AutopilotStatus.SetupNotSaved(Preferences.DefaultPath, Preferences.LastError));
            finishedThisSession = true;
            var offer = !MemoryHasSomething(EditorHost.Client);
            if (offer)
            {
                SetupOpen = true;
                SetupStep = 4;
                Changed();
            }
            else EndSetup();
            EditorHost.Connect();
            Refresh(true);
        }

        void EndSetup()
        {
            SetupOpen = false;
            SetupStep = 1;
            SetupAccess = "";
            SetupChoice = "";
            SetupEmail = "";
            SigningIn = false;
            Changed();
        }

        // -- step 4: the first run, offered when the agent service remembers nothing about this game ---------------

        /// <summary>Whether the agent service said it remembers something about this game (its memory_state: earlier
        /// runs, notes, code of its own). False while it hasn't said.</summary>
        internal static bool MemoryHasSomething(PlaytestClient client) =>
            client != null && client.MemoryKnown && (client.MemoryRuns > 0 || client.MemoryNotes || client.MemoryLib);

        /// <summary>Whether the agent service said it remembers nothing about this game (the Memory line's "empty").</summary>
        internal static bool MemoryEmpty(PlaytestClient client) =>
            client != null && client.MemoryKnown && client.MemoryRuns == 0 && !client.MemoryNotes && !client.MemoryLib;

        /// <summary>A setup card's heading and optional status tag.</summary>
        static VisualElement CardHead(string label, VisualElement tag = null)
        {
            var head = Row("wrap");
            head.Add(Lbl(label));
            if (tag != null)
            {
                tag.style.marginLeft = 8;
                head.Add(tag);
            }
            return head;
        }

        public const string FirstRunTitle = "Let Autopilot learn your game";
        public const string FirstRunLine = "You’ve never used Autopilot with this game before. To help Autopilot understand your game, use this first exploration run and watch it improve. Autopilot still works if you skip this step.";

        void BuildSetupFirstRun(VisualElement page)
        {
            page.Add(Title(FirstRunTitle));
            var client = EditorHost.Client;
            if (!MemoryEmpty(client))
            {
                // Connecting with the choices made, or connected and not told yet what is remembered (with something
                // remembered, the setup closes by itself: Refresh)
                var connected = client != null && client.Connected;
                page.Add(StatusLine(Progress(connected ? "Checking what Autopilot remembers about this game…" : "Connecting to the agent service…", "body-500")));
                if (!connected && client != null && !string.IsNullOrEmpty(client.Problem)) page.Add(Problem("amber", client.Problem));
                var skip = Box("buttons");
                skip.Add(Btn("Skip", SkipFirstRun, "quiet"));
                page.Add(skip);
                return;
            }

            var card = Card("plate stack-10 setup-card");
            card.Add(CardHead("Explore your game", Tag("Recommended", "lime")));
            card.Add(Para(FirstRunLine, "setup-text"));
            var s = PlaytestSettings.Get();
            var minutesRow = Row("minutes-row");
            minutesRow.Add(Lbl("Minutes", "minutes-key"));
            var minutes = NumField(Math.Max(1, s.ExploreMinutes), "time-limit-field");
            minutes.RegisterValueChangedCallback(e =>
            {
                // (1 to 600 minutes)
                var kept = Math.Min(MaxMinutes, Math.Max(1, e.newValue));
                if (kept != e.newValue) minutes.SetValueWithoutNotify(kept);
                s.ExploreMinutes = kept;
                s.Save();
            });
            minutesRow.Add(minutes);
            card.Add(minutesRow);
            var buttons = Box("buttons ruled");
            var explore = Btn("Explore and finish", ExploreAndFinish, "primary wide-btn");
            // (not now: greyed, its tooltip saying why; pressed, the status line too)
            var ready = client.Connected && !client.RunActive;
            explore.EnableInClassList("off", !ready);
            if (!ready) explore.tooltip = client.RunActive ? AutopilotStatus.RunBusy : AutopilotStatus.RunOffline;
            buttons.Add(explore);
            buttons.Add(Btn("Skip and finish", SkipFirstRun, "quiet"));
            card.Add(buttons);
            page.Add(card);
        }

        /// <summary>Step 4's Explore and finish: an Explore run for the minutes set (its kind said in the frame: the
        /// agent service doesn't read it from words), shown live, and the setup closed.</summary>
        internal void ExploreAndFinish()
        {
            var frame = ExploreFrame(PlaytestSettings.Get().ExploreMinutes, PlaytestSettings.Get().DesignBrief);
            if (!AutopilotSession.Start(frame, "Explore"))
            {
                setupProblem = "The Explore run couldn’t start: Autopilot isn’t connected to the agent service, or a run is going.";
                Refresh(true);
                return;
            }
            EndSetup();
            Composing = false;
            Page = "runs";
            Tab = "result";
            Changed();
            Refresh(true);
        }

        internal void SkipFirstRun()
        {
            EndSetup();
            Refresh(true);
        }
    }
}
