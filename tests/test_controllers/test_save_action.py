from unittest.mock import MagicMock
import pytest
from src.controllers.app_controller import AppController
from src.services.action_repository import ActionRepository
from src.services.group_repository import GroupRepository
from src.models.action import Action
from src.models.group import Group


def _controller_on(tmp_path, groups, actions):
    """An AppController over real JSON repositories in a temp folder, so the
    saved files are what's checked, not mocks."""
    group_repo = GroupRepository(tmp_path / "groups.json")
    action_repo = ActionRepository(tmp_path / "actions.json")
    group_repo.save_groups(groups)
    for action in actions:
        action_repo.save_action(action)
    controller = AppController.__new__(AppController)
    controller.group_repo = group_repo
    controller.action_repo = action_repo
    controller.groups = group_repo.load_groups()
    controller._reload_scenarios_dict()
    controller.activity_logger = MagicMock()
    controller.nav_panel = None
    return controller, group_repo, action_repo


def test_save_action_refreshes_the_nav_panel_without_a_group_switch():
    controller = AppController.__new__(AppController)
    controller.groups = []
    controller.scenarios_raw = {}

    controller.group_repo = MagicMock()
    controller.group_repo.load_groups.return_value = []

    controller.action_repo = MagicMock()
    controller.activity_logger = MagicMock()
    controller._reload_scenarios_dict = MagicMock()
    mock_nav_panel = MagicMock()
    controller.nav_panel = mock_nav_panel

    with pytest.MonkeyPatch.context() as m:
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        result = controller.save_action({"id": "123", "name": "Test Action", "group_id": "G1"})

    assert result is True
    controller._reload_scenarios_dict.assert_called_once()
    # The refresh-only path, not _on_group_selected — that one also fires
    # the controller's group-switch callback, which wrongly triggered the
    # "unsaved changes" confirmation dialog after every successful save.
    mock_nav_panel.refresh_data.assert_called_once_with(controller.groups, controller.scenarios_raw)
    mock_nav_panel._on_group_selected.assert_not_called()


def test_saving_puts_the_action_in_its_group_by_id(tmp_path):
    group = Group(name="D424", group_id="G1")
    controller, group_repo, _ = _controller_on(tmp_path, [group], [])

    with pytest.MonkeyPatch.context() as m:
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        assert controller.save_action({"id": "a-1", "name": "Welcome", "group_id": "G1"})

    assert group_repo.load_groups()[0].scenarios == ["a-1"]
    assert controller.action_repo.load_actions()[0].group_id == "G1"


def test_renaming_an_action_in_the_editor_keeps_its_place_in_the_group(tmp_path):
    """Groups list actions by ID, so a rename changes only the action."""
    group = Group(name="D424", group_id="G1", scenarios=["a-0", "a-1", "a-2"])
    actions = [Action(name=n, group_id="G1", action_id=i) for i, n in (("a-0", "First"), ("a-1", "Old Name"), ("a-2", "Last"))]
    controller, group_repo, action_repo = _controller_on(tmp_path, [group], actions)

    with pytest.MonkeyPatch.context() as m:
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        assert controller.save_action({"id": "a-1", "name": "New Name", "group_id": "G1"})

    assert group_repo.load_groups()[0].scenarios == ["a-0", "a-1", "a-2"]
    assert controller.scenarios_raw["a-1"].name == "New Name"
    assert len(action_repo.load_actions()) == 3


def test_moving_an_action_to_another_group_takes_it_off_the_old_list(tmp_path):
    """It used to stay listed in both groups."""
    old = Group(name="D424", group_id="G1", scenarios=["a-1"])
    new = Group(name="D502", group_id="G2")
    controller, group_repo, _ = _controller_on(tmp_path, [old, new], [Action(name="X", group_id="G1", action_id="a-1")])

    with pytest.MonkeyPatch.context() as m:
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        assert controller.save_action({"id": "a-1", "name": "X", "group_id": "G2"})

    saved = {g.id: g.scenarios for g in group_repo.load_groups()}
    assert saved == {"G1": [], "G2": ["a-1"]}


def test_two_actions_with_the_same_name_stay_separate(tmp_path):
    """Before, Actions were kept by name, so the second hid the first."""
    group = Group(name="D424", group_id="G1")
    controller, group_repo, action_repo = _controller_on(tmp_path, [group], [])

    with pytest.MonkeyPatch.context() as m:
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        controller.save_action({"id": "a-1", "name": "Reminder", "group_id": "G1"})
        controller.save_action({"id": "a-2", "name": "Reminder", "group_id": "G1"})

    assert set(controller.scenarios_raw) == {"a-1", "a-2"}
    assert group_repo.load_groups()[0].scenarios == ["a-1", "a-2"]


def test_rename_button_saves_the_new_name_to_the_same_action(tmp_path):
    """Regression: the row's Rename button only renamed the action in memory."""
    group = Group(name="D424", group_id="G1", scenarios=["a-1"])
    controller, group_repo, action_repo = _controller_on(
        tmp_path, [group], [Action(name="Old Name", group_id="G1", action_id="a-1")]
    )

    controller.handle_rename_action("a-1", "New Name")

    assert [(a.id, a.name) for a in action_repo.load_actions()] == [("a-1", "New Name")]
    assert group_repo.load_groups()[0].scenarios == ["a-1"]
    controller._reload_scenarios_dict()
    assert controller.scenarios_raw["a-1"].name == "New Name"


def test_group_lists_saved_by_name_convert_to_ids_once(tmp_path):
    """Lists saved before 2026-12-20 hold names. Each becomes its Action's
    ID, preferring the Action in that group when names repeat; a name with
    no Action is dropped."""
    d424 = Group(name="D424", group_id="G1", scenarios=["Welcome", "Gone", "Reminder"])
    d502 = Group(name="D502", group_id="G2", scenarios=["Welcome"])
    actions = [
        Action(name="Welcome", group_id="G2", action_id="w-502"),
        Action(name="Welcome", group_id="G1", action_id="w-424"),
        Action(name="Reminder", group_id="", action_id="r-1"),
    ]
    controller, group_repo, _ = _controller_on(tmp_path, [d424, d502], actions)

    controller._convert_group_action_lists_to_ids()

    saved = {g.id: g.scenarios for g in group_repo.load_groups()}
    assert saved == {"G1": ["w-424", "r-1"], "G2": ["w-502"]}

    # Running it again changes nothing (already IDs).
    controller.group_repo.save_groups = MagicMock()
    controller._convert_group_action_lists_to_ids()
    controller.group_repo.save_groups.assert_not_called()


def test_saving_a_text_with_a_link_warns_and_no_cancels(tmp_path):
    controller, _, action_repo = _controller_on(tmp_path, [Group(name="D424", group_id="G1")], [])
    data = {"id": "a-1", "name": "T", "group_id": "G1", "is_text": True, "text_body": "See www.wgu.edu"}

    with pytest.MonkeyPatch.context() as m:
        ask = MagicMock(return_value=False)
        m.setattr("tkinter.messagebox.askyesno", ask)
        assert controller.save_action(data) is False

    assert "WGU Policy is to not send links in texts" in ask.call_args[0][1]
    assert action_repo.load_actions() == []


def test_saving_a_text_with_a_link_saves_if_the_professor_says_yes(tmp_path):
    controller, _, action_repo = _controller_on(tmp_path, [Group(name="D424", group_id="G1")], [])
    data = {"id": "a-1", "name": "T", "group_id": "G1", "is_text": True, "text_body": "https://example.test"}

    with pytest.MonkeyPatch.context() as m:
        m.setattr("tkinter.messagebox.askyesno", MagicMock(return_value=True))
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        assert controller.save_action(data) is True

    assert [a.id for a in action_repo.load_actions()] == ["a-1"]


def test_a_text_without_a_link_saves_without_asking(tmp_path):
    controller, _, _ = _controller_on(tmp_path, [Group(name="D424", group_id="G1")], [])
    data = {"id": "a-1", "name": "T", "group_id": "G1", "is_text": True, "text_body": "Hi {{student_name}}"}

    with pytest.MonkeyPatch.context() as m:
        ask = MagicMock()
        m.setattr("tkinter.messagebox.askyesno", ask)
        m.setattr("tkinter.messagebox.showinfo", MagicMock())
        assert controller.save_action(data) is True
    ask.assert_not_called()


def test_template_uses_and_delete_template_work_by_id(tmp_path):
    from src.models.email_template import EmailTemplate
    from src.services.template_repository import TemplateRepository

    group = Group(name="D424", group_id="G1", is_course=True, has_tasks=True, task_count=3,
                  task_emails={"1": {"template_id": "T1"}})
    controller, _, _ = _controller_on(
        tmp_path, [group],
        [Action(name="Welcome", template_id="T1", action_id="a-1"), Action(name="Open", template_id="T1", action_id="a-2")],
    )
    controller.template_repo = TemplateRepository(file_path=str(tmp_path / "templates.json"))
    controller.template_repo.save(EmailTemplate(name="Same", body="x", template_id="T1"))
    controller.template_repo.save(EmailTemplate(name="Same", body="y", template_id="T2"))

    assert controller.template_uses("T1", skip_action_id="a-2") == [
        "Action: Welcome", "D424 - Passed Task 1 (Dashboard: Send Task Emails)",
    ]
    assert controller.template_uses("T2") == []

    assert controller.delete_template("T1") is True
    assert [t.id for t in controller.template_repo.load_all()] == ["T2"]  # the same-named one stays
