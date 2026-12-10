// The agent service's account frame, including local Jev settings and available run choices.

using System;
using System.Collections.Generic;

namespace Autopilot.Playtest
{
    /// <summary>The agent service's `account` frame.</summary>
    public sealed class AccountInfo
    {
        public const string ModeOwnKeys = "own_keys";
        public const string ModeNone = "none";

        /// <summary>"own_keys" or "none".</summary>
        public string Mode = ModeNone;
        /// <summary>The last four characters of the keys the agent service has, as it shows them ("••••a91f"), or
        /// null.</summary>
        public string DecisionKey;
        public string LlmKey;
        public bool JevConfigured;
        public string JevProvider = "";
        public string JevBaseUrl = "";
        public string JevModel = "";
        public string JevApiKey;
        public string JevError = "";
        /// <summary>The frame's `coding_agent` as it said it ("opencode", "claude", "codex"), or null: an agent service
        /// from before it says none.</summary>
        public string CodingAgentSaid;
        /// <summary>The Coding Agent runs with the user's keys use (OpenCode when the frame says none).</summary>
        public string CodingAgent => CodingAgentSaid ?? CodingAgents.OpenCode;
        /// <summary>The frame's `llm_provider` as it said it ("anthropic", "openrouter"...), or null: an agent service
        /// from before it says none.</summary>
        public string LlmProviderSaid;
        /// <summary>The LLM provider runs with the user's keys use (when the frame says none: the Coding Agent's own,
        /// else Anthropic).</summary>
        public string LlmProvider => LlmProviderSaid ?? CodingAgents.ProviderOf(CodingAgent) ?? LlmProviders.Anthropic;
        /// <summary>The run box's Model dropdown's choices (run_choices; not offered when the frame has none).</summary>
        public RunChoices RunChoices = new RunChoices();

        public static AccountInfo From(Dictionary<string, object> m)
        {
            var a = new AccountInfo();
            if (m == null) return a;
            var mode = Json.Str(m, "mode");
            a.Mode = mode == ModeOwnKeys ? ModeOwnKeys : ModeNone;
            var keys = Json.Obj(m, "keys");
            a.DecisionKey = Masked(Json.Str(keys, "decision", null));
            a.LlmKey = Masked(Json.Str(keys, "llm", null));
            var jev = Json.Obj(m, "jev");
            a.JevConfigured = Json.Bool(jev, "configured", false);
            a.JevProvider = Json.Str(jev, "provider");
            a.JevBaseUrl = Json.Str(jev, "base_url");
            a.JevModel = Json.Str(jev, "model");
            a.JevApiKey = Masked(Json.Str(jev, "api_key", null));
            a.JevError = Json.Str(jev, "error");
            var agent = Json.Str(m, "coding_agent", null)?.Trim();
            a.CodingAgentSaid = string.IsNullOrEmpty(agent) ? null : agent;
            var provider = Json.Str(m, "llm_provider", null)?.Trim();
            a.LlmProviderSaid = string.IsNullOrEmpty(provider) ? null : provider;
            a.RunChoices = RunChoices.Read(m);
            return a;
        }

        // (only an ending the agent service masked: never more than "••••" and four characters)
        static string Masked(string v)
        {
            if (string.IsNullOrEmpty(v) || v.Trim().Length < 8) return null;
            v = v.Trim();
            return "••••" + v.Substring(v.Length - 4);
        }

        public bool HasKeys => DecisionKey != null || LlmKey != null;

        /// <summary>The saved keys' endings in a line ("Decision provider ••••a91f · Coding Agent: OpenCode (Anthropic)
        /// ••••3c2e"), "" when none.</summary>
        public string KeysLine()
        {
            var parts = new List<string>();
            if (DecisionKey != null) parts.Add("Decision provider " + DecisionKey);
            if (LlmKey != null) parts.Add($"Coding Agent: {CodingAgents.Name(CodingAgent)} ({LlmProviders.Name(LlmProvider)}) " + LlmKey);
            return string.Join(" · ", parts);
        }
    }

    /// <summary>The Coding Agents runs with the user's keys can use (the agent service's AUTOPILOT_AGENT, the account
    /// frame's `coding_agent`), in the first-run setup's order; OpenCode is the default.</summary>
    public static class CodingAgents
    {
        public const string Claude = "claude";
        public const string Codex = "codex";
        public const string OpenCode = "opencode";

        public static readonly string[] All = { Claude, Codex, OpenCode };

        /// <summary>One of All for an id ("Codex " too): OpenCode for none or another.</summary>
        public static string Normalize(string id)
        {
            var a = (id ?? "").Trim().ToLowerInvariant();
            return Array.IndexOf(All, a) >= 0 ? a : OpenCode;
        }

        /// <summary>An agent as shown: "Claude Code", "Codex", "OpenCode", another id as it is (none: OpenCode, the
        /// agent service's default).</summary>
        public static string Name(string id)
        {
            var a = (id ?? "").Trim();
            switch (a.ToLowerInvariant())
            {
                case Claude: return "Claude Code";
                case Codex: return "Codex";
                case "":
                case OpenCode: return "OpenCode";
                default: return a;
            }
        }

        /// <summary>The one LLM provider an agent takes keys for (Claude Code: Anthropic; Codex: OpenAI), or null:
        /// OpenCode takes any of LlmProviders.All.</summary>
        public static string ProviderOf(string agent)
        {
            switch (Normalize(agent))
            {
                case Claude: return LlmProviders.Anthropic;
                case Codex: return LlmProviders.OpenAI;
                default: return null;
            }
        }
    }

    /// <summary>The LLM providers runs with the user's keys can use (OpenCode's AUTOPILOT_OPENCODE_PROVIDER, the account
    /// frame's `llm_provider`), in the first-run setup's order: the first is the default.</summary>
    public static class LlmProviders
    {
        public const string Anthropic = "anthropic";
        public const string OpenAI = "openai";
        public const string OpenCodeZen = "opencode";
        public const string OpenRouter = "openrouter";
        public const string DeepSeek = "deepseek";
        public const string Google = "google";

        public static readonly string[] All = { Anthropic, OpenAI, OpenCodeZen, OpenRouter, DeepSeek, Google };

        /// <summary>One of All for an id ("OpenAI " too): Anthropic for none or another.</summary>
        public static string Normalize(string id)
        {
            var p = (id ?? "").Trim().ToLowerInvariant();
            return Array.IndexOf(All, p) >= 0 ? p : Anthropic;
        }

        /// <summary>A provider as shown: "Anthropic", "OpenAI", "OpenCode Zen", "OpenRouter", "DeepSeek", "Gemini",
        /// another id as it is (none: Anthropic, the agent service's default).</summary>
        public static string Name(string id)
        {
            var p = (id ?? "").Trim();
            switch (p.ToLowerInvariant())
            {
                case "":
                case Anthropic: return "Anthropic";
                case OpenAI: return "OpenAI";
                case OpenCodeZen: return "OpenCode Zen";
                case OpenRouter: return "OpenRouter";
                case DeepSeek: return "DeepSeek";
                case Google: return "Gemini";
                default: return p;
            }
        }
    }

}
