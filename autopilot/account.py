"""Local account and settings frames for the editor plugins."""

import json
import math
import os
import re
from urllib.parse import urlsplit

from . import bridge, memory

PREFERENCES = "preferences.json"
USER_ENV = "autopilot.env"
_from_user_env = {}
SETTINGS_LOCK = ".settings.lock"
_KEY_CHARS = re.compile(r"""[\s'"#]""")
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+")


def _preferences_path():
    return bridge.brain_file(PREFERENCES)


class JevConfigError(ValueError):
    """A missing or invalid Jev configuration."""


def _jev_error(path, field, message):
    return JevConfigError(f"{path}: {field} {message}")


def _read_preferences(path, *, allow_missing=False):
    try:
        with open(path, encoding="utf-8") as f:
            prefs = json.load(f)
    except FileNotFoundError:
        if allow_missing:
            return {}
        raise _jev_error(path, "jev", "requires a preferences file") from None
    except (OSError, ValueError):
        raise _jev_error(path, "jev", "could not be read from the preferences file") from None
    if not isinstance(prefs, dict):
        raise _jev_error(path, "jev", "requires the preferences file to contain a JSON object")
    return prefs


def preferences():
    """Preferences for features that can operate without a configured decision model."""
    try:
        return _read_preferences(_preferences_path(), allow_missing=True)
    except JevConfigError:
        return {}


def _validate_jev(values, path):
    from .runtime import JEV_TIMEOUT

    if not isinstance(values, dict):
        raise _jev_error(path, "jev", "must be a JSON object")
    url = values.get("base_url")
    url = url.strip().rstrip("/") if isinstance(url, str) else ""
    if not url.startswith(("http://", "https://")):
        raise _jev_error(path, "jev.base_url", "must be an http:// or https:// URL")
    try:
        parsed = urlsplit(url)
        valid_url = parsed.hostname and parsed.port != 0
    except ValueError:
        valid_url = False
    if not valid_url or any(char.isspace() or not char.isprintable() for char in url):
        raise _jev_error(path, "jev.base_url", "must be a valid URL with a host and optional port")

    key = values.get("api_key")
    if (not isinstance(key, str) or not key or _KEY_CHARS.search(key)
            or not key.isascii() or not key.isprintable()):
        raise _jev_error(path, "jev.api_key", "must be a non-empty ASCII key without whitespace, quotes or #")

    model = values.get("model")
    if not isinstance(model, str) or not model.strip():
        raise _jev_error(path, "jev.model", "must be a non-empty string")
    provider = values.get("provider", "")
    if not isinstance(provider, str):
        raise _jev_error(path, "jev.provider", "must be a string")

    timeout = values.get("timeout", JEV_TIMEOUT)
    try:
        valid_timeout = type(timeout) in (int, float) and math.isfinite(timeout) and timeout > 0
    except OverflowError:
        valid_timeout = False
    if not valid_timeout:
        raise _jev_error(path, "jev.timeout", "must be a positive finite number of seconds")

    headers = values.get("headers", {})
    if not isinstance(headers, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                                            for k, v in headers.items()):
        raise _jev_error(path, "jev.headers", "must be an object with string keys and values")
    if any(not _HEADER_NAME.fullmatch(name) or not value.isascii()
           or any(char != "\t" and not char.isprintable() for char in value)
           for name, value in headers.items()):
        raise _jev_error(path, "jev.headers", "must contain valid HTTP header names and ASCII values")
    return dict(base_url=url, api_key=key, model=model.strip(),
                provider=provider, timeout=timeout, headers=headers)


def jev_settings():
    """The decision provider configuration, validated before constructing an SDK client."""
    path = _preferences_path()
    prefs = _read_preferences(path)
    return _validate_jev(prefs.get("jev"), path)


def _user_env_path():
    return bridge.brain_file(USER_ENV)


def user_settings():
    """The keys and settings the plugins' first-run setup saved (Autopilot/autopilot.env; an empty value is none)."""
    from dotenv import dotenv_values

    try:
        return {k: v for k, v in dotenv_values(_user_env_path()).items() if v}
    except (OSError, ValueError):
        return {}


DOWNLOAD_SETTINGS = "download-settings.env"  # what the download installed last carried (its settings.env)
_ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def apply_download_settings(carried):
    """The downloads' installer, once it has installed the wheel: the settings the download carries (carried: the
    settings.env beside the installer, if present) go into
    autopilot.env over what it says, and those an earlier download carried that this one doesn't are taken out again,
    unless they were changed since. What it carried is kept (Autopilot/download-settings.env) for the next one."""
    from dotenv import dotenv_values

    new = {k: v for k, v in dotenv_values(carried).items() if v} if os.path.exists(carried) else {}
    path = _user_env_path()
    record = os.path.join(os.path.dirname(path), DOWNLOAD_SETTINGS)
    old = dotenv_values(record) if os.path.exists(record) else {}
    now = dotenv_values(path) if os.path.exists(path) else {}
    drop = set(new) | {k for k, v in old.items() if k not in new and now.get(k) == v}
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = [line.rstrip("\r\n") for line in f]
    kept = [line for line in lines if not ((m := _ENV_LINE.match(line)) and m.group(1) in drop)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if new or kept != lines:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(f"{line}\n" for line in kept + [f"{k}={v}" for k, v in new.items()])
        if os.name != "nt":
            os.chmod(path, 0o600)
    if new:
        with open(record, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(f"{k}={v}\n" for k, v in new.items())
    elif os.path.exists(record):
        os.remove(record)


def load_user_settings():
    """Before each run, load autopilot.env's keys and settings
    over the environment Autopilot was started with (the setup is where the user chose them; an editor's environment
    may hold keys of its own). One changed or removed there since the last run is changed or removed here too."""
    values = user_settings()
    for k, v in _from_user_env.items():
        if k not in values and os.environ.get(k) == v:
            os.environ.pop(k, None)
    os.environ.update(values)
    _from_user_env.clear()
    _from_user_env.update(values)


def coding_agent(saved=None):
    """The Coding Agent BYOK runs use (autopilot/agents): the setup's AUTOPILOT_AGENT in autopilot.env, else the
    environment's, else the default."""
    from . import agents

    saved = user_settings() if saved is None else saved
    name = (saved.get("AUTOPILOT_AGENT") or os.environ.get("AUTOPILOT_AGENT") or "").strip().lower()
    return name if name in agents.NAMES else agents.DEFAULT


def llm_provider(saved=None):
    """The LLM provider BYOK runs use: Anthropic for Claude Code, OpenAI for Codex, and OpenCode's own
    (AUTOPILOT_OPENCODE_PROVIDER: the setup's in autopilot.env, else the environment's;
    autopilot/agents/opencode.py)."""
    from .agents import opencode

    saved = user_settings() if saved is None else saved
    agent = coding_agent(saved)
    if agent == "claude":
        return "anthropic"  # (Claude Code takes Anthropic's keys only)
    if agent == "codex":
        return "openai"  # (Codex takes OpenAI's keys only)
    name = "AUTOPILOT_OPENCODE_PROVIDER"
    provider = (saved.get(name) or os.environ.get(name) or "").strip().lower()
    return provider if provider in SETUP_PROVIDERS else opencode.DEFAULT_PROVIDER


def llm_keys(provider):
    """The environment variables the provider's key may be in."""
    from .agents import opencode

    return opencode.PROVIDER_KEYS.get(provider) or (provider.upper().replace("-", "_") + "_API_KEY",)


def masked(value):
    value = (value or "").strip()
    return f"••••{value[-4:]}" if len(value) >= 8 else None


SETUP_AGENTS = ("opencode", "claude", "codex")
SETUP_PROVIDERS = ("anthropic", "openai", "opencode", "openrouter", "deepseek", "google")


def _env_with(path, values):
    """Return the original bytes and the env text with the requested keys replaced."""
    try:
        with open(path, "rb") as f:
            previous = f.read()
    except FileNotFoundError:
        previous = None
    lines = previous.decode("utf-8").splitlines() if previous else []
    kept = [line for line in lines if not ((m := _ENV_LINE.match(line)) and m.group(1) in values)]
    return previous, "".join(f"{line}\n" for line in kept + [f"{k}={v}" for k, v in values.items()])


def _merge_jev(prefs, patch, path):
    if not isinstance(patch, dict):
        raise _jev_error(path, "jev", "must be a JSON object")
    old = prefs.get("jev")
    old = old if isinstance(old, dict) else {}
    merged = {**old, **patch}
    if merged.get("api_key") == "":
        merged["api_key"] = old.get("api_key")
    settings = _validate_jev(merged, path)
    return {key: settings.get(key, value) for key, value in merged.items()}


def state(link=None):
    """The local account frame, with any configured keys masked."""
    from . import run_choice

    saved = user_settings()
    agent, provider = coding_agent(saved), llm_provider(saved)
    names = (*llm_keys(provider), "CODEX_API_KEY") if agent == "codex" else llm_keys(provider)
    llm_key = next((value for name in names if (value := saved.get(name) or os.environ.get(name))), None)
    raw_jev = preferences().get("jev")
    jev = dict(provider="", base_url="", model="")
    if isinstance(raw_jev, dict):
        jev.update({key: raw_jev[key] for key in ("provider", "base_url", "model", "timeout") if key in raw_jev})
    try:
        settings = jev_settings()
    except JevConfigError as error:
        jev.update(configured=False, api_key=None, error=str(error))
    else:
        jev.update({k: settings[k] for k in ("provider", "base_url", "model", "timeout")})
        jev.update(configured=True, api_key=masked(settings["api_key"]), error="")
    return {"type": "account", "mode": "own_keys" if jev["configured"] else "none",
            "coding_agent": agent, "llm_provider": provider,
            "keys": {"decision": jev["api_key"], "llm": masked(llm_key)},
            "jev": jev, "run_choices": run_choice.frame()}


def send_state(link):
    try:
        link.send(state(link))
    except Exception:
        pass  # The editor may have disconnected.


def save_setup(frame):
    """Save the editor's onboarding choices. Returns (ok, error)."""
    if "share" in frame:
        return False, "save_setup does not accept share"
    agent = str(frame.get("coding_agent") or "opencode").strip().lower()
    if agent not in SETUP_AGENTS:
        return False, "unknown coding agent"
    provider = {"claude": "anthropic", "codex": "openai"}.get(agent)
    if provider is None:
        provider = str(frame.get("llm_provider") or "anthropic").strip().lower()
        if provider not in SETUP_PROVIDERS:
            return False, "unknown LLM provider"
    env = {"AUTOPILOT_AGENT": agent, "AUTOPILOT_OPENCODE_PROVIDER": provider}
    keys = frame.get("keys", {})
    if not isinstance(keys, dict):
        return False, "keys must be an object"
    value = keys.get("llm", "")
    if not isinstance(value, str) or _KEY_CHARS.search(value):
        return False, f"{llm_keys(provider)[0]} must be a key without whitespace, quotes or #"
    if value:
        env[llm_keys(provider)[0]] = value

    path = _preferences_path()
    try:
        with memory.locked(os.path.dirname(path), "saving the settings", name=SETTINGS_LOCK, wait=5):
            prefs = _read_preferences(path, allow_missing=True)
            jev = _merge_jev(prefs, frame.get("jev"), path)
            prefs.update(version=1, onboarded=True, jev=jev)
            env_path = _user_env_path()
            previous, updated = _env_with(env_path, env)
            memory.write_atomic(env_path, updated)
            try:
                memory.write_atomic(path, json.dumps(prefs, indent=1))
            except OSError as error:
                try:
                    if previous is None:
                        os.remove(env_path)
                    else:
                        memory.write_atomic(env_path, previous)
                except OSError as rollback_error:
                    return False, f"{error}. Could not restore {env_path}: {rollback_error}"
                raise
    except (JevConfigError, OSError, UnicodeError) as e:
        return False, str(e)
    return True, None


def save_preferences(link, frame):
    """Save the local run choice and any changes to the decision provider. Returns (ok, error)."""
    from . import run_choice

    if "share" in frame:
        return False, "save_preferences does not accept share"
    if "run_choice" not in frame and "jev" not in frame:
        return False, "save_preferences requires run_choice or jev"
    path = _preferences_path()
    try:
        with memory.locked(os.path.dirname(path), "saving the preferences", name=SETTINGS_LOCK, wait=5):
            prefs = _read_preferences(path, allow_missing=True)
            if "run_choice" in frame:
                chosen, why = run_choice.to_save(frame["run_choice"])
                if why:
                    return False, f"run_choice: {why}"
                prefs["run_choice"] = chosen
            if "jev" in frame:
                prefs["jev"] = _merge_jev(prefs, frame["jev"], path)
            memory.write_atomic(path, json.dumps(prefs, indent=1))
    except (JevConfigError, OSError) as e:
        return False, str(e)
    return True, None


def handle(link, frame):
    """Handle local account and settings frames from the editor."""
    kind = frame.get("type")
    if kind == "account":
        send_state(link)
    elif kind in ("save_setup", "save_preferences"):
        if getattr(link, "loopback", None) is not True:
            ok, why = False, "the setup is saved only for an editor on this computer"
        elif kind == "save_preferences":
            ok, why = save_preferences(link, frame)
        else:
            ok, why = save_setup(frame)
        try:
            reply = "setup_saved" if kind == "save_setup" else "preferences_saved"
            link.send({"type": reply, "ok": ok, **({"message": why} if why else {})})
        except Exception:
            pass
        send_state(link)
    else:
        return False
    return True
