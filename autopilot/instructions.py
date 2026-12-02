"""The user's instructions for Autopilot: how to play this game (pitfalls to avoid, the steps for basic things), typed
in the plugins' Settings box "Instructions for Autopilot" and kept as the project's workflows/all.md, which every run's
briefing shows under "How to play this game" (autopilot/workflows.py).

The plugins read and write it through the agent service (an `instructions` frame, autopilot/cli.py), which knows the
project's memory folder (codex.project_of). Autopilot's own agents read it and never write it (autopilot/agents/files.py
and the guards of each agent). Like the rest of the folder, it is kept with Aura for runs through Aura
(autopilot/aura_memory.py).

    LIMIT              the most characters it may hold
    path(folder)       where it is, for the project whose memory folder is folder
    read(folder)       its text ("" when there is none)
    write(folder, t)   replaces it in one step (a reader sees the old text or the new); an empty text removes it.
                       Raises TooLong over LIMIT (the file stays as it was), OSError when it can't be written
"""

import os

from . import memory, workflows

LIMIT = 8000


class TooLong(ValueError):
    """More than LIMIT characters: nothing was written."""

    def __init__(self, length):
        super().__init__(f"{length:,} characters: at most {LIMIT:,} are kept")
        self.length = length


def path(folder):
    return os.path.join(folder, workflows.PROJECT_FOLDER, workflows.ALL)


def read(folder):
    try:
        with open(path(folder), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def write(folder, text):
    text = text.strip()
    if len(text) > LIMIT:
        raise TooLong(len(text))
    if not text:
        try:
            os.remove(path(folder))
        except FileNotFoundError:
            pass
        return
    memory.write_atomic(path(folder), text + "\n")
