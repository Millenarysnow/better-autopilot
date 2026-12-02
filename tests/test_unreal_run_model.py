"""The Unreal plugin's run box model dropdown: the account frame's run_choices read, the pick sent with the run and
saved (for this project in the editor's per-project settings, and for the machine through save_preferences), and the
order (the run box's pick > serve's --model > a remembered pick). The plugin is C++, built separately: these read its
source as text. They are tripwires for the pinned lines, not runs of the plugin (a reformat fails them; a bug beside a
pinned line passes). Its automation tests (PlaytestRunChoicesTests.cpp, AutopilotPanelTests.cpp) run in the editor."""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "plugin", "unreal", "Autopilot", "Source")
PLAYTEST = os.path.join(SOURCE, "AutopilotPlaytest")
EDITOR = os.path.join(SOURCE, "AutopilotPlaytestEditor", "Private")


def _read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def _body(source, start, end="\n\t}\n"):
    """The text of `source` from `start` to the first `end` after it."""
    text = source[source.index(start):]
    return text[:text.index(end)]


def _folded(text):
    return re.sub(r"\s+", " ", text)


def test_the_account_frame_s_run_choices_are_read():
    source = _read(PLAYTEST, "Private", "PlaytestAccount.cpp")
    parse = _body(source, "bool ParseAccount(")
    assert 'TEXT("run_choices")' in parse and "ParseRunChoices(" in parse
    # (through Aura with no list, the one item is Autopilot's own: its pair asks Aura for no model)
    assert 'Account.Mode == TEXT("aura")' in parse
    choices = _body(source, "bool ParseRunChoices(")
    for field in ("agents", "models", "chosen", "command_line", "id", "label", "own", "playable", "reason"):
        assert f'TEXT("{field}")' in choices, field
    assert "MaxRunModels" in choices  # (a list is cut, never read whole)


def test_the_run_box_starts_on_the_run_box_s_pick_then_the_model_flag_then_this_project_s_pick():
    source = _read(PLAYTEST, "Private", "PlaytestAccount.cpp")
    start = _folded(_body(source, "int32 StartRunModel("))
    # (this project's pick counts unless serve's --model set where the run box starts, and it wasn't picked here since)
    assert "if (Project.IsSet() && (bPickedHere || !Choices.bCommandLine))" in start
    assert start.index("FindRunModel(Choices, Project)") < start.index("FindRunModel(Choices, Choices.Chosen)")
    assert "bOutProjectMissing = true;" in start


def test_the_pick_goes_with_the_run_and_is_saved_for_the_machine():
    source = _read(PLAYTEST, "Private", "PlaytestAccount.cpp")
    add = _body(source, "void AddRunPick(")
    assert 'SetStringField(TEXT("agent"), Item.Agent)' in add and 'SetStringField(TEXT("model"), Item.Model)' in add
    assert 'SetBoolField(TEXT("own"), Item.bOwn)' in add and "Choices.bAuraList || Item.bOwn" in add
    save = _body(source, "TSharedRef<FJsonObject> SaveRunChoiceFrame(")
    assert 'TEXT("save_preferences")' in save and 'TEXT("run_choice")' in save and "AddRunPick(" in save
    subsystem = _read(PLAYTEST, "Private", "PlaytestSubsystem.cpp")
    assert "Send(PlaytestAccount::SaveRunChoiceFrame(Choices, Item));" in subsystem
    # (a save the agent service refused is said, not dropped: a remote agent service saves nothing)
    said = _body(subsystem, 'else if (Type == TEXT("preferences_saved"))')
    assert "Status(" in said


def test_this_project_s_pick_is_kept_with_the_time_limit():
    settings = _read(PLAYTEST, "Public", "PlaytestSettings.h")
    assert "UCLASS(config = EditorPerProjectUserSettings" in settings
    for name in ("RunPickAura", "RunPickOwnKeys"):
        assert re.search(r"UPROPERTY\(config\)\s+FPlaytestRunPickSetting " + name + ";", settings), name


def test_the_composer_has_the_model_dropdown_and_run_sends_its_pick():
    panel = _read(EDITOR, "SPlaytestPanel.cpp")
    composer = _body(panel, "TSharedRef<SWidget> SPlaytestPanel::MakeComposer()", "TSharedRef<SWidget> Composer =")
    assert composer.index("MakeRunModel()") < composer.index('"ComposerTimeLimit"')
    run = _body(panel, "FReply SPlaytestPanel::OnRun()", "\n}\n")
    assert run.index("FAutopilotSession::RunFrame(") < run.index("PlaytestAccount::AddRunPick(Frame,") \
        < run.index("FAutopilotSession::Get().StartRun(")
    assert "isn't offered now: this run plays" in run
    pick = _body(panel, "void SPlaytestPanel::PickRunModel(", "\n}\n")
    assert "Settings->SaveConfig();" in pick and "SaveRunChoice(" in pick
    dropdown = _body(panel, "TSharedRef<SWidget> SPlaytestPanel::MakeRunModel()", "\n}\n")
    assert "ESelectInfo::Direct" in dropdown  # (the box set from code saves nothing)
    assert "bPlayable" in dropdown and "Reason" in dropdown  # (a model Aura's list greys: said, not picked)
    # (Run again keeps the run's own pair: it copies the run's frame)
    assert "Frame->Values = Run->Frame->Values;" in _body(panel, "FReply SPlaytestPanel::OnRunAgain(", "\n}\n")
