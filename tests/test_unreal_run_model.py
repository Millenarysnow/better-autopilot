"""The Unreal plugin's run box model dropdown: the account frame's run_choices read, the pick sent with the run and
kept for this project only (the editor's per-project settings; never the agent service's pair for the computer),
and the order (the run box's pick > serve's --model > a remembered pick). The plugin is C++, built separately: these
read its source as text. They are tripwires for the pinned lines, not runs of the plugin (a reformat fails them; a
bug beside a pinned line passes). Its automation tests (PlaytestRunChoicesTests.cpp, AutopilotPanelTests.cpp) run in
the editor."""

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
    choices = _body(source, "bool ParseRunChoices(")
    for field in ("agents", "models", "chosen", "command_line", "id", "label", "playable", "reason"):
        assert f'TEXT("{field}")' in choices, field
    assert 'Item.bPlayable = BoolOf(Model, TEXT("playable"), true)' in choices
    assert 'Item.Reason = StringOf(Model, TEXT("reason"))' in choices
    assert "MaxRunModels" in choices  # (a list is cut, never read whole)


def test_the_run_box_starts_on_the_run_box_s_pick_then_the_model_flag_then_this_project_s_pick():
    source = _read(PLAYTEST, "Private", "PlaytestAccount.cpp")
    start = _folded(_body(source, "int32 StartRunModel("))
    # (this project's pick counts unless serve's --model set where the run box starts, and it wasn't picked here since)
    assert "if (Project.IsSet() && (bPickedHere || !Choices.bCommandLine))" in start
    assert start.index("FindRunModel(Choices, Project)") < start.index("FindRunModel(Choices, Choices.Chosen)")
    assert "bOutProjectMissing = true;" in start


def test_the_pick_goes_with_the_run_and_is_never_saved_for_the_computer():
    """Per project only: a pick never becomes the agent service's pair for the computer, so the other
    plugins' runs play as before. No save_preferences anywhere in the Unreal plugin, nor its answer."""
    source = _read(PLAYTEST, "Private", "PlaytestAccount.cpp")
    add = _body(source, "void AddRunPick(")
    assert 'SetStringField(TEXT("agent"), Item.Agent)' in add and 'SetStringField(TEXT("model"), Item.Model)' in add
    assert 'SetBoolField(TEXT("own")' not in add
    for folder, _dirs, files in os.walk(SOURCE):
        for name in files:
            text = _read(folder, name)
            for word in ("save_preferences", "SaveRunChoice", "preferences_saved", "remembered for this computer",
                         "not remembered for this computer"):
                assert word not in text, (name, word)


def test_this_project_s_pick_is_kept_with_the_time_limit():
    settings = _read(PLAYTEST, "Public", "PlaytestSettings.h")
    assert "UCLASS(config = EditorPerProjectUserSettings" in settings
    assert re.search(r"UPROPERTY\(config\)\s+FPlaytestRunPickSetting RunPickOwnKeys;", settings)
    assert "RunPickAura" not in settings


def test_the_composer_has_the_model_dropdown_and_run_sends_its_pick():
    panel = _read(EDITOR, "SPlaytestPanel.cpp")
    composer = _body(panel, "TSharedRef<SWidget> SPlaytestPanel::MakeComposer()", "TSharedRef<SWidget> Composer =")
    assert composer.index("MakeRunModel()") < composer.index('"ComposerTimeLimit"')
    # (Run's frame is built where the editor test reaches it, RunStartFrame; OnRun sends it and says its line)
    start = _body(panel, "TSharedRef<FJsonObject> SPlaytestPanel::RunStartFrame(", "\n}\n")
    assert start.index("FAutopilotSession::RunFrame(") < start.index("PlaytestAccount::AddRunPick(Frame,")
    assert "isn't offered now: this run plays" in start
    run = _body(panel, "FReply SPlaytestPanel::OnRun()", "\n}\n")
    assert run.index("RunStartFrame(PromptText(), Prompt, Said)") < run.index("FAutopilotSession::Get().Say(Said)") \
        < run.index("FAutopilotSession::Get().StartRun(")
    assert "AddRunPick" not in run and "FAutopilotSession::RunFrame(" not in run  # (one place builds the frame)
    pick = _body(panel, "void SPlaytestPanel::PickRunModel(", "\n}\n")
    assert "Settings->SaveConfig();" in pick and "Bridge" not in pick  # (this project's settings, nothing sent)
    # (the dropdown hands a selection to OnRunModelSelected, which the editor test calls as a click would, and says
    # the words it returns: the handler itself never writes the status line, so the test leaves the live one alone)
    dropdown = _folded(_body(panel, "TSharedRef<SWidget> SPlaytestPanel::MakeRunModel()", "\n}\n"))
    assert "OnSelectionChanged_Lambda([this](TSharedPtr<FPlaytestRunModel> Item, ESelectInfo::Type How) " \
           "{ const FString Said = OnRunModelSelected(Item, How); if (!Said.IsEmpty()) " \
           "{ FAutopilotSession::Get().Say(Said); } })" in dropdown
    selected = _body(panel, "FString SPlaytestPanel::OnRunModelSelected(", "\n}\n")
    assert "Say(" not in selected
    assert "ESelectInfo::Direct" in selected  # (the box set from code saves nothing)
    assert selected.index("bPlayable") < selected.index("PickRunModel(*Item)")  # (a greyed model: said, not picked)
    # (Run again keeps the run's own pair: it copies the run's frame)
    assert "Frame->Values = Run->Frame->Values;" in _body(panel, "FReply SPlaytestPanel::OnRunAgain(", "\n}\n")


def test_a_kept_autopilot_s_own_pick_is_the_own_entry_whatever_its_id_now():
    """The agent service reads a kept own pair as Autopilot's own whatever its model id (run_choice.is_own): the
    plugin matches it the same way, so a changed AUTOPILOT_MODEL doesn't make the kept pick read as not offered."""
    find = _folded(_body(_read(PLAYTEST, "Private", "PlaytestAccount.cpp"), "int32 FindRunModel("))
    assert "Item.bPlayable && Item.Model == Pick.Model && Item.Agents.Contains(Pick.Agent)" in find
    assert "bOwn" not in find
    tests = _read(PLAYTEST, "Private", "PlaytestRunChoicesTests.cpp")
    assert 'TestFalse(TEXT("no legacy choice flag"), Start->HasField(TEXT("own")))' in tests


def test_picking_the_entry_shown_counts_as_a_pick():
    """The entry shown is selected as the dropdown opens: choosing it again keeps it for this project (a missing
    project pick stops being said at every Run) and makes it this tab's pick (over serve's --model)."""
    dropdown = _folded(_body(_read(EDITOR, "SPlaytestPanel.cpp"), "TSharedRef<SWidget> SPlaytestPanel::MakeRunModel()",
                             "\n}\n"))
    assert ".ReselectionTriggersOnSelectionChanged(true)" in dropdown


def test_the_shown_account_is_not_copied_per_paint():
    """The dropdown reads the shown account several times per paint and it holds up to MaxRunModels entries."""
    panel = _read(EDITOR, "SPlaytestPanel.cpp")
    assert "const FPlaytestAccount& SPlaytestPanel::ShownAccount() const" in panel
    assert "const FPlaytestAccount& ShownAccount() const;" in _read(EDITOR, "SPlaytestPanel.h")
    shown = _body(panel, "bool SPlaytestPanel::ShownRunModel(", "\n}\n")
    assert "const FPlaytestAccount& Account = ShownAccount();" in shown


def test_the_editor_test_checks_what_a_pick_sends_and_what_run_starts_with():
    """That a pick sends nothing, and Run's frame, as the editor test drives them (it can't press Run: that starts a
    run on the agent service the editor is connected to)."""
    source = _read(EDITOR, "AutopilotPanelTests.cpp")
    start = source.index("bool FAutopilotRunModelTest::RunTest(")
    body = _folded(source[start:source.index("// The activity feed", start)])
    assert "OnRunModelSelected(" in body and "ESelectInfo::OnMouseClick" in body and "ESelectInfo::Direct" in body
    assert 'Settings->RunPickOwnKeys.Model' in body
    assert "RunStartFrame(" in body
    # (no subsystem is needed: a pick sends nothing, which the whole-source check above proves)
    assert "TestSent" not in body and "FAutopilotRunModelTest" not in _read(PLAYTEST, "Public", "PlaytestSubsystem.h")
