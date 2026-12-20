import pytest
from unittest.mock import MagicMock, patch
from src.views.scenario_nav_panel import ScenarioNavPanel
from src.models.group import Group
from src.models.action import Action

@pytest.fixture
def mock_nav_panel():
    """Fixture to create a ScenarioNavPanel with mocked UI elements to avoid GUI rendering during tests."""
    with patch("customtkinter.CTkFrame.__init__", return_value=None), \
         patch("src.views.scenario_nav_panel.ScenarioNavPanel._setup_ui"):
        
        # Instantiate panel
        panel = ScenarioNavPanel(master=None, groups=[], scenarios_raw={})
        
        # Mock UI dependencies used in refresh_data
        panel.group_dropdown = MagicMock()
        panel.group_dropdown.get.return_value = "General"
        panel.actions_header_label = MagicMock()
        panel._render_table = MagicMock()
        
        return panel

GENERAL = Group(name="General", group_id="G-GEN")


def _panel_with(panel, groups, actions=()):
    panel.groups = groups
    panel.scenarios_raw = {a.id: a for a in actions}
    panel._set_group_labels()
    return panel


def test_refresh_data_updates_state_and_keeps_the_selected_group_by_id(mock_nav_panel):
    work = Group(name="Work", group_id="G-WORK", scenarios=["A1"])
    actions = {"A1": Action(name="Task1", action_id="A1")}
    mock_nav_panel.group_dropdown.get.return_value = "Work"
    _panel_with(mock_nav_panel, [GENERAL, work])

    mock_nav_panel.refresh_data(groups=[GENERAL, work], scenarios_raw=actions)

    assert mock_nav_panel.groups == [GENERAL, work]
    assert mock_nav_panel.scenarios_raw == actions
    assert mock_nav_panel.group_names == ["General", "Work"]
    mock_nav_panel.group_dropdown.configure.assert_called_once_with(values=["General", "Work"])
    mock_nav_panel.group_dropdown.set.assert_called_once_with("Work")
    mock_nav_panel._render_table.assert_called_once_with("G-WORK")


def test_refresh_data_falls_back_to_general_if_group_deleted(mock_nav_panel):
    # Arrange: Simulate that 'DeletedGroup' was selected before refresh
    mock_nav_panel.group_dropdown.get.return_value = "DeletedGroup"

    mock_nav_panel.refresh_data(groups=[GENERAL], scenarios_raw={})

    mock_nav_panel.group_dropdown.set.assert_called_once_with("General")
    mock_nav_panel.actions_header_label.configure.assert_called_once_with(text="General - Actions")
    mock_nav_panel._render_table.assert_called_once_with("G-GEN")


def test_refresh_active_group_display_does_not_fire_group_selected_callback(mock_nav_panel):
    """A plain post-save/CRUD refresh must not trigger the controller's
    group-switch handling (unsaved-changes confirmation, workspace swap) —
    only an actual user-driven dropdown selection should do that."""
    _panel_with(mock_nav_panel, [GENERAL, Group(name="Work", group_id="G-WORK")])
    mock_nav_panel.on_group_selected = MagicMock()

    mock_nav_panel.refresh_active_group_display("G-WORK")

    mock_nav_panel.actions_header_label.configure.assert_called_once_with(text="Work - Actions")
    mock_nav_panel._render_table.assert_called_once_with("G-WORK")
    mock_nav_panel.on_group_selected.assert_not_called()


def test_on_group_selected_passes_the_groups_id_to_the_controller(mock_nav_panel):
    """A genuine dropdown selection notifies the controller, with the
    group's ID (never its name), so the unsaved-changes guard runs."""
    _panel_with(mock_nav_panel, [GENERAL, Group(name="Work", group_id="G-WORK")])
    mock_nav_panel.on_group_selected = MagicMock()

    mock_nav_panel._on_group_selected("Work")

    mock_nav_panel._render_table.assert_called_once_with("G-WORK")
    mock_nav_panel.on_group_selected.assert_called_once_with("G-WORK")


def test_same_named_groups_get_labels_that_map_to_their_own_ids(mock_nav_panel):
    _panel_with(mock_nav_panel, [GENERAL, Group(name="D424", group_id="aaaa1"), Group(name="D424", group_id="bbbb2")])
    assert mock_nav_panel.group_names == ["General", "D424 (aaaa)", "D424 (bbbb)"]
    mock_nav_panel.group_dropdown.get.return_value = "D424 (bbbb)"
    assert mock_nav_panel.selected_group_id() == "bbbb2"


def test_a_group_lists_its_actions_by_id_and_general_adds_unlisted_ones(mock_nav_panel):
    twin_one = Action(name="Reminder", action_id="A1")
    twin_two = Action(name="Reminder", action_id="A2")  # same name, different Action
    orphan = Action(name="Old", action_id="A3")
    work = Group(name="Work", group_id="G-WORK", scenarios=["A2", "A1"])
    _panel_with(mock_nav_panel, [GENERAL, work], [twin_one, twin_two, orphan])

    assert mock_nav_panel._action_ids_for("G-WORK") == ["A2", "A1"]
    assert mock_nav_panel._action_ids_for("G-GEN") == ["A3"]


def test_group_buttons_send_the_selected_groups_id(mock_nav_panel):
    _panel_with(mock_nav_panel, [GENERAL, Group(name="Work", group_id="G-WORK")])
    mock_nav_panel.group_dropdown.get.return_value = "Work"
    mock_nav_panel.on_rename_group_requested = MagicMock()
    mock_nav_panel.on_delete_group_requested = MagicMock()

    mock_nav_panel._rename_group()
    mock_nav_panel._delete_group()

    mock_nav_panel.on_rename_group_requested.assert_called_once_with("G-WORK")
    mock_nav_panel.on_delete_group_requested.assert_called_once_with("G-WORK")
