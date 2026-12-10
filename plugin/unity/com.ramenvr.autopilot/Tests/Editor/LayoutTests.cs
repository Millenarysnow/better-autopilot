// Layout coverage for the playtest window, setup, run history, controls, recordings, and removal flows.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Autopilot.Playtest.Editor;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace Autopilot.Playtest.Tests
{
    public class LayoutTests
    {
        static readonly Vector2Int[] Sizes =
        {
            new Vector2Int(320, 900), new Vector2Int(360, 640), new Vector2Int(560, 480), new Vector2Int(900, 400), new Vector2Int(1400, 900),
        };

        const string ServiceUrl = "ws://127.0.0.1:51734/v1/bridge";
        const string InstallProblem = @"Couldn't install the agent service (see C:\Users\someone\AppData\Local\Autopilot\logs\install-20261013-141502.log)";

        ScriptableObject owner;
        IDisposable panelHandle;
        IPanel panel;
        MethodInfo validate;
        VisualElement host;
        string folderWas, folder;
        PlaytestClient clientWas;
        PlaytestClient client;
        readonly List<string> sent = new List<string>();
        string promptWas;
        int minutesWas;
        int timeLimitWas;

        [SetUp]
        static MethodInfo FindMethod(Type t, string name)
        {
            for (; t != null; t = t.BaseType)
            {
                var m = t.GetMethod(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly, null, Type.EmptyTypes, null);
                if (m != null) return m;
            }
            return null;
        }

        // -- a client with no socket ----------------------------------------------------------------------------

        PlaytestClient Client()
        {
            if (client != null) return client;
            client = new PlaytestClient(EditorHost.Instance) { TestWire = s => sent.Add(s) };
            client.TestConnected(true);
            client.TestReceive("{\"type\": \"welcome\", \"role\": \"editor\", \"session\": \"layout\", \"features\": [\"account\", \"steer\", \"detectors\"]}");
            EditorHost.TestClient(client);
            return client;
        }

        bool SentAccount() => sent.Any(s => Json.Str(Json.ParseObject(s), "type") == "account");

        // -- laying a page out ---------------------------------------------------------------------------------------

        void Layout()
        {
            validate.Invoke(panel, null);
            validate.Invoke(panel, null);
        }

        AutopilotView Show(Vector2Int size, Action<AutopilotView> before, Action<AutopilotView> after = null)
        {
            host.Clear();
            host.style.width = size.x;
            host.style.height = size.y;
            var view = new AutopilotView();
            before?.Invoke(view);
            host.Add(view);
            view.SetWide(size.x > AutopilotView.WideFrom);
            view.Refresh(true);
            after?.Invoke(view);
            Layout();
            return view;
        }

        static bool Shown(VisualElement e, VisualElement top)
        {
            for (var x = e; x != null && x != top; x = x.parent)
                if (x.resolvedStyle.display == DisplayStyle.None || x.resolvedStyle.visibility == Visibility.Hidden)
                    return false;
            return true;
        }

        static bool InsideAny(VisualElement e, VisualElement top, Func<VisualElement, bool> what)
        {
            for (var x = e.parent; x != null && x != top; x = x.parent)
                if (what(x))
                    return true;
            return false;
        }

        /// <summary>Whether the element hides what overflows it: the window's USS does for .nowrap labels and the
        /// usage tables' cells (IResolvedStyle has no overflow to ask), Unity for a ScrollView's viewport.</summary>
        static bool Clips(VisualElement e)
        {
            return e.ClassListContains("nowrap") || e.ClassListContains("unity-scroll-view__content-viewport")
                   || (e is Label && e.parent != null && e.parent.ClassListContains("urow"))
                   || e.style.overflow.value == Overflow.Hidden;
        }

        static string Name(VisualElement e)
        {
            var text = e is TextElement t ? $" \"{AutopilotText.Short(t.text, 40)}\"" : "";
            return $"{e.GetType().Name}.{string.Join(".", e.GetClasses())}{text}";
        }

        /// <summary>Every problem with the layout now, in words (none: it fits).</summary>
        List<string> Problems(string what, Vector2Int size, out int measured)
        {
            var problems = new List<string>();
            measured = 0;
            var window = host.worldBound;
            var view = host[0];
            if (Mathf.Abs(view.layout.width - size.x) > 0.5f || Mathf.Abs(view.layout.height - size.y) > 0.5f)
                problems.Add($"the view is {view.layout.width}x{view.layout.height}");
            foreach (var e in host.Query<VisualElement>().ToList())
            {
                if (e == host || !Shown(e, host)) continue;
                if (InsideAny(e, host, x => x is TextInputBaseField<string> || x is TextInputBaseField<int> || x.ClassListContains("unity-scroller") || x is Toggle))
                    continue;  // (a field's own insides: its text scrolls in it)
                if (e.ClassListContains("unity-scroller")) continue;
                if (e.resolvedStyle.position == Position.Absolute && e != view) continue;
                var r = e.worldBound;
                if (float.IsNaN(r.x) || float.IsNaN(r.width)) continue;
                if (r.width <= 0.01f && r.height <= 0.01f) continue;
                if (r.xMin < window.xMin - 0.5f || r.xMax > window.xMax + 0.5f)
                    problems.Add($"{Name(e)} spans x {r.xMin:0.#}..{r.xMax:0.#}, outside the window's 0..{size.x}");
                var inScroll = InsideAny(e, host, x => x is ScrollView);
                if (!inScroll && r.yMax > window.yMax + 0.5f)
                    problems.Add($"{Name(e)} ends at y {r.yMax:0.#}, below the window's {size.y} (and doesn't scroll)");
                var parent = e.parent;
                if (parent != null && parent != host && !(parent.ClassListContains("unity-scroll-view__content-viewport")) && !Clips(parent))
                {
                    var pr = parent.worldBound;
                    if (r.xMin < pr.xMin - 0.5f || r.xMax > pr.xMax + 0.5f)
                        problems.Add($"{Name(e)} spans x {r.xMin:0.#}..{r.xMax:0.#}, out of its {Name(parent)} ({pr.xMin:0.#}..{pr.xMax:0.#})");
                }
                if (e is TextElement label && !(e is Button) && !string.IsNullOrEmpty(label.text))
                {
                    if (r.height > 0.5f && r.width > 0.5f) ++measured;
                    var clipped = Clips(label) && label.resolvedStyle.textOverflow == TextOverflow.Ellipsis;
                    if (clipped) continue;
                    var nowrap = label.resolvedStyle.whiteSpace == WhiteSpace.NoWrap;
                    var room = label.contentRect.width;
                    var need = label.MeasureTextSize(label.text, nowrap ? 0 : room, nowrap ? VisualElement.MeasureMode.Undefined : VisualElement.MeasureMode.AtMost,
                        0, VisualElement.MeasureMode.Undefined);
                    if (need.x > room + 1f)
                        problems.Add($"{Name(e)}: its text needs {need.x:0.#} px, it has {room:0.#}");
                }
            }
            // The key inputs' placeholders fit their boxes (a field's insides aren't checked above: its text scrolls)
            foreach (var key in host.Query<TextField>(className: "key-input").ToList())
            {
                if (!Shown(key, host)) continue;
                var placeholder = key.textEdition.placeholder;
                var room = PlaceholderRoom(key);
                var need = PlaceholderNeeds(key);
                if (string.IsNullOrEmpty(placeholder) || float.IsNaN(room)) continue;
                if (need > room + 0.5f)
                    problems.Add($"the placeholder \"{placeholder}\" needs {need:0.#} px, its input has {room:0.#}");
            }
            // The composer's box: its placeholder fits it (it wraps in the box: every word fits a line, the lines its height)
            foreach (var box in host.Query<TextField>(className: "prompt-input").ToList())
            {
                if (!Shown(box, host)) continue;
                var placeholder = box.textEdition.placeholder;
                var input = box.Q(className: "unity-base-text-field__input");
                var text = box.Q<TextElement>();
                if (string.IsNullOrEmpty(placeholder) || input == null || text == null) continue;
                var room = input.contentRect;
                foreach (var word in placeholder.Split(' '))
                {
                    var w = text.MeasureTextSize(word, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x;
                    if (w > room.width + 0.5f) problems.Add($"the placeholder's word \"{word}\" needs {w:0.#} px, the box has {room.width:0.#}");
                }
                var need = text.MeasureTextSize(placeholder, room.width, VisualElement.MeasureMode.AtMost, 0, VisualElement.MeasureMode.Undefined);
                if (need.y > room.height + 0.5f) problems.Add($"the placeholder \"{placeholder}\" needs {need.y:0.#} px of height, the box has {room.height:0.#}");
            }
            foreach (var page in host.Query(className: "page").ToList())
            {
                if (!Shown(page, host)) continue;
                var r = page.worldBound;
                // (each page's own max width: the composer 620, Settings 640, the setup 600, the agent service card 540; a
                // run's pages none)
                var max = page.resolvedStyle.maxWidth;
                var limit = max.keyword == StyleKeyword.Undefined && max.value > 0 ? max.value : float.PositiveInfinity;
                if (r.width > limit + 0.5f) problems.Add($"the page is {r.width:0.#} px wide, more than its {limit:0.#}");
                // (centred in what shows of its ScrollView: the viewport, beside the scroll bar when there is one)
                var sv = page.GetFirstAncestorOfType<ScrollView>();
                var pr = sv != null ? sv.contentViewport.worldBound : page.parent.worldBound;
                if (pr.width > limit + 1 && Mathf.Abs((r.xMin - pr.xMin) - (pr.xMax - r.xMax)) > 1f)
                    problems.Add($"the page isn't centred ({r.xMin - pr.xMin:0.#} px left, {pr.xMax - r.xMax:0.#} px right)");
            }
            return problems.Select(p => $"{what} at {size.x}x{size.y}: {p}").ToList();
        }

        /// <summary>The width a text field's text has: its input box's, inside its padding and border.</summary>
        static float PlaceholderRoom(TextField f)
        {
            var input = f.Q(className: "unity-base-text-field__input");
            return input == null ? float.NaN : input.contentRect.width;
        }

        /// <summary>The width a text field's placeholder takes in the field's own font.</summary>
        static float PlaceholderNeeds(TextField f)
        {
            var text = f.Q<TextElement>();
            return text == null ? 0 : text.MeasureTextSize(f.textEdition.placeholder ?? "", 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x;
        }

        /// <summary>The words shown (labels, the fields' placeholders), as one text.</summary>
        string Words()
        {
            var words = new List<string>();
            foreach (var e in host.Query<VisualElement>().ToList())
            {
                if (!Shown(e, host)) continue;
                if (e is TextElement t && !string.IsNullOrEmpty(t.text)) words.Add(t.text);
                if (e is TextField f && !string.IsNullOrEmpty(f.textEdition.placeholder)) words.Add(f.textEdition.placeholder);
            }
            return string.Join("\n", words).Replace(((char)0x200B).ToString(), "");
        }

        static readonly string[] NeverShown =
        {
            "Ramen VR", "train", "Turn based", "Turn-based", "Real time", "Timing", "Delete save",
            "Jev", "brain", "instructions", "you@studio.com", "[N]", "DENIED IN THE BROWSER", "VARIANT", "THEN, IN PLACE",
            "Use your own API keys", "Your own API keys", "your own API keys", "Own keys", "USE YOUR OWN API KEYS", "choose your own keys", "· KEYS",
            "Keys are read where the agent service runs", "a copy is kept",
            // (one Rerun setup in place of the account chip, Setup... and Change sign-in)
            "Setup…", "SETUP…", "CHANGE SIGN-IN", "Change sign-in", "RUN SETUP AGAIN", "Run setup again",
        };

        /// <summary>Words the next checks must not show (besides NeverShown).</summary>
        readonly List<string> notSaid = new List<string>();

        /// <summary>Lay a page out at every size: it fits, and says what the design says.</summary>
        void Check(string what, Action<AutopilotView> before, Action<AutopilotView> after = null, params string[] says)
        {
            var problems = new List<string>();
            var measuredAll = 0;
            foreach (var size in Sizes)
            {
                Show(size, before, after);
                problems.AddRange(Problems(what, size, out var measured));
                measuredAll += measured;
                var words = Words();
                foreach (var w in says)
                    if (words.IndexOf(w, StringComparison.OrdinalIgnoreCase) < 0)
                        problems.Add($"{what} at {size.x}x{size.y}: doesn't say \"{w}\"");
                foreach (var w in NeverShown.Concat(notSaid))
                    if (words.IndexOf(w, StringComparison.Ordinal) >= 0)
                        problems.Add($"{what} at {size.x}x{size.y}: says \"{w}\"");
                // (BYOK is the mode's label everywhere; "own keys" only in running text that explains it, and in the BYOK
                // account card's title, "Your own keys", as the design has it)
                if (System.Text.RegularExpressions.Regex.IsMatch(words, @"(?i)(?<!your )own keys(?! \(BYOK\))|(?<!^your )own keys(?=\s*$)", System.Text.RegularExpressions.RegexOptions.Multiline))
                    problems.Add($"{what} at {size.x}x{size.y}: names the BYOK mode \"own keys\"");
            }
            if (measuredAll == 0) Assert.Inconclusive("No label was given a size: UI Toolkit's layout didn't run here");
            Assert.IsEmpty(problems, string.Join("\n", problems.Distinct().Take(40)));
        }

        // keys: step 1's BYOK card opened (Show), so its fields are there to measure; it opens folded
        static readonly FieldInfo KeysShown = typeof(AutopilotView).GetField("keysShown", BindingFlags.Instance | BindingFlags.NonPublic);

        // -- the first-run setup ------------------------------------------------------------------------------------

        static readonly FieldInfo CreatingAccount = typeof(AutopilotView).GetField("creatingAccount", BindingFlags.Instance | BindingFlags.NonPublic);

        static readonly MethodInfo UseMyKeys = typeof(AutopilotView).GetMethod("UseMyKeys", BindingFlags.Instance | BindingFlags.NonPublic);

        static void Settings(AutopilotView v) => v.Page = "settings";

        [Test]
        public void TheBugDetectorsSwitchFollowsTheAgentService()
        {
            Toggle Switch()
            {
                Show(new Vector2Int(560, 900), Settings);
                return host.Q(className: "detectors").Q<Toggle>(className: "detectors-toggle");
            }

            // Connected, no memory_state yet: on, and it can be flipped
            var c = Client();
            var toggle = Switch();
            Assert.IsTrue(toggle.value, "on until the agent service says otherwise");
            Assert.IsTrue(toggle.enabledSelf, "connected: it can be flipped");

            // What each memory_state says: off, then on again with no "detectors" (an older agent service)
            c.TestReceive("{\"type\": \"memory_state\", \"runs\": 3, \"notes\": true, \"lib\": false, \"detectors\": false}");
            toggle = Switch();
            Assert.IsFalse(toggle.value);
            Assert.AreEqual("Bug detectors off", toggle.text);
            c.TestReceive("{\"type\": \"memory_state\", \"runs\": 3, \"notes\": true, \"lib\": false}");
            toggle = Switch();
            Assert.IsTrue(toggle.value, "no \"detectors\": on");
            Assert.AreEqual("Bug detectors on", toggle.text);

            // Flipped off: sent, shown at once (built again too); the agent service's answer confirms it
            sent.Clear();
            toggle.value = false;
            Assert.AreEqual(1, sent.Count);
            var frame = Json.ParseObject(sent[0]);
            Assert.AreEqual("detectors", Json.Str(frame, "type"));
            Assert.IsTrue(frame.ContainsKey("enabled"));
            Assert.IsFalse(Json.Bool(frame, "enabled", true));
            Assert.AreEqual("Bug detectors off", toggle.text);
            Assert.IsFalse(c.BugDetectors, "shown at once, before the answer");
            Assert.IsFalse(Switch().value, "and when the page is built again");
            c.TestReceive("{\"type\": \"memory_state\", \"runs\": 3, \"notes\": true, \"lib\": false, \"detectors\": false}");
            Assert.IsFalse(Switch().value, "confirmed");

            // Flipped on, but the agent service couldn't save it: its memory_state puts the switch back
            sent.Clear();
            Switch().value = true;
            Assert.IsTrue(Json.Bool(Json.ParseObject(sent.Last()), "enabled", false));
            Assert.IsTrue(Switch().value, "on at once");
            c.TestReceive("{\"type\": \"memory_state\", \"runs\": 3, \"notes\": true, \"lib\": false, \"detectors\": false}");
            toggle = Switch();
            Assert.IsFalse(toggle.value, "corrected");
            Assert.AreEqual("Bug detectors off", toggle.text);

            // Not connected: greyed, still the last value said; flipped anyway, nothing is sent
            c.TestConnected(false);
            toggle = Switch();
            Assert.IsFalse(toggle.enabledSelf, "not connected: greyed");
            Assert.IsFalse(toggle.value, "the last value said");
            sent.Clear();
            toggle.value = true;
            Assert.IsEmpty(sent, "nothing to send it to");
            Assert.IsFalse(c.BugDetectors);
            Assert.IsFalse(toggle.value, "and it goes back");
            Assert.AreEqual("Bug detectors off", toggle.text);
            Assert.IsNull(host.Q(className: "detectors-why"), "no line saying why: it isn't the agent service's");
            c.TestConnected(true);
            Assert.IsTrue(Switch().enabledSelf, "connected again");
            Assert.IsNull(host.Q(className: "detectors-why"), "connected: no line saying why");
        }

        /// <summary>Connected to an agent service older than this plugin (its welcome's features without "detectors"),
        /// which would ignore the switch and go on running the game's detectors: the switch is greyed and shows them on,
        /// a line under it says why in the card's small words, and flipping it anyway sends nothing and goes back. The
        /// agent service of this plugin again: as before.</summary>
        [Test]
        public void AnOlderAgentServiceGreysTheBugDetectorsSwitchOn()
        {
            Toggle Switch()
            {
                Show(new Vector2Int(560, 900), Settings);
                return host.Q(className: "detectors").Q<Toggle>(className: "detectors-toggle");
            }

            var c = Client();
            c.TestReceive("{\"type\": \"memory_state\", \"runs\": 3, \"notes\": true, \"lib\": false, \"detectors\": false}");
            Assert.IsFalse(Switch().value, "this plugin's agent service: off, as it says");
            c.TestReceive("{\"type\": \"welcome\", \"role\": \"editor\", \"session\": \"older\", \"features\": [\"account\", \"steer\"]}");
            var toggle = Switch();
            Assert.IsTrue(toggle.value, "an older one: on (it runs them)");
            Assert.AreEqual("Bug detectors on", toggle.text);
            Assert.IsFalse(toggle.enabledSelf, "greyed");
            var why = host.Q(className: "detectors").Q<Label>(className: "detectors-why");
            Assert.IsNotNull(why, "a line saying why");
            Assert.AreEqual("The agent service in use is older than this plugin and can't turn them off.", why.text);
            Assert.AreEqual(PlaytestClient.BugDetectorsFixedOnWhy, why.text);
            Assert.IsTrue(why.ClassListContains("small") && why.ClassListContains("t-sec2"), "in the card's small words");
            Assert.Greater(why.worldBound.yMin, toggle.worldBound.yMax, "under the switch");
            Assert.LessOrEqual(why.worldBound.xMax, host.Q(className: "detectors").worldBound.xMax + 0.5f, "inside its card");
            sent.Clear();
            toggle.value = false;
            Assert.IsEmpty(sent, "flipped anyway: nothing sent");
            Assert.IsTrue(toggle.value, "and it goes back");
            Assert.AreEqual("Bug detectors on", toggle.text);
            Assert.IsTrue(c.BugDetectors);
            Assert.AreEqual(PlaytestClient.BugDetectorsFixedOnWhy, c.LastStatus, "the status line says why");

            // This plugin's agent service again
            c.TestReceive("{\"type\": \"welcome\", \"role\": \"editor\", \"session\": \"layout\", \"features\": [\"account\", \"steer\", \"detectors\"]}");
            toggle = Switch();
            Assert.IsTrue(toggle.enabledSelf, "this plugin's agent service: it can be flipped");
            Assert.IsFalse(toggle.value, "what it said");
            Assert.IsNull(host.Q(className: "detectors-why"));
        }

        // -- Autopilot in Claude Code & Codex: a run started there, and how to set them up ---------------------------

        static UsageEntry Entry(string id, double started, string kind, string prompt, Dictionary<string, object> bill)
        {
            return new UsageEntry
            {
                Id = id, Started = started, Kind = kind, Prompt = prompt, Bill = bill,
                Usage = Json.ParseObject("{\"final\": true, \"models\": [{\"kind\": \"llm\", \"model\": \"claude-opus-5-5\", \"calls\": 1234, \"input\": 123456789, \"output\": 9876543, " +
                                         "\"cache_read\": 987654321, \"cache_write\": 12345678}, {\"kind\": \"decision\", \"model\": \"a-decision-model-with-a-long-name-v12\", \"calls\": 456789, \"input\": 98765432, \"output\": 456789}]}"),
            };
        }

        [Test]
        public void TheEditorConnectsByItself()
        {
            // Once the first-run setup is done it connects by itself, unless the user disconnected (this editor session),
            // Autopilot is removed from this computer, or it is a batch-mode or command-line run
            Assert.IsTrue(EditorHost.ConnectsByItself(true, false, false, false, null), "set up, no client yet");
            Assert.IsFalse(EditorHost.ConnectsByItself(false, false, false, false, null), "not set up: the setup connects");
            Assert.IsFalse(EditorHost.ConnectsByItself(true, true, false, false, null), "disconnected by hand");
            Assert.IsFalse(EditorHost.ConnectsByItself(true, false, true, false, null), "removed from this computer");
            Assert.IsFalse(EditorHost.ConnectsByItself(true, false, false, true, null), "batch mode");
            var c = Client();
            Assert.IsFalse(EditorHost.ConnectsByItself(true, false, false, false, c), "connected already");
            c.Disconnect();
            Assert.IsTrue(EditorHost.ConnectsByItself(true, false, false, false, c), "a client that isn't trying");
            // (a refused connection waits for Try again)
            c.TestReceive("{\"type\": \"error\", \"code\": 401, \"message\": \"The access token is wrong.\"}");
            if (!string.IsNullOrEmpty(c.Problem)) Assert.IsFalse(EditorHost.ConnectsByItself(true, false, false, false, c), "refused");
            client = null;
        }

        [Test]
        public void TheRunHistoryCountsAttempts()
        {
            var now = AutopilotText.UnixNow;
            var two = new AutopilotRun { Id = "layout-att2", Kind = "goal", Prompt = "Reach the gate", Started = now - 206, Ended = now, Result = Json.ParseObject("{\"reached\": true, \"attempts\": 2}") };
            var one = new AutopilotRun { Id = "layout-att1", Kind = "goal", Prompt = "Sell three crops", Started = now - 400, Ended = now - 300, Result = Json.ParseObject("{\"reached\": false, \"attempts\": 1}") };
            AutopilotSession.Runs.Add(one);
            AutopilotSession.Runs.Add(two);
            Assert.AreEqual("2 attempts", AutopilotView.Attempts(2));
            Assert.AreEqual("1 attempt", AutopilotView.Attempts(1));
            notSaid.AddRange(new[] { " pol", "HARNESSES", "harnesses" });
            Check("history, attempts", v => v.SelectedId = two.Id, v =>
            {
                var pop = (VisualElement)typeof(AutopilotView).GetField("pop", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(v);
                if (!v.Wide) pop.style.display = DisplayStyle.Flex;  // (narrow: the run history's dropdown, opened)
            }, "03:26 · 2 attempts", "01:40 · 1 attempt");
            notSaid.Clear();
            Show(new Vector2Int(1400, 900), v => v.SelectedId = two.Id);
            StringAssert.Contains("DURATION 03:26 // 2 ATTEMPTS", Words());
        }

        // -- the account asked for again ---------------------------------------------------------------------------

        [Test]
        public void RunsAreAlwaysRealTime()
        {
            var path = Path.Combine(folder, "AutopilotPlaytest.json");
            File.WriteAllText(path, "{\"url\": \"ws://127.0.0.1:8765/v1/bridge\", \"turn_based\": true, \"mode\": \"goal\", \"prompt\": \"Reach the gate\", \"explore_minutes\": 7}");
            var s = PlaytestSettings.Load(path);
            Assert.AreEqual("Reach the gate", s.Prompt);
            Assert.AreEqual(7, s.ExploreMinutes);
            // (Explore's minutes when none were saved: 10)
            File.WriteAllText(path, "{\"url\": \"ws://127.0.0.1:8765/v1/bridge\", \"prompt\": \"Explore\"}");
            Assert.AreEqual(10, PlaytestSettings.Load(path).ExploreMinutes);
            // (an older version's saved tab, "mode", is read past: the agent service reads the kind from the words)
            Assert.AreEqual("auto", Json.Str(AutopilotView.ComposerFrame(s, out _), "kind"));
            foreach (var prompt in new[] { "Verify that the gate opens", "Reach the gate", "Explore the gate" })
            {
                s.Prompt = prompt;
                var frame = AutopilotView.ComposerFrame(s, out _);
                Assert.IsFalse(frame.ContainsKey("turn_based"), prompt);
                Assert.AreEqual("auto", Json.Str(frame, "kind"), prompt);
            }
        }

        [Test]
        public void TheTimeLimitIsKeptPerProject()
        {
            var path = Path.Combine(folder, "AutopilotPlaytest.json");
            Directory.CreateDirectory(folder);
            // (none saved: 30 minutes; kept to 1-600)
            File.WriteAllText(path, "{\"url\": \"ws://127.0.0.1:8765/v1/bridge\"}");
            Assert.AreEqual(30, PlaytestSettings.Load(path).TimeLimitMinutes);
            File.WriteAllText(path, "{\"time_limit_minutes\": 45}");
            Assert.AreEqual(45, PlaytestSettings.Load(path).TimeLimitMinutes);
            File.WriteAllText(path, "{\"time_limit_minutes\": 0}");
            Assert.AreEqual(1, PlaytestSettings.Load(path).TimeLimitMinutes);
            File.WriteAllText(path, "{\"time_limit_minutes\": 9999}");
            Assert.AreEqual(600, PlaytestSettings.Load(path).TimeLimitMinutes);
            File.WriteAllText(path, "{\"time_limit_minutes\": 1e12}");
            Assert.AreEqual(600, PlaytestSettings.Load(path).TimeLimitMinutes);

            // Saved with the project's other settings (UserSettings/AutopilotPlaytest.json), and sent with its runs
            var s = PlaytestSettings.Get();
            var was = s.TimeLimitMinutes;
            var promptBefore = s.Prompt;
            try
            {
                s.TimeLimitMinutes = 75;
                s.Save();
                var saved = Path.Combine(Directory.GetParent(Application.dataPath).FullName, "UserSettings", "AutopilotPlaytest.json");
                Assert.AreEqual(75, PlaytestSettings.Load(saved).TimeLimitMinutes);
                // (every run: an exploration plays for it)
                foreach (var prompt in new[] { "Verify that the gate opens", "Explore the gate" })
                {
                    s.Prompt = prompt;
                    Assert.AreEqual(75, AutopilotView.ComposerFrame(s, out _)["time_limit_minutes"], prompt);
                }
            }
            finally
            {
                s.TimeLimitMinutes = was;
                s.Prompt = promptBefore;
                s.Save();
            }
        }

        [Test]
        public void ResetMemory()
        {
            var c = Client();
            sent.Clear();
            c.ClearMemory();
            Assert.AreEqual("clear_memory", Json.Str(Json.ParseObject(sent.Last()), "type"));
            c.TestReceive("{\"type\": \"memory_cleared\", \"ok\": true, \"files\": 4}");
            Assert.AreEqual("Memory reset successful", c.LastStatus);
            c.TestReceive("{\"type\": \"memory_cleared\", \"ok\": false, \"message\": \"the folder is in use\"}");
            Assert.AreEqual("Memory not reset: the folder is in use", c.LastStatus);
        }

        [Test]
        public void TheMemoryLineNeverRunsUnderResetMemory()
        {
            // (a long memory line: it shortens with an ellipsis, on one line, beside the button in the rail or the history dropdown)
            Client().TestReceive("{\"type\": \"memory_state\", \"runs\": 123456789, \"notes\": true, \"lib\": true}");
            var sizes = new[] { 300, 320, 340, 360, 420 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes).ToArray();
            foreach (var size in sizes)
            {
                Show(size, null, v =>
                {
                    var pop = (VisualElement)typeof(AutopilotView).GetField("pop", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(v);
                    if (!v.Wide) pop.style.display = DisplayStyle.Flex;  // (narrow: the run history's dropdown, opened)
                });
                var rows = host.Query(className: "savedata").ToList().Where(e => Shown(e, host)).ToList();
                Assert.AreEqual(1, rows.Count, $"one memory line shown at {size}");
                var row = rows[0].worldBound;
                var line = rows[0].Q<Label>(className: "nowrap");
                var reset = rows[0].Q(className: "savedata-reset");
                Assert.IsNotNull(line, $"what it remembers at {size}");
                StringAssert.Contains("123456789 runs", line.text);
                StringAssert.DoesNotContain("past", line.text);
                StringAssert.DoesNotContain("notes", line.text);
                Assert.AreEqual(TextOverflow.Ellipsis, line.resolvedStyle.textOverflow, "it shortens");
                Assert.AreEqual(WhiteSpace.NoWrap, line.resolvedStyle.whiteSpace, "on one line");
                Assert.LessOrEqual(line.worldBound.xMax, reset.worldBound.xMin - 7.5f, $"a gap before Reset memory at {size}");
                Assert.LessOrEqual(reset.worldBound.xMax, row.xMax + 0.5f, $"Reset memory inside its line at {size}");
                Assert.AreEqual(line.worldBound.center.y, reset.worldBound.center.y, 2f, $"on the button's line at {size}");
                var name = rows[0].Q<Label>(className: "savedata-name");
                Assert.LessOrEqual(name.MeasureTextSize(name.text, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x,
                    name.contentRect.width + 1f, $"MEMORY in full at {size}");
                var label = reset.Q<Label>();
                Assert.LessOrEqual(label.MeasureTextSize(label.text, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x,
                    label.contentRect.width + 1f, $"RESET MEMORY… on one line at {size}");
            }
        }

        // -- the dogfooding round -----------------------------------------------------------------------------

        static List<VisualElement> RerunButtons(VisualElement top) =>
            top.Query(className: "rerun-setup").ToList().Where(e => Shown(e, top)).ToList();

        static int CountNamed(VisualElement top, string upper) =>
            top.Query(className: "btn").ToList().Count(b => Shown(b, top) && b.Q<Label>()?.text == upper);

        static void Press(VisualElement button)
        {
            using (var e = KeyDownEvent.GetPooled('\n', KeyCode.Return, EventModifiers.None))
            {
                e.target = button;
                button.SendEvent(e);
            }
        }

        static List<VisualElement> Gears(VisualElement top) =>
            top.Query(className: "settings-button").ToList().Where(e => Shown(e, top)).ToList();

        [Test]
        public void TheSelectedRunReadsWell()
        {
            var now = AutopilotText.UnixNow;
            var run = new AutopilotRun { Id = "layout-pick", Kind = "goal", Prompt = "Reach the gate", Started = now - 60, Ended = now, Result = Json.ParseObject("{\"reached\": true}") };
            var other = new AutopilotRun { Id = "layout-other", Kind = "goal", Prompt = "Sell three crops", Started = now - 300, Ended = now - 200, Result = Json.ParseObject("{\"reached\": false}") };
            AutopilotSession.Runs.Add(other);
            AutopilotSession.Runs.Add(run);
            foreach (var size in new[] { new Vector2Int(1400, 900), new Vector2Int(360, 640) })
            {
                Show(size, v => v.SelectedId = run.Id);
                if (size.x <= AutopilotView.WideFrom)
                {
                    // (narrow: the run history's dropdown, opened)
                    host.Q(className: "history-pop").style.display = DisplayStyle.Flex;
                    Layout();
                }
                var rows = host.Query(className: "hist").ToList().Where(r => Shown(r, host)).ToList();
                var on = rows.Single(r => r.ClassListContains("on"));
                var off = rows.First(r => !r.ClassListContains("on"));
                var bg = on.resolvedStyle.backgroundColor;
                // (the Flatness's selected row: #2a1b10 and a 2 px accent rule on its left, never an accent fill under the words)
                Assert.AreEqual(AutopilotUI.Hex("#2a1b10"), bg, $"the selected row's ground at {size}");
                Assert.AreEqual(2f, on.resolvedStyle.borderLeftWidth, 0.01f, "a rule on its left");
                Assert.AreEqual(AutopilotUI.Accent, on.resolvedStyle.borderLeftColor);
                Assert.AreEqual(AutopilotUI.Text, on.Q<Label>(className: "hist-title").resolvedStyle.color, "its words high-contrast");
                // (its verdict tag as in any other row: tinted, Goal hit's surface)
                Assert.AreEqual(AutopilotUI.Hex("#16281a"), on.Q(className: "tag").resolvedStyle.backgroundColor, "the tag tinted");
                Assert.AreEqual(AutopilotUI.Hex("#2c1715"), off.Q(className: "tag").resolvedStyle.backgroundColor, "Goal missed's tag tinted");
            }
        }

        [Test]
        public void TheComposerHasNoKindAndAlwaysATimeLimit()
        {
            PlaytestSettings.Get().Prompt = "";
            PlaytestSettings.Get().TimeLimitMinutes = 45;
            Show(new Vector2Int(360, 640), null, v => v.TestShowComposer(ServiceUrl));
            var box = host.Q<TextField>(className: "prompt-input");
            Assert.IsNotNull(box);
            Assert.AreEqual(AutopilotView.PromptPlaceholder, box.textEdition.placeholder);
            VisualElement RunRow() => host.Q(className: "run-row");
            VisualElement Minutes() => host.Q(className: "minutes-row");
            // (Run sits in the box's last row, the Time limit before it, whatever is typed)
            Assert.AreEqual(DisplayStyle.Flex, RunRow().resolvedStyle.display, "the box's last row");
            var run = RunRow().Query(className: "btn").ToList().Single(b => b.Q<Label>()?.text == "Run");
            Assert.IsTrue(run.ClassListContains("primary"), "Run filled with the accent");
            Assert.IsTrue(box.parent.ClassListContains("composer") && RunRow().parent == box.parent, "Run inside the composer's box");
            // Its default: the one last set (PlaytestSettings.TimeLimitMinutes, per project); each change kept
            var field = Minutes().Q<IntegerField>();
            Assert.AreEqual(45, field.value);
            Assert.AreEqual(AutopilotView.TimeLimitTip, Minutes().tooltip);
            field.value = 9999;
            Assert.AreEqual(600, field.value, "kept to 1-600");
            Assert.AreEqual(600, PlaytestSettings.Get().TimeLimitMinutes);
            field.value = 20;
            Assert.AreEqual(20, PlaytestSettings.Get().TimeLimitMinutes);
            // (saved: in UserSettings/AutopilotPlaytest.json, and the next composer starts with it)
            var saved = Path.Combine(Directory.GetParent(Application.dataPath).FullName, "UserSettings", "AutopilotPlaytest.json");
            Assert.AreEqual(20, PlaytestSettings.Load(saved).TimeLimitMinutes, "saved");
            Show(new Vector2Int(360, 640), null, v => v.TestShowComposer(ServiceUrl));
            Assert.AreEqual(20, Minutes().Q<IntegerField>().value, "the next composer starts with it");
            box = host.Q<TextField>(className: "prompt-input");
            run = RunRow().Query(className: "btn").ToList().Single(b => b.Q<Label>()?.text == "Run");

            foreach (var text in new[] { "", "Verify that doors open", "Explore the game for bugs: farm area", "Reach the castle gate", "Can the player swim?" })
            {
                box.value = text;
                Layout();
                // No kind guessed as you type: no tag; TIME LIMIT and its field at the row's right, before Run
                Assert.IsNull(RunRow().Q(className: "tag"), text);
                Assert.AreEqual(DisplayStyle.Flex, Minutes().resolvedStyle.display, text);
                StringAssert.Contains("TIME LIMIT", Words());
                Assert.LessOrEqual(Minutes().worldBound.xMax, run.worldBound.xMin + 0.5f, "before Run");
                Assert.AreEqual(RunRow().worldBound.xMax, run.worldBound.xMax, 0.5f, "Run at the row's right");
                Assert.AreEqual(text, PlaytestSettings.Get().Prompt, "kept as typed");
                Assert.IsEmpty(Problems(text, new Vector2Int(360, 640), out _));
            }
            // At every size: no kind, the Time limit
            notSaid.AddRange(new[] { "VERIFY", "EXPLORE", "GOAL", "DURATION" });
            PlaytestSettings.Get().Prompt = "Explore the game for bugs: farm area";
            Check("composer, explore", null, v => v.TestShowComposer(ServiceUrl), "TIME LIMIT");
            notSaid.Clear();
        }

        [Test]
        public void TheHarnessAttemptsStayOnOneRow()
        {
            var now = AutopilotText.UnixNow;
            foreach (var n in new[] { 3, 24, 30 })
            {
                var live = new AutopilotRun { Id = "layout-attempts-" + n, Kind = "goal", Started = now - 300, Prompt = "Reach the gate", Stage = AutopilotText.StageRollout, Attempt = n, AttemptLines = n };
                AutopilotSession.Runs.Add(live);
                var sizes = new[] { 300, 320, 360, 400, 560, 700 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes);
                foreach (var size in sizes)
                {
                    Show(size, v => v.SelectedId = live.Id);
                    Layout();
                    var at = $"{n} attempts at {size.x}x{size.y}";
                    var row = host.Q(className: "attempts");
                    Assert.AreEqual(Wrap.NoWrap, row.resolvedStyle.flexWrap, $"one row, never wrapping: {at}");
                    var squares = row.Query(className: "attempt-box").ToList();
                    Assert.AreEqual(Math.Min(n, AutopilotView.MaxAttemptBoxes), squares.Count, $"at most 24 squares: {at}");
                    var shown = squares.Where(q => Shown(q, host)).ToList();
                    Assert.Greater(shown.Count, 0, at);
                    Assert.IsTrue(shown.Last().ClassListContains("current"), $"the one going shown: {at}");
                    var y = shown[0].worldBound.center.y;
                    foreach (var q in shown) Assert.AreEqual(y, q.worldBound.center.y, 0.5f, $"side by side: {at}");
                    for (var i = 1; i < shown.Count; ++i) Assert.Greater(shown[i].worldBound.xMin, shown[i - 1].worldBound.xMax, $"left to right: {at}");
                    var label = row.Q<Label>(className: "lbl");
                    var count = row.Q<Label>(className: "attempt-count");
                    Assert.AreEqual(y, count.worldBound.center.y, 2f, $"the count on the row: {at}");
                    Assert.AreEqual(n.ToString(), count.text);
                    Assert.Less(row.worldBound.height, 24f, $"one line tall: {at}");
                    Assert.LessOrEqual(label.worldBound.xMax, shown[0].worldBound.xMin + 0.5f, at);
                    if (n <= 24 && size.x >= 900) Assert.AreEqual(squares.Count, shown.Count, $"all shown when they fit: {at}");
                    Assert.IsEmpty(Problems("live, attempts", size, out _));
                }
                live.Ended = now;
            }
        }

        /// <summary>Unreal needed SSettle (Slate showed new content a frame before its layout); UI Toolkit lays a panel
        /// out, and dispatches the geometry changes its pages fit themselves on (the stage names, the attempt squares),
        /// again until it is settled, in the same update, before that update repaints. So a content swap (Live to Result
        /// and back, a new run's Live page) is drawn first as it settles: one layout pass after the swap leaves nothing
        /// for a second one to move.</summary>
        [Test]
        public void ASwappedPageIsSettledInItsFirstLayout()
        {
            var now = AutopilotText.UnixNow;
            var run = new AutopilotRun { Id = "layout-swap", Kind = "goal", Started = now - 200, Prompt = "Reach the gate", Stage = AutopilotText.StageRollout, Attempt = 3, AttemptLines = 3 };
            AutopilotSession.Runs.Add(run);
            foreach (var size in new[] { new Vector2Int(320, 700), new Vector2Int(900, 400) })
            {
                var view = Show(size, v => v.SelectedId = run.Id);
                foreach (var swap in new[] { "result", "live" })
                {
                    run.Ended = swap == "result" ? now : 0;
                    if (swap == "result") run.Result = new Dictionary<string, object> { ["achieved"] = true, ["reason"] = "Reached the gate at 1:12." };
                    view.Refresh(true);
                    validate.Invoke(panel, null);  // (one update's layout, as the frame that first draws it has)
                    var first = host.Query<VisualElement>().ToList().Select(e => e.worldBound).ToList();
                    validate.Invoke(panel, null);
                    var settled = host.Query<VisualElement>().ToList().Select(e => e.worldBound).ToList();
                    Assert.AreEqual(first.Count, settled.Count, $"{swap} at {size}");
                    for (var i = 0; i < first.Count; ++i)
                        Assert.IsTrue(first[i] == settled[i] || float.IsNaN(first[i].x) && float.IsNaN(settled[i].x),
                            $"{swap} at {size.x}x{size.y}: an element moved after the first layout ({first[i]} -> {settled[i]})");
                }
            }
            run.Ended = now;
        }

        [Test]
        public void StageNamesAreNeverCut()
        {
            var now = AutopilotText.UnixNow;
            foreach (var stage in new[] { 4, 6 })
            {
                var live = new AutopilotRun { Id = "layout-stages-" + stage, Kind = "explore", Started = now - 300, Prompt = "Explore for 20 minutes", Stage = stage, Attempt = 12, AttemptLines = 12 };
                AutopilotSession.Runs.Add(live);
                var sizes = new[] { 300, 320, 340, 360, 400, 450, 500, 560, 640, 700 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes);
                foreach (var size in sizes)
                {
                    Show(size, v => v.SelectedId = live.Id);
                    var names = host.Query<Label>(className: "stage-name").ToList();
                    Assert.AreEqual(AutopilotText.Stages.Length, names.Count);
                    foreach (var name in names)
                    {
                        // Each word of a name fits the room its label has (a name wraps between its words, never in one)
                        foreach (var word in name.text.Split(' '))
                        {
                            var need = name.MeasureTextSize(word, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x;
                            Assert.LessOrEqual(need, name.contentRect.width + 0.5f, $"\"{word}\" of {name.text} needs {need:0.#} px, it has {name.contentRect.width:0.#} at {size.x}x{size.y}");
                        }
                        var all = name.MeasureTextSize(name.text, name.contentRect.width, VisualElement.MeasureMode.AtMost, 0, VisualElement.MeasureMode.Undefined);
                        Assert.LessOrEqual(all.y, name.contentRect.height + 0.5f, $"{name.text}'s lines fit its height at {size.x}x{size.y}");
                        var cell = name.parent.worldBound;
                        var row = name.parent.parent.worldBound;
                        Assert.IsTrue(cell.xMin >= row.xMin - 0.5f && cell.xMax <= row.xMax + 0.5f, $"{name.text}'s cell in its row at {size.x}x{size.y}");
                    }
                    StringAssert.Contains("ROLLOUT · H12", string.Join("|", names.Select(n => n.text)));
                    Assert.IsEmpty(Problems("live, stage " + stage, size, out _));
                }
                if (stage == 6) StringAssert.Contains(AutopilotText.SavingMemory, Words(), "the report stage's words while it saves to memory");
                live.Ended = now;
            }
        }

        [Test]
        public void TheFeedEndsWithTheMemoryLine()
        {
            var now = AutopilotText.UnixNow;
            var run = new AutopilotRun { Id = "layout-feed", Kind = "goal", Prompt = "Reach the gate", Started = now - 60, Ended = now, Result = Json.ParseObject("{\"reached\": true}") };
            run.Feed.Add(new AutopilotFeedLine { At = 50, Kind = "stage", Text = "Result: Goal hit" });
            run.Feed.Add(new AutopilotFeedLine { At = 50, Kind = "memory", Text = AutopilotText.MemoryUpdated });
            AutopilotSession.Runs.Add(run);
            Check("feed, memory", v =>
            {
                v.SelectedId = run.Id;
                v.Tab = "feed";
            }, null, "MEMORY", AutopilotText.MemoryUpdated);
        }

        [Test]
        public void TheRecordingShowsOnTheResult()
        {
            var now = AutopilotText.UnixNow;
            var video = Path.Combine(folder, "recording.mp4");
            File.WriteAllBytes(video, new byte[] { 0, 0, 0, 24 });
            var run = new AutopilotRun
            {
                Id = "layout-rec", Kind = "verify", Prompt = "Verify that the gate opens", Started = now - 130, Ended = now,
                Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It opened.\"}"), Recording = video, RecordingSeconds = 123.4,
            };
            AutopilotSession.Runs.Add(run);
            notSaid.AddRange(new[] { "OPEN VIDEO", "PLAY" });
            Check("result, recording", v => v.SelectedId = run.Id, null, "CONFIRMED", "0:00 / 02:03");
            notSaid.Clear();
            // Play / Pause and show in folder: icon buttons, their names in their tooltips
            Show(new Vector2Int(560, 900), v => v.SelectedId = run.Id);
            var icons = host.Query(className: "rec-controls").First().Query(className: "icon").ToList();
            Assert.AreEqual(2, icons.Count);
            Assert.AreEqual(RecordingPlayer.PlayName, icons[0].tooltip);
            Assert.AreEqual(AutopilotUI.Glyph.Shape.Play, icons[0].Q<AutopilotUI.Glyph>().Is);
            Assert.AreEqual(RecordingPlayer.ShowName, icons[1].tooltip);
            Assert.AreEqual(Application.platform == RuntimePlatform.WindowsEditor ? "Show in File Explorer"
                : Application.platform == RuntimePlatform.OSXEditor ? "Show in Finder" : "Show in folder", icons[1].tooltip);
            Assert.AreEqual(AutopilotUI.Glyph.Shape.Folder, icons[1].Q<AutopilotUI.Glyph>().Is, "the folder, as Run folder");
            Assert.IsNull(icons[0].Q<Label>(), "no words on the play button");
            foreach (var size in Sizes)
            {
                Show(size, v => v.SelectedId = run.Id);
                var frame = host.Q(className: "rec-frame");
                Assert.IsNotNull(frame, $"the player at {size}");
                var r = frame.worldBound;
                var page = host.Q(className: "page").worldBound;
                Assert.Greater(r.width, 100, $"the box has a width at {size}");
                Assert.AreEqual(size.x > AutopilotView.WideFrom ? 230f : 200f, r.height, 1.5f, $"230 px tall (200 narrow) at {size} ({r.width:0.#}x{r.height:0.#})");
                Assert.LessOrEqual(r.xMax, page.xMax + 0.5f);
                // (under the verdict; no readouts under it)
                Assert.Greater(r.yMin, host.Q(className: "verdict").worldBound.yMax - 0.5f, $"under the verdict at {size}");
                Assert.IsNull(host.Q(className: "readouts"), $"no readouts at {size}");
            }

            // No recording (an older run, a headless game), or one gone: nothing
            notSaid.AddRange(new[] { "OPEN VIDEO", "0:00 /" });
            run.Recording = "";
            Check("result, no recording", v => v.SelectedId = run.Id, null, "CONFIRMED");
            notSaid.Clear();
            // Gone from its place: the player kept, Play and Show in File Explorer disabled, saying so
            run.Recording = Path.Combine(folder, "gone.mp4");
            Check("result, the recording gone", v => v.SelectedId = run.Id, null, "CONFIRMED", RecordingPlayer.GoneLine);
            Assert.IsNotNull(host.Q(className: "rec-frame"));
            foreach (var icon in host.Q(className: "rec-controls").Query(className: "icon").ToList())
                Assert.IsFalse(icon.enabledSelf, icon.tooltip);
        }

        [Test]
        public void ARunWithNoRecordingSaysWhyInItsPlace()
        {
            var now = AutopilotText.UnixNow;
            const string why = "the video couldn't be made (ffmpeg exited with code 1): its frames are in C:\\Users\\someone\\AppData\\Local\\Autopilot\\projects\\orbcourse-3f2a9c\\runs\\20261015-101500\\frames";
            var run = new AutopilotRun
            {
                Id = "layout-norec", Kind = "verify", Prompt = "Verify that the gate opens", Started = now - 130, Ended = now,
                Result = Json.ParseObject($"{{\"verdict\": \"confirmed\", \"reason\": \"It opened.\", \"memory\": {{\"updated\": false}}, \"no_recording\": {Json.Write(why)}}}"),
            };
            run.NoRecording = AutopilotRun.NoRecordingLine(run.Result);
            AutopilotSession.Runs.Add(run);
            notSaid.AddRange(new[] { "OPEN VIDEO", "0:00 /" });
            var sizes = new[] { 300, 320, 340 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes).ToArray();
            Check("result, no recording, why", v => v.SelectedId = run.Id, null, "CONFIRMED", "No recording: the video couldn't be made", "frames");
            foreach (var size in sizes)
            {
                Show(size, v => v.SelectedId = run.Id);
                var line = host.Q<Label>(className: "no-recording");
                Assert.IsNotNull(line, $"the line at {size}");
                Assert.IsTrue(line.ClassListContains("t-muted") && line.ClassListContains("small"), "muted, small");
                Assert.AreEqual(WhiteSpace.Normal, line.resolvedStyle.whiteSpace, "it wraps");
                var r = line.worldBound;
                var need = line.MeasureTextSize(line.text, line.contentRect.width, VisualElement.MeasureMode.AtMost, 0, VisualElement.MeasureMode.Undefined);
                Assert.LessOrEqual(need.x, line.contentRect.width + 1f, $"its words fit its width at {size}");
                Assert.LessOrEqual(need.y, line.contentRect.height + 0.5f, $"its lines fit its height at {size}");
                Assert.LessOrEqual(r.xMax, host.Q(className: "page").worldBound.xMax + 0.5f, $"inside the page at {size}");
                // (where the player goes: under the verdict)
                Assert.Greater(r.yMin, host.Q(className: "verdict").worldBound.yMax - 0.5f, $"under the verdict at {size}");
                Assert.IsEmpty(Problems("result, no recording", size, out _));
            }

            // An older agent service: its own line
            run.Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It opened.\"}");
            run.NoRecording = AutopilotRun.NoRecordingLine(run.Result);
            Check("result, older agent service", v => v.SelectedId = run.Id, null, "CONFIRMED", AutopilotText.NoRecordingOlderService);

            // Never beside a player, never while the run goes, and nothing in a run kept before the line
            var video = Path.Combine(folder, "recording.mp4");
            File.WriteAllBytes(video, new byte[] { 0, 0, 0, 24 });
            run.Recording = video;
            Show(new Vector2Int(560, 480), v => v.SelectedId = run.Id);
            Assert.IsNotNull(host.Q(className: "rec-frame"));
            Assert.IsNull(host.Q(className: "no-recording"), "no line beside the player");
            run.Recording = "";
            run.NoRecording = "";
            Show(new Vector2Int(560, 480), v => v.SelectedId = run.Id);
            Assert.IsNull(host.Q(className: "no-recording"), "a run kept before the line: nothing");
            StringAssert.DoesNotContain("No recording", Words());
            run.NoRecording = AutopilotText.NoRecordingOlderService;
            run.Ended = 0;
            Show(new Vector2Int(560, 480), v => v.SelectedId = run.Id);
            Assert.IsNull(host.Q(className: "no-recording"), "never while the run goes");
            run.Ended = now;
            notSaid.Clear();
        }

        [Test]
        public void ARunsAlertsShowBeforeItsReason()
        {
            var now = AutopilotText.UnixNow;
            const string alert = "Autopilot couldn't look at the game's picture: the agent's LLM provider has no model that looks at pictures (DeepSeek's models can't look at pictures). A claim about how something looks (an animation, an effect, the UI) can't be settled without it: choose an LLM provider whose models look at pictures (Anthropic, OpenAI, Google or OpenRouter).";
            var run = new AutopilotRun
            {
                Id = "layout-alert", Kind = "verify", Prompt = "Verify that the guard waves", Started = now - 90, Ended = now,
                Result = Json.ParseObject($"{{\"verdict\": \"INCONCLUSIVE\", \"reason\": \"The wave couldn't be looked at.\", \"memory\": {{\"updated\": false}}, \"alerts\": [{Json.Write(alert)}]}}"),
            };
            AutopilotSession.Runs.Add(run);
            var sizes = new[] { 300, 320, 340 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes).ToArray();
            Check("result, an alert", v => v.SelectedId = run.Id, null, "INCONCLUSIVE", "couldn't look at the game's picture", "choose an LLM provider");
            foreach (var size in sizes)
            {
                Show(size, v => v.SelectedId = run.Id);
                var box = host.Q(className: "result-alert");
                Assert.IsNotNull(box, $"the alert at {size}");
                Assert.IsTrue(box.ClassListContains("problem") && box.ClassListContains("amber"), "an amber problem box");
                var line = box.Q<Label>();
                Assert.AreEqual(WhiteSpace.Normal, line.resolvedStyle.whiteSpace, "it wraps");
                var need = line.MeasureTextSize(line.text, line.contentRect.width, VisualElement.MeasureMode.AtMost, 0, VisualElement.MeasureMode.Undefined);
                Assert.LessOrEqual(need.y, line.contentRect.height + 0.5f, $"its lines fit its height at {size}");
                Assert.LessOrEqual(box.worldBound.xMax, host.Q(className: "page").worldBound.xMax + 0.5f, $"inside the page at {size}");
                // (before the verdict and its reason)
                Assert.LessOrEqual(box.worldBound.yMax, host.Q(className: "verdict").worldBound.yMin + 0.5f, $"above the verdict at {size}");
                Assert.IsEmpty(Problems("result, an alert", size, out _));
            }

            // None in a result without alerts
            run.Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It waved.\", \"memory\": {\"updated\": false}}");
            Show(new Vector2Int(560, 480), v => v.SelectedId = run.Id);
            Assert.IsNull(host.Q(className: "result-alert"));
            StringAssert.DoesNotContain("couldn't look", Words());
        }

        [Test]
        public void ARunWithNoFindingsHasNoFindingsSection()
        {
            var now = AutopilotText.UnixNow;
            var run = new AutopilotRun
            {
                Id = "layout-nofind", Kind = "verify", Prompt = "Verify that the gate opens", Started = now - 60, Ended = now,
                Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It opened.\", \"evidence\": [\"A1 3.2 s the gate opened\"], \"memory\": {\"updated\": false}}"),
            };
            AutopilotSession.Runs.Add(run);
            notSaid.AddRange(new[] { "FINDINGS", "Findings", "· NONE", "· none", "AGENT FINDING" });
            Check("result, no findings", v => v.SelectedId = run.Id, null, "CONFIRMED", "EVIDENCE");
            notSaid.Clear();
            StringAssert.DoesNotContain("Findings", ReportText(run), "nor in the copied report");

            // With findings: their headers as before
            run.Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It opened.\", \"findings\": [\"The gate can be opened twice. Pressing E again opens it a second time.\"]}");
            run.Findings.Add(Json.ParseObject("{\"source\": \"engine\", \"severity\": \"warning\", \"detector\": \"physics.fell_through_floor\", \"summary\": \"The player fell through the floor\", \"signature\": \"s9\", \"count\": 1}"));
            Check("result, findings", v => v.SelectedId = run.Id, null, "CONFIRMED", "AGENT FINDING", "ENGINE FINDINGS · 1");
            StringAssert.Contains("## Findings", ReportText(run));
        }

        [Test]
        public void ManyKindsOfOneDetectorAreOneLineAndOneCard()
        {
            var now = AutopilotText.UnixNow;
            var run = new AutopilotRun
            {
                Id = "layout-kinds", Kind = "explore", Prompt = "Explore the game", Started = now - 60, Ended = now,
                Result = Json.ParseObject("{\"bugs\": [], \"memory\": {\"updated\": false}}"),
            };
            Dictionary<string, object> Oow(string kind, int count, string severity = "warning") => Json.ParseObject(
                $"{{\"source\": \"engine\", \"severity\": \"{severity}\", \"detector\": \"out_of_world\", \"summary\": \"{kind} is below the world's KillZ (-1000)\", \"signature\": \"out_of_world:{kind}\", \"count\": {count}}}");
            run.Findings.Add(Json.ParseObject("{\"source\": \"engine\", \"severity\": \"suspicion\", \"detector\": \"teleport\", \"summary\": \"Pawn moved 5000 units in one frame (at most 1000 expected)\", \"signature\": \"teleport:Pawn\", \"count\": 1}"));
            run.Findings.Add(Oow("Cone", 12));
            run.Findings.Add(Oow("Rail", 1));
            run.Findings.Add(Oow("Bench", 3, "error"));
            run.Findings.Add(Oow("Sign", 1));
            run.NotABug.Add("out_of_world:Sign");
            AutopilotSession.Runs.Add(run);
            var report = ReportText(run).Replace("\r", "");
            StringAssert.Contains("- [engine · suspicion · teleport] Pawn moved 5000 units in one frame (at most 1000 expected)\n", report);
            StringAssert.Contains("- [engine · error · out_of_world] 4 kinds: Cone (×12), Rail, Bench (×3), Sign (not a bug) — e.g. Cone is below the world's KillZ (-1000)\n", report);
            Assert.AreEqual(2, report.Split('\n').Count(l => l.StartsWith("- [engine", StringComparison.Ordinal)), report);
            // One card for the detector, every kind on it; its own cards under Show each
            notSaid.Add("Rail is below");
            Check("result, many kinds", v => v.SelectedId = run.Id, null, "ENGINE FINDINGS · 5", "4 kinds", "Cone ×12 · Rail · Bench ×3 · Sign", "Show each",
                "Cone is below the world's KillZ");
            notSaid.Clear();

            // The feed: the first 3 kinds of a detector, then one line saying there are more, then none
            var live = new AutopilotRun { Id = "layout-kinds-feed", Kind = "explore", Prompt = "Explore the game", Started = now };
            AutopilotSession.Runs.Add(live);
            var onFinding = typeof(AutopilotSession).GetMethod("OnFinding", BindingFlags.Static | BindingFlags.NonPublic);
            foreach (var kind in new[] { "A", "B", "C", "D", "E" })
                onFinding.Invoke(null, new object[] { Oow(kind, 1) });
            onFinding.Invoke(null, new object[] { Oow("A", 10) });
            onFinding.Invoke(null, new object[] { Oow("E", 10) });
            var lines = live.Feed.Where(l => l.Kind == "engine").Select(l => l.Text).ToList();
            CollectionAssert.AreEqual(new[]
            {
                "A is below the world's KillZ (-1000)", "B is below the world's KillZ (-1000)", "C is below the world's KillZ (-1000)",
                "D is below the world's KillZ (-1000) (and more out_of_world findings: all of them are in the result)",
                "A is below the world's KillZ (-1000) (×10)",
            }, lines, string.Join("\n", lines));
            Assert.AreEqual(5, live.Findings.Count);
        }

        static string ReportText(AutopilotRun run) =>
            (string)typeof(AutopilotView).GetMethod("Report", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, new object[] { run });

        // -- the run's id line and its icons; the composer's link and Disconnect ----------------------------------------

        [Test]
        public void TheRunsActionsAreIconsOnItsIdLine()
        {
            EditorHost.TestClient(null);  // (not connected: Run again greyed)
            var now = AutopilotText.UnixNow;
            var dir = Path.Combine(folder, "run-icons");
            Directory.CreateDirectory(dir);
            var run = new AutopilotRun
            {
                Id = "layout-20261016-235900", Kind = "verify", Prompt = "Verify that the gate opens when the lever beside it is pulled twice",
                Started = now - 60, Ended = now, Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It opened.\"}"),
                ReportDir = dir, RunFrame = Json.ParseObject("{\"kind\": \"verify\", \"claim\": \"the gate opens\"}"),
            };
            AutopilotSession.Runs.Add(run);
            var names = new[] { AutopilotView.RunAgainName, AutopilotView.CopyReportName, AutopilotView.RunFolderName };
            Assert.AreEqual(new[] { "Run again", "Copy report", "Run folder" }, names);
            var shapes = new[] { AutopilotUI.Glyph.Shape.Retry, AutopilotUI.Glyph.Shape.Clipboard, AutopilotUI.Glyph.Shape.Folder };
            var sizes = new[] { 300, 320, 340 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes).ToArray();
            foreach (var withReport in new[] { false, true })
            {
                // (an old run's report.html in its folder: no Report button any more, the three icons alone)
                if (withReport) File.WriteAllText(Path.Combine(dir, "report.html"), "<html></html>");
                foreach (var size in sizes)
                {
                    Show(size, v => v.SelectedId = run.Id);
                    var at = $"at {size}{(withReport ? ", with an old report.html" : "")}";
                    var rows = host.Query(className: "run-head").ToList();
                    Assert.AreEqual(1, rows.Count, $"one id line {at}");
                    var row = rows[0];
                    Assert.AreEqual(FlexDirection.Row, row.resolvedStyle.flexDirection);
                    // The id line: left, growing; Run again, Copy report and Run folder its siblings at its right, in order
                    var id = row.Q<Label>(className: "run-id");
                    Assert.AreSame(row, id.parent);
                    StringAssert.StartsWith("RUN layout-20261016-235900 // VERIFY", id.text);
                    Assert.Greater(id.resolvedStyle.flexGrow, 0f, "the id line grows");
                    Assert.AreEqual(row.worldBound.xMin, id.worldBound.xMin, 0.5f, $"the id line at the left {at}");
                    var icons = row.Query(className: "icon").ToList();
                    Assert.AreEqual(3, icons.Count, at);
                    for (var i = 0; i < 3; ++i)
                    {
                        Assert.AreSame(row, icons[i].parent, $"{names[i]} beside the id line {at}");
                        Assert.AreEqual(names[i], icons[i].tooltip);
                        Assert.AreEqual(shapes[i], icons[i].Q<AutopilotUI.Glyph>().Is);
                        Assert.IsNull(icons[i].Q<Label>(), $"no words on {names[i]}");
                        var r = icons[i].worldBound;
                        // (on the row: centred on it when wide, at its top when narrow, where the id line may wrap)
                        if (size.x > AutopilotView.WideFrom) Assert.AreEqual(row.worldBound.center.y, r.center.y, 0.5f, $"{names[i]} on the row {at}");
                        else Assert.AreEqual(row.worldBound.yMin, r.yMin, 0.5f, $"{names[i]} at the row's top {at}");
                        Assert.GreaterOrEqual(r.xMin, id.worldBound.xMax - 0.5f, $"{names[i]} after the words {at}");
                        if (i > 0) Assert.GreaterOrEqual(r.xMin, icons[i - 1].worldBound.xMax - 0.5f, $"{names[i]} after {names[i - 1]} {at}");
                    }
                    Assert.IsTrue(icons[0].ClassListContains("primary"), "Run again in the accent");
                    // (not connected: greyed, but pressed it says why on the status line)
                    Assert.IsTrue(icons[0].ClassListContains("off"), $"Run again greyed without the agent service {at}");
                    Assert.IsTrue(icons[2].enabledSelf, $"Run folder: the run's folder is there {at}");
                    // Run folder last, at the row's right: no Report button
                    var last = icons[2];
                    Assert.AreSame(last, row.Query(className: "btn").ToList().Last(), $"Run folder the last button {at}");
                    Assert.AreEqual(row.worldBound.xMax, last.worldBound.xMax, 0.5f, $"right-aligned {at}");
                    StringAssert.DoesNotContain("Report", string.Join("|", row.Query<Label>().ToList().Select(l => l.text)), at);
                    // The prompt under the row, the page's gap between them (14 px; 12 in a narrow window)
                    var prompt = host.Q(className: "page").Query<Label>().ToList().First(l => l.text.StartsWith("Verify that the gate", StringComparison.Ordinal));
                    var gap = prompt.worldBound.yMin - row.worldBound.yMax;
                    Assert.AreEqual(size.x > AutopilotView.WideFrom ? 14f : 12f, gap, 0.5f, $"the prompt under the row {at} ({gap:0.#} px)");
                    // Each once, nowhere else (no row of buttons with words at the page's end)
                    var words = Words();
                    foreach (var w in new[] { "Run again", "Copy report", "Run folder" }) StringAssert.DoesNotContain(w, words, at);
                    Assert.AreEqual(3, host.Query(className: "icon").ToList().Count(e => names.Contains(e.tooltip)), $"each once {at}");
                    Assert.IsEmpty(Problems("result, its icons", size, out _));
                }
            }
            // Not connected, pressed: the status line says why, and nothing starts
            Show(new Vector2Int(1400, 900), v => v.SelectedId = run.Id);
            Press(host.Q(className: "run-head").Query(className: "icon").First());
            Assert.AreEqual(AutopilotStatus.RunOffline, AutopilotStatus.Shown(UnityEditor.EditorApplication.timeSinceStartup));
            // Connected, no run going: Run again can be pressed
            Client();
            Show(new Vector2Int(560, 480), v => v.SelectedId = run.Id);
            var again = host.Q(className: "run-head").Query(className: "icon").First();
            Assert.IsTrue(again.enabledSelf && !again.ClassListContains("off"), "Run again, connected");
        }

        [Test]
        public void TheLinkAndDisconnectAreOneRow()
        {
            // The composer's foot: the link (and the address) and Disconnect on one row at the right, at any width
            PlaytestSettings.Get().Prompt = "";
            var sizes = new[] { 300, 320, 340 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes).ToArray();
            foreach (var size in sizes)
            {
                Show(size, null, v => v.TestShowComposer(ServiceUrl));
                // (● CONNECTED: the dot drawn, the fonts have none)
                var label = host.Query<Label>().ToList().Single(l => l.text == "CONNECTED");
                var link = label.parent;
                Assert.IsTrue(link.ClassListContains("dotlabel") && link.Q(className: "round-dot") != null, $"the dot before CONNECTED at {size}");
                var row = link.parent;
                var disconnect = row.Query(className: "btn").ToList().Single(b => b.Q<Label>()?.text == "Disconnect");
                Assert.AreSame(row, disconnect.parent, $"siblings at {size}");
                Assert.AreEqual(Wrap.NoWrap, row.resolvedStyle.flexWrap, $"one row at {size}");
                Assert.AreEqual(disconnect.worldBound.center.y, link.worldBound.center.y, 0.5f, $"the link on Disconnect's row at {size}");
                Assert.LessOrEqual(link.worldBound.xMax, disconnect.worldBound.xMin + 0.5f, $"the link before Disconnect at {size}");
                Assert.AreEqual(row.worldBound.xMax, disconnect.worldBound.xMax, 0.5f, $"Disconnect at the right at {size}");
                var url = row.Q<Label>(className: "link-url");
                Assert.GreaterOrEqual(url.worldBound.xMin, link.worldBound.xMax - 0.5f, $"the address after the link at {size}");
                Assert.LessOrEqual(url.worldBound.xMax, disconnect.worldBound.xMin + 0.5f, $"the address before Disconnect at {size}");
                // (at the right: when the address has all the room it needs, the room is left of the link)
                var full = url.MeasureTextSize(url.text, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x;
                if (url.contentRect.width >= full - 0.5f)
                    Assert.Greater(link.worldBound.xMin, row.worldBound.xMin + 0.5f, $"right-aligned at {size}");
                Assert.IsEmpty(Problems("composer, the link", size, out _));
            }
        }

        // -- the status line; Reset memory confirmed in place -------------------------------------------------------

        static readonly MethodInfo TickMethod = typeof(AutopilotView).GetMethod("Tick", BindingFlags.Instance | BindingFlags.NonPublic);

        VisualElement StatusBar() => host.Q(className: "status-bar");

        [Test]
        public void TheStatusLineSaysWhatAClickDid()
        {
            var now = AutopilotText.UnixNow;
            var run = new AutopilotRun
            {
                Id = "layout-status", Kind = "verify", Prompt = "Verify that the gate opens", Started = now - 60, Ended = now,
                Result = Json.ParseObject("{\"verdict\": \"confirmed\", \"reason\": \"It opened.\"}"),
            };
            AutopilotSession.Runs.Add(run);
            try
            {
                AutopilotStatus.TestAge(60);
                foreach (var size in Sizes)
                {
                    // Nothing said: no line, no room taken
                    var view = Show(size, v => v.SelectedId = run.Id);
                    view.UpdateStatus();
                    Layout();
                    Assert.AreEqual(DisplayStyle.None, StatusBar().resolvedStyle.display, $"hidden with nothing to say at {size}");
                    // Copy report: said on the main column's last row, one line, its whole text in its tooltip
                    Press(host.Query(className: "icon").ToList().Single(b => b.tooltip == AutopilotView.CopyReportName));
                    view.UpdateStatus();
                    Layout();
                    var bar = (Label)StatusBar();
                    Assert.AreEqual(DisplayStyle.Flex, bar.resolvedStyle.display, $"shown at {size}");
                    Assert.AreEqual(AutopilotStatus.CopiedReport, bar.text);
                    Assert.AreEqual(bar.text, bar.tooltip);
                    Assert.AreSame(bar.parent.Children().Last(), bar, "the main column's last row");
                    Assert.AreEqual(host.worldBound.yMax, bar.worldBound.yMax, 0.5f, $"at the window's foot at {size}");
                    Assert.AreEqual(TextOverflow.Ellipsis, bar.resolvedStyle.textOverflow);
                    Assert.AreEqual(AutopilotUI.Hex("#8b8f98"), bar.resolvedStyle.color);
                    Assert.AreEqual(11f, bar.resolvedStyle.fontSize, 0.01f);
                    Assert.IsEmpty(Problems("the status line", size, out _));
                    // After 8 s: gone
                    AutopilotStatus.TestAge(AutopilotStatus.Seconds + 0.1);
                    view.UpdateStatus();
                    Layout();
                    Assert.AreEqual(DisplayStyle.None, StatusBar().resolvedStyle.display, $"gone after 8 s at {size}");
                }
                // Never on the setup's pages
                AutopilotStatus.Say(AutopilotStatus.Copied);
                var setup = Show(new Vector2Int(1400, 900), v => Setup(v, 1));
                setup.UpdateStatus();
                Layout();
                Assert.AreEqual(DisplayStyle.None, StatusBar().resolvedStyle.display, "not on the setup");
                // The words
                Assert.AreEqual("Told the agent: physics.fell_through_floor is not a bug", AutopilotStatus.NotABug("physics.fell_through_floor"));
                Assert.AreEqual("Not connected: connect to send feedback", AutopilotStatus.FeedbackOffline);
                Assert.AreEqual("Open the scene to show this finding in it", AutopilotStatus.NoScene);
                Assert.AreEqual("Nothing in the open scene near that place", AutopilotStatus.NothingNear);
                Assert.AreEqual("Couldn’t save the usage to C:\\x\\AutopilotUsage.json (error 5)", AutopilotStatus.UsageNotSaved("C:\\x\\AutopilotUsage.json", 5));
            }
            finally
            {
                AutopilotStatus.TestAge(60);
            }
        }

        [Test]
        public void ResetMemoryIsConfirmedInPlace()
        {
            var c = Client();
            c.TestReceive("{\"type\": \"memory_state\", \"runs\": 12, \"notes\": true, \"lib\": false}");
            foreach (var size in new[] { new Vector2Int(1400, 900), new Vector2Int(360, 640) })
            {
                var view = Show(size, null);
                VisualElement Reset() => host.Query(className: "savedata-reset").ToList().First(b => Shown(b, host) || !view.Wide);
                Press(Reset());
                Layout();
                // Asked in place: the question, its line, Reset memory and Cancel (the dropdown opened when narrow)
                var ask = host.Query(className: "reset-confirm").ToList().Where(e => Shown(e, host)).ToList();
                Assert.AreEqual(1, ask.Count, $"the confirm in place at {size}");
                var words = Words();
                StringAssert.Contains(AutopilotView.ResetQuestion, words);
                StringAssert.Contains(AutopilotView.ResetLine, words);
                Assert.IsEmpty(Problems("reset, asked", size, out _));
                // Cancel: nothing sent, the footer back
                sent.Clear();
                Press(ask[0].Query(className: "btn").ToList().Single(b => b.Q<Label>().text == "Cancel"));
                Layout();
                Assert.IsFalse(sent.Any(s => Json.Str(Json.ParseObject(s), "type") == "clear_memory"), "Cancel sends nothing");
                Assert.AreEqual(0, host.Query(className: "reset-confirm").ToList().Count);
                // Reset memory: sent, going, then how it went
                Press(Reset());
                Layout();
                Press(host.Query(className: "reset-yes").ToList().First(e => Shown(e, host)));
                Assert.AreEqual("clear_memory", Json.Str(Json.ParseObject(sent.Last()), "type"));
                Layout();
                StringAssert.Contains(AutopilotView.ResettingLine, Words());
                c.TestReceive("{\"type\": \"memory_cleared\", \"ok\": true, \"files\": 4}");
                c.TestReceive("{\"type\": \"memory_state\", \"runs\": 0, \"notes\": false, \"lib\": false}");
                TickMethod.Invoke(view, null);
                Layout();
                words = Words();
                StringAssert.Contains("Memory reset successful", words);
                StringAssert.Contains("· empty", words);
                Assert.IsEmpty(Problems("reset, done", size, out _));
                c.TestReceive("{\"type\": \"memory_state\", \"runs\": 12, \"notes\": true, \"lib\": false}");
            }
            // While a run goes: greyed, its tooltip saying why; pressed, the status line says so and nothing is asked
            c.StartRun(new Dictionary<string, object> { ["kind"] = "goal", ["goal"] = "Reach the gate" });
            Show(new Vector2Int(1400, 900), null);
            var busy = host.Query(className: "savedata-reset").ToList().First(b => Shown(b, host));
            Assert.IsTrue(busy.ClassListContains("off"));
            Assert.AreEqual(AutopilotView.ResetBusyTip, busy.tooltip);
            Press(busy);
            Layout();
            Assert.AreEqual(0, host.Query(className: "reset-confirm").ToList().Count, "nothing asked mid-run");
            Assert.AreEqual(AutopilotStatus.ResetBusy, AutopilotStatus.Shown(UnityEditor.EditorApplication.timeSinceStartup));
            AutopilotStatus.TestAge(60);
        }

        // -- the design's pieces: the gear's outline, evidence prefixes, stopping --------------------------------------

        [Test]
        public void TheGearIsTheDesignsOutline()
        {
            var points = AutopilotUI.GearOutline;
            Assert.Greater(points.Count, 100, "the outline with its arcs");
            foreach (var p in points)
                Assert.IsTrue(p.x >= 1.5f && p.x <= 22.5f && p.y >= 1.5f && p.y <= 22.5f, $"{p} inside the 24 px box");
            Assert.AreEqual(points[0].x, points[points.Count - 1].x, 0.05f, "it closes");
            Assert.AreEqual(points[0].y, points[points.Count - 1].y, 0.05f, "it closes");
            // (the teeth's tops at y = 2 and 22, as the path has them)
            Assert.AreEqual(2f, points.Min(p => p.y), 0.05f);
            Assert.AreEqual(22f, points.Max(p => p.y), 0.05f);
        }

        [Test]
        public void EvidencePrefixesAreTheHarnessAndTime()
        {
            foreach (var (line, prefix) in new[] { ("H1 12.4 s picked up orb 1 of 4", "H1 12.4 s"), ("H2 3:20 stood in the gate's doorway", "H2 3:20"), ("A3 12.4 s opened the chest", "A3 12.4 s"), ("H2 pressed E", "H2") })
            {
                var m = AutopilotView.EvidencePrefix.Match(line);
                Assert.IsTrue(m.Success, line);
                Assert.AreEqual(prefix, m.Groups[1].Value, line);
            }
            Assert.IsFalse(AutopilotView.EvidencePrefix.Match("The gate opened at 3:20").Success, "free text stays plain");
        }

        [Test]
        public void StopReadsStoppingAndLocksTheSteerBox()
        {
            var c = Client();
            c.StartRun(new Dictionary<string, object> { ["kind"] = "goal", ["goal"] = "Reach the gate" });
            var now = AutopilotText.UnixNow;
            var live = new AutopilotRun { Id = "layout-stopping", Kind = "goal", Started = now - 40, StageSince = now - 40, Prompt = "Reach the gate", Stage = AutopilotText.StageRollout, Attempt = 1, AttemptLines = 1 };
            AutopilotSession.Runs.Add(live);
            Assert.AreSame(live, AutopilotSession.Current);
            Show(new Vector2Int(1400, 900), v => v.SelectedId = live.Id, v => v.TestUpdateSteer());
            StopButtonIs("Stop", true);
            AutopilotSession.Stop();
            Assert.IsTrue(live.Stopping);
            Assert.AreEqual(AutopilotSession.StoppingLine, live.Feed.Last().Text, "the feed says so");
            foreach (var size in Sizes)
            {
                Show(size, v => v.SelectedId = live.Id, v => v.TestUpdateSteer());
                StopButtonIs("Stopping…", false);
                var row = host.Q(className: "steer");
                Assert.IsTrue(row.Q(className: "steer-box").ClassListContains("locked"), $"the steer box locked at {size}");
                Assert.IsFalse(row.Q<TextField>().enabledInHierarchy, $"the box locked at {size}");
                Assert.IsFalse(row.Q(className: "btn").enabledInHierarchy, $"Steer locked at {size}");
                Assert.IsEmpty(Problems("live, stopping", size, out _));
            }
        }

        void StopButtonIs(string label, bool enabled)
        {
            var b = host.Q(className: "live-head").Query(className: "btn").ToList().Single();
            Assert.AreEqual(label, b.Q<Label>().text);
            Assert.AreEqual(enabled, b.enabledInHierarchy, label);
        }

        // -- the steer box -------------------------------------------------------------------------------------------

        [Test]
        public void TheSteerBoxWaitsForTheRollout()
        {
            var c = Client();
            c.StartRun(new Dictionary<string, object> { ["kind"] = "explore", ["minutes"] = 20 });
            Assert.IsTrue(c.CanSteer);
            var now = AutopilotText.UnixNow;
            var live = new AutopilotRun { Id = "layout-steer", Kind = "explore", Started = now - 40, StageSince = now - 40, Prompt = "Explore for 20 minutes", Stage = 1 };
            AutopilotSession.Runs.Add(live);
            Assert.AreSame(live, AutopilotSession.Current);
            var sizes = new[] { 300, 320, 340, 360, 400 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes);
            foreach (var size in sizes)
            {
                Rect? first = null;
                foreach (var stage in new[] { 0, 1, 2, 3, AutopilotText.StageRollout, AutopilotText.StageResults, AutopilotText.StageReport })
                {
                    live.Stage = stage;
                    var at = $"at {AutopilotText.Stages[stage]}, {size.x}x{size.y}";
                    var view = Show(size, v => v.SelectedId = live.Id, v => v.TestUpdateSteer());
                    var row = host.Q(className: "steer");
                    var field = row.Q<TextField>();
                    var button = row.Q(className: "btn");
                    var rollout = stage == AutopilotText.StageRollout;
                    // Shown at every stage of a run going (same place), typed in at every stage; Steer sends only at the
                    // Rollout, its tooltip saying so before
                    Assert.AreEqual(DisplayStyle.Flex, row.resolvedStyle.display, $"the steer row shown {at}");
                    Assert.IsTrue(field.enabledInHierarchy, $"the box can be typed in {at}");
                    Assert.AreEqual(AutopilotView.SteerHint, field.textEdition.placeholder, at);
                    Assert.AreEqual("You can steer once the game is playing", AutopilotView.SteerWaitHint);
                    Assert.AreEqual(rollout ? "" : AutopilotView.SteerWaitHint, button.tooltip, at);
                    // What was typed stays, and the button can't send it before the Rollout
                    field.value = "go round the rocks";
                    view.TestUpdateSteer();
                    Assert.AreEqual(rollout, button.enabledInHierarchy, $"the Steer button {at}");
                    Assert.AreEqual("go round the rocks", field.value, at);
                    if (rollout)
                    {
                        // (one line of words: a new line typed or pasted is taken out)
                        field.value = "go round\nthe rocks\r\n";
                        Assert.AreEqual("go round the rocks", field.value, at);
                    }
                    // Both hints fit the box (no clipping) at every width checked: it wraps them, as tall as the longer needs
                    field.value = "";
                    view.TestUpdateSteer();
                    Layout();
                    var text = field.Q<TextElement>();
                    var room = text.contentRect;
                    foreach (var hint in new[] { AutopilotView.SteerHint })
                    {
                        foreach (var word in hint.Split(' '))
                        {
                            var w = text.MeasureTextSize(word, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x;
                            Assert.LessOrEqual(w, room.width + 0.5f, $"the hint's word \"{word}\" needs {w:0.#} px, the box has {room.width:0.#} {at}");
                        }
                        var need = text.MeasureTextSize(hint, room.width, VisualElement.MeasureMode.AtMost, 0, VisualElement.MeasureMode.Undefined);
                        Assert.Greater(need.y, 0f, $"the hint measured {at}");
                        Assert.LessOrEqual(need.y, room.height + 0.5f, $"\"{hint}\" needs {need.y:0.#} px of height, the box has {room.height:0.#} {at}");
                    }
                    Assert.LessOrEqual(field.worldBound.xMax, button.worldBound.xMin + 0.5f, $"the box beside the button {at}");
                    Assert.IsEmpty(Problems("live, steer " + at, size, out _));
                    // The same place at every stage: no jump when the Rollout comes or goes
                    var r = row.worldBound;
                    first ??= r;
                    Assert.AreEqual(first.Value.yMin, r.yMin, 0.5f, $"the steer row's top {at}");
                    Assert.AreEqual(first.Value.height, r.height, 0.5f, $"the steer row's height {at}");
                }
            }
        }

        [Test]
        public void TheSteerBoxSendsAHintOrARedirect()
        {
            // An agent service that tells hints from redirects ("steer_mode"): the box says play goes on, Send (a hint)
            // and Redirect beside it (the attempt playing now ends), both only at the Rollout, everything fitting
            var c = Client();
            c.TestReceive("{\"type\": \"welcome\", \"role\": \"editor\", \"session\": \"layout\", \"features\": [\"account\", \"steer\", \"steer_mode\"]}");
            c.StartRun(new Dictionary<string, object> { ["kind"] = "explore", ["minutes"] = 20 });
            Assert.IsTrue(c.CanRedirect);
            var now = AutopilotText.UnixNow;
            var live = new AutopilotRun { Id = "layout-steer-modes", Kind = "explore", Started = now - 40, StageSince = now - 40, Prompt = "Explore for 20 minutes", Stage = 1 };
            AutopilotSession.Runs.Add(live);
            Assert.AreSame(live, AutopilotSession.Current);
            var sizes = new[] { 300, 320, 360 }.Select(w => new Vector2Int(w, 700)).Concat(Sizes);
            foreach (var size in sizes)
            {
                foreach (var stage in new[] { 3, AutopilotText.StageRollout })
                {
                    live.Stage = stage;
                    var at = $"at {AutopilotText.Stages[stage]}, {size.x}x{size.y}";
                    var view = Show(size, v => v.SelectedId = live.Id, v => v.TestUpdateSteer());
                    var row = host.Q(className: "steer");
                    var field = row.Q<TextField>();
                    var send = row.Q(className: "primary");
                    var redirect = row.Q(className: "steer-redirect");
                    var rollout = stage == AutopilotText.StageRollout;
                    Assert.AreEqual(AutopilotView.SteerHintModes, field.textEdition.placeholder, at);
                    Assert.AreEqual("Add a hint; Autopilot keeps playing", AutopilotView.SteerHintModes);
                    Assert.AreEqual("Send", send.Q<Label>().text, at);
                    Assert.AreEqual("Redirect", redirect.Q<Label>().text, at);
                    Assert.AreEqual(DisplayStyle.Flex, redirect.resolvedStyle.display, $"Redirect shown {at}");
                    Assert.AreEqual(rollout ? AutopilotView.SteerSendTip : AutopilotView.SteerWaitHint, send.tooltip, at);
                    Assert.AreEqual(rollout ? AutopilotView.SteerRedirectTip : AutopilotView.SteerWaitHint, redirect.tooltip, at);
                    field.value = "go round the rocks";
                    view.TestUpdateSteer();
                    Assert.AreEqual(rollout, send.enabledInHierarchy, $"Send {at}");
                    Assert.AreEqual(rollout, redirect.enabledInHierarchy, $"Redirect {at}");
                    field.value = "";
                    view.TestUpdateSteer();
                    Layout();
                    var text = field.Q<TextElement>();
                    var room = text.contentRect;
                    var hint = AutopilotView.SteerHintModes;
                    foreach (var word in hint.Split(' '))
                    {
                        var w = text.MeasureTextSize(word, 0, VisualElement.MeasureMode.Undefined, 0, VisualElement.MeasureMode.Undefined).x;
                        Assert.LessOrEqual(w, room.width + 0.5f, $"the hint's word \"{word}\" needs {w:0.#} px, the box has {room.width:0.#} {at}");
                    }
                    var need = text.MeasureTextSize(hint, room.width, VisualElement.MeasureMode.AtMost, 0, VisualElement.MeasureMode.Undefined);
                    Assert.LessOrEqual(need.y, room.height + 0.5f, $"\"{hint}\" needs {need.y:0.#} px of height, the box has {room.height:0.#} {at}");
                    Assert.LessOrEqual(field.worldBound.xMax, send.worldBound.xMin + 0.5f, $"the box beside Send {at}");
                    Assert.LessOrEqual(send.worldBound.xMax, redirect.worldBound.xMin + 0.5f, $"Redirect after Send {at}");
                    Assert.LessOrEqual(redirect.worldBound.xMax, row.worldBound.xMax + 0.5f, $"Redirect inside the row {at}");
                    Assert.IsEmpty(Problems("live, steer modes " + at, size, out _));
                }
            }
        }
    }
}
