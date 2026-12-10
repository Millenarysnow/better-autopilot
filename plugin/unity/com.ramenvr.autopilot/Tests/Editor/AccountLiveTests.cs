// Account frames over a real bridge connection against Tests~/account_standin.py.

using System;
using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine.TestTools;

namespace Autopilot.Playtest.Tests
{
    public class AccountLiveTests
    {
        sealed class Host : IPlaytestHost
        {
            public string HostName => "editor";
            public string ProjectDir => "";
            public string ProjectId => "";
            public bool SessionRunning => false;
            public bool WantsInspection => false;
            public bool Session(PlaytestClient client, long id, string action, Dictionary<string, object> args) => false;
            public bool Export(string dir, Action<int?, string> done) => false;
            public void Exit(int code) { }
            public string ReportDir() => System.IO.Path.GetTempPath();
        }

        static IEnumerator Until(PlaytestClient client, Func<bool> done)
        {
            var end = DateTime.UtcNow.AddSeconds(10);
            while (!done())
            {
                if (DateTime.UtcNow > end) Assert.Fail("Timed out waiting for the account frame");
                client.Tick();
                yield return null;
            }
        }

        [UnityTest]
        public IEnumerator ReceivesLocalJevAccount()
        {
            var url = Environment.GetEnvironmentVariable("RG_STANDIN_URL");
            if (string.IsNullOrEmpty(url)) Assert.Ignore("RG_STANDIN_URL isn't set: run Tests~/account_standin.py");
            var client = new PlaytestClient(new Host());
            try
            {
                client.Connect(url);
                yield return Until(client, () => client.Connected && client.Account != null && client.Account.JevConfigured);
                Assert.AreEqual("custom-jev", client.Account.JevProvider);
                Assert.AreEqual("https://jev.test/v1", client.Account.JevBaseUrl);
                Assert.AreEqual("jev-model", client.Account.JevModel);
                Assert.AreEqual("••••1234", client.Account.JevApiKey);
            }
            finally { client.Shutdown(); }
        }
    }
}
