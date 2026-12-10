// preferences.json Jev settings and agent environment-file merging.

using System.Collections.Generic;
using System.IO;
using NUnit.Framework;

namespace Autopilot.Playtest.Tests
{
    public class PreferencesTests
    {
        string dir;
        [SetUp] public void MakeFolder() => dir = Path.Combine(Path.GetTempPath(), "autopilot-prefs-test-" + System.Guid.NewGuid().ToString("N"));
        [TearDown] public void RemoveFolder() { if (Directory.Exists(dir)) Directory.Delete(dir, true); }
        string PrefsPath => Path.Combine(dir, "Autopilot", Preferences.FileName);

        [Test]
        public void MissingOrCorruptFileUsesDefaults()
        {
            Assert.IsFalse(Preferences.Load(PrefsPath).Onboarded);
            Assert.IsNull(Preferences.Load(PrefsPath).ResearchAgent);
            Directory.CreateDirectory(Path.GetDirectoryName(PrefsPath));
            File.WriteAllText(PrefsPath, "{broken");
            Assert.IsFalse(Preferences.Load(PrefsPath).Onboarded);
        }

        [Test]
        public void UpdateMergesPreferences()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(PrefsPath));
            File.WriteAllText(PrefsPath, @"{""other"":""kept"",""jev"":{""provider"":""before""}}");
            Assert.IsTrue(Preferences.Update(new Dictionary<string, object> { ["onboarded"] = true, ["research_agent"] = false }, PrefsPath));
            var raw = Preferences.ReadRaw(PrefsPath);
            Assert.AreEqual("kept", raw["other"]);
            Assert.AreEqual(1L, raw["version"]);
            Assert.IsTrue(Preferences.Load(PrefsPath).Onboarded);
            Assert.AreEqual(false, Preferences.Load(PrefsPath).ResearchAgent);
        }

        [Test]
        public void SaveJevValidatesAndPreservesExistingKeyAndUnknownFields()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(PrefsPath));
            File.WriteAllText(PrefsPath, @"{""other"":7,""jev"":{""api_key"":""previous-key-1234"",""timeout"":3.0}}");
            var config = new JevConfig { Provider = "custom", BaseUrl = "https://jev.example.test/", Model = "model-v1" };
            Assert.IsTrue(Preferences.SaveJev(config, out var error, PrefsPath), error);
            var raw = Preferences.ReadRaw(PrefsPath);
            Assert.AreEqual(7L, raw["other"]);
            var jev = (Dictionary<string, object>)raw["jev"];
            Assert.AreEqual("previous-key-1234", jev["api_key"]);
            Assert.AreEqual(3.0, jev["timeout"]);
            Assert.AreEqual("https://jev.example.test", jev["base_url"]);
            Assert.AreEqual("custom", jev["provider"]);
        }

        [Test]
        public void JevRejectsInvalidUrlModelAndKey()
        {
            var config = new JevConfig { BaseUrl = "file:///tmp/x", Model = "m", ApiKey = "key" };
            Assert.IsFalse(config.Validate(out _));
            config.BaseUrl = "https://jev.example.test"; config.Model = " ";
            Assert.IsFalse(config.Validate(out _));
            config.Model = "m"; config.ApiKey = "bad key";
            Assert.IsFalse(config.Validate(out _));
        }

        [Test]
        public void EnvMergeKeepsOtherKeysAndWritesCodingAgentValues()
        {
            var path = Path.Combine(dir, AutopilotEnv.FileName);
            var original = "# keep\nOPENAI_API_KEY=old\n";
            var values = AutopilotEnv.ByokKeys(CodingAgents.OpenCode, LlmProviders.OpenRouter, "new-key");
            var merged = AutopilotEnv.Merge(original, values);
            StringAssert.Contains("OPENAI_API_KEY=old", merged);
            StringAssert.Contains("AUTOPILOT_AGENT=opencode", merged);
            StringAssert.Contains("AUTOPILOT_OPENCODE_PROVIDER=openrouter", merged);
            StringAssert.Contains("OPENROUTER_API_KEY=new-key", merged);
            Assert.IsTrue(AutopilotEnv.Write(values, path));
            Assert.AreEqual("opencode", AutopilotEnv.SavedCodingAgent(path));
            Assert.AreEqual("openrouter", AutopilotEnv.SavedLlmProvider(path));
        }
    }
}
