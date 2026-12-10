"""The local coding agents and models the editor run box offers and remembers."""

import importlib.util
import os

from . import agents

AGENT_LABELS = {"opencode": "OpenCode", "claude": "Claude Code", "codex": "Codex"}
MODEL_LABELS = {"claude-opus-5-5": "Claude Opus 5.5", "anthropic/claude-opus-5.5": "Claude Opus 5.5",
                "gpt-6.1-sol": "GPT-6.1 Sol", "deepseek-v4-pro": "DeepSeek V4 Pro", "gemini-4-argon": "Gemini 4 Argon"}
_cli_model = None  # serve's --model (started_with): the model the run box starts on, before AUTOPILOT_MODEL


def started_with(model):
    """Note serve's --model: the model the run box starts on until one is picked."""
    global _cli_model
    _cli_model = (model or "").strip() or None


def claude_ready():
    """Whether Claude Code can run here: the claude extra (the Claude Agent SDK) is installed."""
    return importlib.util.find_spec("claude_agent_sdk") is not None


def bun_ready():
    """Whether OpenCode can run here: it needs Bun (autopilot/agents/opencode.py)."""
    from .agents import opencode

    try:
        opencode.bun()
    except RuntimeError:
        return False
    return True


def codex_ready():
    """Whether Codex can run here: the codex extra (openai-codex and Codex itself) is installed."""
    try:
        import openai_codex  # noqa: F401
    except ImportError:
        return False
    return True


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
        return provider == "openai" and codex_ready()
    # OpenCode plays its own provider (AUTOPILOT_OPENCODE_PROVIDER): offered when that is the key's
    return (_setting(saved, "AUTOPILOT_OPENCODE_PROVIDER").lower() or opencode.DEFAULT_PROVIDER) == provider \
        and bun_ready()


def choices():
    """The agents and models that can play with the local setup."""
    from . import account

    saved = account.user_settings()
    provider = account.llm_provider(saved)
    return [{"id": name, "label": AGENT_LABELS.get(name, name), "models": models(name, provider, saved)}
            for name in agents.NAMES if _can_play(name, provider, saved) and _has_key(name, provider, saved)]


def check(pair, listed):
    """Why the pair isn't offered, or None when it is."""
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


def remembered():
    """The saved local choice. Older preferences may still hold it in the own_keys slot."""
    from . import account

    pair = account.preferences().get("run_choice")
    if not isinstance(pair, dict):
        return None
    if "agent" not in pair:
        pair = pair.get("own_keys")
    return pair if isinstance(pair, dict) else None


def explicit_model(model=None):
    """The model asked for on the command line, which wins over the remembered pair (not over the run box's pick):
    `model` (serve's --model, for a run), else serve's --model. AUTOPILOT_MODEL is not one: it stays the default, the
    model a user who never picks plays as before and the run box starts on while nothing is remembered."""
    return (model or "").strip() or _cli_model or None


def frame():
    """The available choices and the pair the run box starts on."""
    from . import account

    listed = choices()
    pair = remembered()
    if pair is not None and not explicit_model() and check(pair, listed) is None:
        return {"agents": listed, "chosen": {"agent": pair["agent"].strip(), "model": pair["model"].strip()}}
    if not listed:
        return {"agents": listed, "chosen": None}
    setup = account.coding_agent()
    agent = next((a for a in listed if a["id"] == setup), listed[0])
    chosen = {"agent": agent["id"], "model": agent["models"][0]["id"]}
    return {"agents": listed, "chosen": chosen, **({"command_line": True} if explicit_model() else {})}


def to_save(pair):
    """The normalized local pair, or an error if the setup can't play it."""
    why = check(pair, choices())
    if why:
        return None, why
    return {"agent": pair["agent"].strip(), "model": pair["model"].strip()}, None


def for_run(choice, model, link=None):
    """Pick the run's pair, then the CLI model, then the saved pair, then the setup defaults."""
    if choice is None:
        return None, model
    listed = choices()
    tried = []
    agent = choice.get("agent") if isinstance(choice, dict) else None
    agent = agent.strip() if isinstance(agent, str) else agent
    if agent:
        first = next((a["models"][0]["id"] for a in listed if a["id"] == agent), None)
        tried.append(("The run's", {"agent": agent, "model": choice.get("model") or first}))
    # (the order: the run box's pick, then serve's --model, then the remembered pair, then AUTOPILOT_MODEL)
    if not explicit_model(model) and (pair := remembered()) is not None:
        tried.append(("The run box's", pair))
    for whose, pair in tried:
        why = check(pair, listed)
        if why is None:
            return pair["agent"].strip(), pair["model"].strip()
        if link is not None and hasattr(link, "status"):
            link.status(f"{whose} agent and model can't play here: {why}")
    return None, model
