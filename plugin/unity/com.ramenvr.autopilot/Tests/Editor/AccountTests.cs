// Local account frames parse provider, model, URL, key masks, and run choices.

using System.Collections.Generic;
using NUnit.Framework;

namespace Autopilot.Playtest.Tests
{
    public class AccountTests
    {
        static Dictionary<string, object> Frame(string json) => Json.ParseObject(json);

        [Test]
        public void ReadsJevConfigurationAndMasksKeys()
        {
            var account = AccountInfo.From(Frame(@"{""mode"":""own_keys"",""keys"":{""decision"":""••••1234"",""llm"":""••••abcd""},""jev"":{""configured"":true,""provider"":""custom"",""base_url"":""https://jev.example.test"",""model"":""model-x"",""api_key"":""secret1234""}}"));
            Assert.AreEqual(AccountInfo.ModeOwnKeys, account.Mode);
            Assert.IsTrue(account.JevConfigured);
            Assert.AreEqual("custom", account.JevProvider);
            Assert.AreEqual("https://jev.example.test", account.JevBaseUrl);
            Assert.AreEqual("model-x", account.JevModel);
            Assert.AreEqual("••••1234", account.JevApiKey);
            Assert.AreEqual("••••1234", account.DecisionKey);
            Assert.AreEqual("••••abcd", account.LlmKey);
        }

        [Test]
        public void MissingOrShortKeysAreNotDisplayed()
        {
            var account = AccountInfo.From(Frame(@"{""mode"":""none"",""jev"":{""configured"":false,""api_key"":""short""},""keys"":{""decision"":""tiny""}}"));
            Assert.AreEqual(AccountInfo.ModeNone, account.Mode);
            Assert.IsFalse(account.JevConfigured);
            Assert.IsNull(account.JevApiKey);
            Assert.IsNull(account.DecisionKey);
        }

        [Test]
        public void ReadsNonSecretJevConfigurationError()
        {
            const string detail = "C:\\Users\\me\\Autopilot\\preferences.json: jev.model must be a non-empty string";
            var account = AccountInfo.From(Frame("{\"mode\":\"none\",\"jev\":{\"configured\":false,\"error\":\"" +
                detail.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"}}"));
            Assert.IsFalse(account.JevConfigured);
            Assert.AreEqual(detail, account.JevError);
            Assert.IsNull(account.JevApiKey);
        }
    }
}
