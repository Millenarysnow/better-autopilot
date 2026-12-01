"""The agent and model a run plays with, as the plugins' run box offers and remembers them. Every list and label the
run box shows comes from here: the account frame and the runs only ask this module.

    run_choices   the account frame's {"agents": [{"id", "label", "models": [{"id", "label"}]}],
                  "chosen": {"agent", "model"} | null}: the Coding Agents that can play here, each with the models it
                  can play, and the pair the run box starts on (the one remembered, else the setup's agent and the
                  environment's model). Not offered to Aura's own plugin (a link whose mode is aura_verification)
    run_choice    save_preferences' {"agent", "model"}: one of the pairs offered, remembered for the machine
                  (preferences.json "run_choice", one per way runs go: "aura" and "own_keys"), so every editor and
                  every project starts on it. The first-run setup's AUTOPILOT_AGENT in autopilot.env is left as it is

A run the tab starts with the user's own keys plays the start frame's run "agent" and "model" when they can play here,
else serve's --model (with AUTOPILOT_AGENT), else the pair remembered, else as before (AUTOPILOT_AGENT and
AUTOPILOT_MODEL). Through Aura, Aura names the agent and model, as before.
"""

import importlib.util
import os

from . import agents, aura

AGENT_LABELS = {"opencode": "OpenCode", "claude": "Claude Code", "codex": "Codex"}
MODEL_LABELS = {"claude-opus-5-5": "Claude Opus 5.5", "anthropic/claude-opus-5.5": "Claude Opus 5.5",
                "gpt-6.1-sol": "GPT-6.1 Sol", "deepseek-v4-pro": "DeepSeek V4 Pro", "gemini-4-argon": "Gemini 4 Argon"}
AURA, OWN_KEYS = "aura", "own_keys"  # (the remembered pairs' keys: one per way runs go)
_cli_model = None  # serve's --model (started_with): the model the run box starts on, before AUTOPILOT_MODEL


def started_with(model):
    """Note serve's --model: the model the run box starts on until one is picked."""
    global _cli_model
    _cli_model = (model or "").strip() or None


def claude_ready():
    """Whether Claude Code can run here: the claude extra (the Claude Agent SDK) is installed."""
    return importlib.util.find_spec("claude_agent_sdk") is not None


def offered(link):
    """Whether the plugin on `link` is offered the run box's choices: every plugin but Aura's own, whose connection says
    aura_verification (a standalone plugin on the Aura app's agent service, "Use with Aura", says none)."""
    return link is not None and getattr(link, "mode", None) != aura.AURA_VERIFICATION


def slot(through_aura):
    """Which remembered pair applies: the one for runs through Aura, or the one for the user's own keys (signing in or
    out keeps the other)."""
    return AURA if through_aura else OWN_KEYS


def _setting(saved, name):
    return (saved.get(name) or os.environ.get(name) or "").strip()


def models(agent, provider, saved=None):
    """The models `agent` can play on `provider`, as [{"id", "label"}]: the environment's model first when one is set
    (serve's --model, AUTOPILOT_MODEL), then the provider's own (agents/session.py MODELS). The same for every agent
    for now: `agent` is where each agent's own list of models will be read."""
    from .agents.session import MODELS

    saved = {} if saved is None else saved
    ids = [_cli_model, _setting(saved, "AUTOPILOT_MODEL"), MODELS.get(provider) or MODELS["anthropic"]]
    return [{"id": m, "label": MODEL_LABELS.get(m, m)} for m in dict.fromkeys(filter(None, ids))]


def _has_key(agent, provider, saved):
    """Whether `agent` has what it plays with: a key for `provider`, saved (autopilot.env) or in the environment, and
    for Codex its own CODEX_API_KEY too (agents/codex.py api_key). Claude Code needs none: with no Anthropic key it
    plays on the user's own Claude Code sign-in (agents/claude_code.py _env keeps the user's Claude Code config then),
    so it is offered whenever it can run here (_can_play: claude_ready, the run's own import of the Claude Agent SDK);
    the sign-in itself is not checked, as a run doesn't check it either."""
    from . import account

    if agent == "claude":
        return True
    names = tuple(account.llm_keys(provider)) + (("CODEX_API_KEY",) if agent == "codex" else ())
    return any(_setting(saved, name) for name in names)


def _short(value, most=80):
    text = str(value)
    return text if len(text) <= most else text[:most] + "..."


def _can_play(agent, provider, saved):
    """Whether `agent` can play with the setup's key (its provider's) on this machine."""
    from .agents import opencode

    if agent == "claude":  # (Anthropic's keys only)
        return provider == "anthropic" and claude_ready()
    if agent == "codex":  # (OpenAI's keys only)
        return provider == "openai" and aura.codex_ready()
    # OpenCode plays its own provider (AUTOPILOT_OPENCODE_PROVIDER): offered when that is the key's
    return (_setting(saved, "AUTOPILOT_OPENCODE_PROVIDER").lower() or opencode.DEFAULT_PROVIDER) == provider \
        and aura.bun_ready()


def choices(which):
    """The run box's agents, each with its models, for the remembered pair `which` (slot())."""
    from . import account

    saved = account.user_settings()
    if which == AURA:  # (Aura names the agent: with no model picked in its chat, Claude Code on the one model that
        # plays whatever is picked, serve's --model, else AUTOPILOT_MODEL, else Autopilot's own)
        return [{"id": "claude", "label": AGENT_LABELS["claude"], "models": models("claude", "anthropic", saved)[:1]}]
    provider = account.llm_provider(saved)
    return [{"id": name, "label": AGENT_LABELS.get(name, name), "models": models(name, provider, saved)}
            for name in agents.NAMES if _can_play(name, provider, saved) and _has_key(name, provider, saved)]


def check(pair, listed):
    """Why `pair` ({"agent", "model"}) isn't one of the `listed` choices, or None when it is."""
    if not isinstance(pair, dict):
        return "it must be {agent, model}"
    agent, model = pair.get("agent"), pair.get("model")
    if not (isinstance(agent, str) and agent.strip() and isinstance(model, str) and model.strip()):
        return "it needs an agent and a model, both text"
    found = next((a for a in listed if a["id"] == agent.strip()), None)
    if found is None:
        known = ", ".join(a["id"] for a in listed) or "none"
        return f"the agent {_short(agent)} can't play with this machine's setup (agents here: {known})"
    if model.strip() not in [m["id"] for m in found["models"]]:
        return f"{found['label']} can't play the model {_short(model)} here"
    return None


def remembered(which):
    """The pair remembered for `which`, or None."""
    from . import account

    kept = account.preferences().get("run_choice")
    pair = kept.get(which) if isinstance(kept, dict) else None
    return pair if isinstance(pair, dict) else None


def explicit_model(model=None):
    """The model asked for on the command line, which wins over the remembered pair (not over the run box's pick):
    `model` (serve's --model, for a run), else serve's --model. AUTOPILOT_MODEL is not one: it stays the default, the
    model a user who never picks plays as before and the run box starts on while nothing is remembered."""
    return (model or "").strip() or _cli_model or None


def frame(which):
    """The account frame's run_choices for the remembered pair `which`: it starts on the run box's last pick, unless
    a model is asked for on the command line (explicit_model): then on that, with the setup's agent; with nothing
    remembered, on the setup's agent and its first model (serve's --model, else AUTOPILOT_MODEL, else the default)."""
    listed = choices(which)
    pair = remembered(which)
    if pair is not None and not explicit_model() and check(pair, listed) is None:
        return {"agents": listed, "chosen": {"agent": pair["agent"], "model": pair["model"]}}
    if not listed:
        return {"agents": listed, "chosen": None}
    from . import account

    setup = "claude" if which == AURA else account.coding_agent()
    agent = next((a for a in listed if a["id"] == setup), listed[0])
    return {"agents": listed, "chosen": {"agent": agent["id"], "model": agent["models"][0]["id"]}}


def to_save(pair, which):
    """save_preferences' run_choice as preferences.json changes ({"run_choice": ...}, None), the other way's pair kept;
    (None, why) when it isn't offered. Never autopilot.env: the setup's agent stays the terminal's default."""
    from . import account

    why = check(pair, choices(which))
    if why:
        return None, why
    kept = account.preferences().get("run_choice")
    kept = dict(kept) if isinstance(kept, dict) else {}
    kept[which] = {"agent": pair["agent"].strip(), "model": pair["model"].strip()}
    return {"run_choice": kept}, None


def for_run(choice, model, link=None):
    """(agent, model) a run with the user's own keys plays: the start frame's pair (`choice`, its run's "agent" and
    "model"; the agent's first model when it names none) when it can play here, else (None, model) when a model is
    asked for on the command line (serve's --model), else the pair remembered, else (None, model): the setup's
    agent (AUTOPILOT_AGENT) and serve's --model, as before. choice None (not a run the
    tab started) or Aura's own plugin: as before. A pair that can't play is said on the link."""
    if choice is None or not offered(link):
        return None, model
    listed = choices(OWN_KEYS)
    tried = []
    agent = choice.get("agent") if isinstance(choice, dict) else None
    agent = agent.strip() if isinstance(agent, str) else agent
    if agent:
        first = next((a["models"][0]["id"] for a in listed if a["id"] == agent), None)
        tried.append(("The run's", {"agent": agent, "model": choice.get("model") or first}))
    # (the order: the run box's pick, then serve's --model, then the remembered pair, then AUTOPILOT_MODEL)
    if remembered(OWN_KEYS) is not None and not explicit_model(model):
        tried.append(("The run box's", remembered(OWN_KEYS)))
    for whose, pair in tried:
        why = check(pair, listed)
        if why is None:
            return pair["agent"].strip(), pair["model"].strip()
        if link is not None and hasattr(link, "status"):
            link.status(f"{whose} agent and model can't play here: {why}")
    return None, model
