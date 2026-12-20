from unittest.mock import patch

import pytest
import customtkinter as ctk

from src.models.group import Group
from src.views.settings_view import SettingsView


@pytest.fixture(scope="module")
def ctk_root():
    app = ctk.CTk()
    app.withdraw()
    yield app
    app.destroy()


def _view(ctk_root, groups):
    saved = []
    view = SettingsView(ctk_root, groups=groups, on_save=lambda values, _problems: saved.append(values))
    return view, saved


def test_shows_each_groups_current_settings(ctk_root):
    group = Group(name="Capstone", group_id="G1", is_course=True, course_code="D424",
                  has_tasks=True, task_count=5, has_objective_assessment=True)
    view, _ = _view(ctk_root, [group])
    try:
        card = view.cards[0]
        assert card.course_code_entry.get() == "D424"
        assert card.task_count_entry.get() == "5"
        assert card.has_oa_var.get() == "on"
    finally:
        view.destroy()


def test_saving_returns_settings_by_group_id_with_tasks_and_oa_together(ctk_root):
    view, saved = _view(ctk_root, [Group(name="D424", group_id="G1", is_course=True, course_code="D424")])
    try:
        card = view.cards[0]
        card.has_tasks_var.set("on"); card._refresh_enabled()
        card.task_count_entry.insert(0, "4")
        card.has_oa_var.set("on")
        assert view.save() is True
        assert saved == [{"G1": {"is_course": True, "course_code": "D424", "has_tasks": True,
                                 "task_count": 4, "has_objective_assessment": True, "task_emails": {},
                                 "sequential_tasks": True, "oa_email_template_id": "",
                                     "resources": []}}]
    finally:
        view.destroy()


def test_a_course_needs_a_code_and_a_task_count_before_saving(ctk_root):
    view, saved = _view(ctk_root, [Group(name="New Course", group_id="G1", is_course=True, course_code="")])
    try:
        card = view.cards[0]
        card.has_tasks_var.set("on"); card._refresh_enabled()
        card.task_count_entry.insert(0, "lots")
        assert view.save() is False
        assert saved == [{}]
        problems = view.problems_label.cget("text")
        assert "enter the course code" in problems and "how many tasks" in problems
    finally:
        view.destroy()


def test_an_incomplete_course_doesnt_stop_a_finished_one_from_saving(ctk_root):
    finished = Group(name="D424", group_id="G1", is_course=True, course_code="D424", has_tasks=True)
    incomplete = Group(name="C769", group_id="G2", is_course=True, course_code="C769", has_tasks=True)
    calls = []
    view = SettingsView(ctk_root, groups=[finished, incomplete], on_save=lambda *args: calls.append(args))
    try:
        view.cards[0].task_count_entry.insert(0, "5")
        assert view.save() is False
        values, problems = calls[0]
        assert list(values) == ["G1"] and values["G1"]["task_count"] == 5
        assert problems == ["C769: enter how many tasks (a whole number, 1 or more)."]
    finally:
        view.destroy()


def test_unmarking_a_course_disables_its_details_and_saves_it_as_not_a_course(ctk_root):
    view, saved = _view(ctk_root, [Group(name="D424", group_id="G1", is_course=True, course_code="D424", has_tasks=True, task_count=3)])
    try:
        card = view.cards[0]
        card.is_course_var.set("off"); card._refresh_enabled()
        assert card.course_code_entry.cget("state") == "disabled"
        assert view.save() is True
        assert saved[0]["G1"]["is_course"] is False
        assert saved[0]["G1"]["has_tasks"] is False
    finally:
        view.destroy()



# --- Task email rows ---------------------------------------------------------

TEMPLATES = [("T2", "Task 2 tips"), ("T3", "Task 3 tips"), ("OA", "OA prep")]


def _course(task_count, has_oa=False, task_emails=None):
    return Group(name="D424", group_id="G1", is_course=True, course_code="D424", has_tasks=True,
                 task_count=task_count, has_objective_assessment=has_oa, task_emails=task_emails)


def test_tasks_only_course_shows_a_row_per_task_except_the_last(ctk_root):
    view = SettingsView(ctk_root, groups=[_course(4)], on_save=lambda *_: None, templates=TEMPLATES)
    try:
        assert sorted(view.cards[0]._email_widgets) == [1, 2, 3]
    finally:
        view.destroy()


def test_rows_say_which_task_passed_and_what_the_subject_will_be(ctk_root):
    view = SettingsView(ctk_root, groups=[_course(3, has_oa=True)], on_save=lambda *_: None, templates=TEMPLATES)
    try:
        card = view.cards[0]
        assert sorted(card._email_widgets) == [1, 2]
        labels = [w.cget("text") for w in card.emails_frame.winfo_children() if isinstance(w, ctk.CTkLabel)]
        assert "Passed Task 1" in labels and "Subject: Task 2 Support" in labels
    finally:
        view.destroy()


def test_a_saved_template_lands_in_its_row_and_every_dropdown(ctk_root):
    templates = list(TEMPLATES)

    def save_template(template_id, name, body):
        templates.append(("NEW", name))
        return "NEW"

    saved = []
    view = SettingsView(
        ctk_root, groups=[_course(3)], on_save=lambda values, _problems: saved.append(values),
        load_templates=lambda: templates, save_template=save_template,
    )
    try:
        view._template_saved(view.cards[0], 2, None, "Fresh email", "<p>Hi</p>")
        assert view.cards[0]._email_widgets[2].get() == "Fresh email"
        view.save()
        assert saved[0]["G1"]["task_emails"]["2"]["template_id"] == "NEW"
    finally:
        view.destroy()


def test_the_top_of_settings_explains_the_task_email_greeting(ctk_root):
    view = SettingsView(ctk_root, groups=[], on_save=lambda *_: None)
    try:
        assert "No need to set up a 'Hello, <<name>>'" in view.greeting_note.cget("text")
    finally:
        view.destroy()


def test_default_signature_shows_and_saves_and_none_clears_it(ctk_root):
    chosen = []
    view = SettingsView(
        ctk_root, groups=[], on_save=lambda *_: None, signature_names=["Mine", "Other"],
        default_signature="Mine", on_save_signature=chosen.append,
    )
    try:
        assert view.signature_dropdown.get() == "Mine"
        view.save()
        view.signature_dropdown.set("(none)")
        view.save()
        assert chosen == ["Mine", ""]
    finally:
        view.destroy()


def test_saved_choices_show_and_save_as_template_ids_with_default_subject(ctk_root):
    saved = []
    group = _course(3, task_emails={"1": {"template_id": "T2", "subject": "On to Task 2"}})
    view = SettingsView(ctk_root, groups=[group], on_save=lambda values, _problems: saved.append(values), templates=TEMPLATES)
    try:
        card = view.cards[0]
        assert card._email_widgets[1].get() == "Task 2 tips"
        card._email_widgets[2].set("Task 3 tips")
        assert view.save() is True
        emails = saved[0]["G1"]["task_emails"]
        assert emails["1"] == {"template_id": "T2", "subject": "On to Task 2"}
        assert emails["2"] == {"template_id": "T3", "subject": "Nice work on {{last_passed_task}}!"}
    finally:
        view.destroy()


def test_changing_the_task_count_rebuilds_rows_and_keeps_what_was_chosen(ctk_root):
    view = SettingsView(ctk_root, groups=[_course(3)], on_save=lambda *_: None, templates=TEMPLATES)
    try:
        card = view.cards[0]
        card._email_widgets[1].set("Task 2 tips")
        card.task_count_entry.delete(0, "end"); card.task_count_entry.insert(0, "5")
        card._rebuild_email_rows()
        assert sorted(card._email_widgets) == [1, 2, 3, 4]
        assert card._email_widgets[1].get() == "Task 2 tips"
    finally:
        view.destroy()


def test_the_direct_saves_box_shows_the_setting_and_saves_it(ctk_root):
    chosen = []
    view = SettingsView(
        ctk_root, groups=[], on_save=lambda *_: None, use_direct_saves=True, on_save_direct_saves=chosen.append,
    )
    try:
        assert view.direct_saves_var.get() == "on"
        view.save()
        view.direct_saves_var.set("off")
        view.save()
        assert chosen == [True, False]
    finally:
        view.destroy()


def test_an_any_order_course_shows_task_support_rows_and_saves_the_choice(ctk_root):
    saved = []
    course = Group(name="D370", is_course=True, course_code="D370", has_tasks=True, task_count=3)
    view = SettingsView(ctk_root, groups=[course], on_save=lambda values, _problems: saved.append(values))
    try:
        card = view.cards[0]
        assert card.sequential_var.get() == "on"
        assert sorted(card._email_widgets) == [1, 2]

        card.sequential_var.set("off")
        card._refresh_enabled()
        assert sorted(card._email_widgets) == [1, 2, 3]

        view.save()
        assert saved[0][course.id]["sequential_tasks"] is False
    finally:
        view.destroy()


def test_a_course_with_an_oa_has_an_oa_passed_email_row_that_saves_by_template_id(ctk_root):
    from src.views.settings_view import OA_ROW

    group = Group(name="D424", group_id="G1", is_course=True, course_code="D424", has_objective_assessment=True)
    view = SettingsView(ctk_root, groups=[group], on_save=lambda *_: None, templates=[("T1", "OA congrats")])
    try:
        card = view.cards[0]
        assert card._oa_widget is not None and card._oa_widget.get() == "(no email)"
        card.choose_template(OA_ROW, "T1")
        assert card._oa_widget.get() == "OA congrats"
        assert card.read()["oa_email_template_id"] == "T1"
        card.has_oa_var.set("off"); card._refresh_enabled()
        assert card._oa_widget is None  # no OA, no row; the choice is kept
        assert card.read()["oa_email_template_id"] == "T1"
    finally:
        view.destroy()


def test_picking_a_different_task_email_asks_and_no_keeps_the_old_one(ctk_root):
    group = _course(3, task_emails={"1": {"template_id": "T2", "subject": "On to Task 2"}})
    view = SettingsView(ctk_root, groups=[group], on_save=lambda *_: None, templates=TEMPLATES)
    try:
        dropdown = view.cards[0]._email_widgets[1]
        with patch("src.views.email_change_confirm.messagebox.askyesno", return_value=False) as ask:
            dropdown._dropdown_callback("Task 3 tips")  # what a professor's pick does
        assert "From: Task 2 tips" in ask.call_args[0][1] and "To: Task 3 tips" in ask.call_args[0][1]
        assert dropdown.get() == "Task 2 tips"

        with patch("src.views.email_change_confirm.messagebox.askyesno", return_value=True):
            dropdown._dropdown_callback("Task 3 tips")
        assert dropdown.get() == "Task 3 tips"

        with patch("src.views.email_change_confirm.messagebox.askyesno") as ask:
            dropdown._dropdown_callback("Task 3 tips")  # same email again: nothing to ask
        ask.assert_not_called()
    finally:
        view.destroy()


def test_picking_a_different_oa_email_asks_first(ctk_root):
    group = Group(name="D424", group_id="G1", is_course=True, course_code="D424", has_objective_assessment=True)
    view = SettingsView(ctk_root, groups=[group], on_save=lambda *_: None, templates=[("T1", "OA congrats")])
    try:
        dropdown = view.cards[0]._oa_widget
        with patch("src.views.email_change_confirm.messagebox.askyesno", return_value=False) as ask:
            dropdown._dropdown_callback("OA congrats")
        assert "D424 - OA passed email" in ask.call_args[0][1]
        assert view.cards[0].read()["oa_email_template_id"] == ""
    finally:
        view.destroy()


def test_a_course_can_have_no_resources_or_many_each_with_an_internal_id(ctk_root):
    saved = []
    view = SettingsView(ctk_root, groups=[_course(3)], on_save=lambda values, _problems: saved.append(values))
    try:
        card = view.cards[0]
        assert card.read()["resources"] == []
        first, second = card.add_resource_row(), card.add_resource_row()
        first["title"].insert(0, "Task 3 Guide"); first["url"].insert(0, "https://example.test/t3")
        second["title"].insert(0, "Checklist"); second["url"].insert(0, "https://example.test/list")
        view.save()
        resources = saved[0]["G1"]["resources"]
        assert [r["title"] for r in resources] == ["Task 3 Guide", "Checklist"]
        assert resources[0]["id"] == first["id"] and resources[0]["id"] != resources[1]["id"]

        card._remove_resource_row(second)
        assert [r["title"] for r in card.read()["resources"]] == ["Task 3 Guide"]
    finally:
        view.destroy()


def test_a_resource_with_no_real_url_is_listed_and_that_course_isnt_saved(ctk_root):
    saved, listed = [], []
    view = SettingsView(
        ctk_root, groups=[_course(3)],
        on_save=lambda values, problems: (saved.append(values), listed.extend(problems)),
    )
    try:
        row = view.cards[0].add_resource_row()
        row["title"].insert(0, "Guide"); row["url"].insert(0, "example.test")
        view.save()
        assert "G1" not in saved[0]
        assert any("needs a full URL" in p for p in listed)
    finally:
        view.destroy()


def test_saved_resources_show_again_and_hide_when_not_a_course(ctk_root):
    guide = {"id": "a1b2c3d4e5", "title": "Guide", "url": "https://example.test"}
    group = _course(3)
    group.resources = [guide]
    view = SettingsView(ctk_root, groups=[group], on_save=lambda *_: None)
    try:
        card = view.cards[0]
        assert card.read()["resources"] == [guide]
        card.is_course_var.set("off"); card._refresh_enabled()
        assert not card.resources_frame.winfo_ismapped() and card.resources_frame.grid_info() == {}
    finally:
        view.destroy()


def test_no_gap_above_add_resource_when_a_course_has_none(ctk_root):
    """An empty CTkFrame is 200 px tall; it left a big gap between the task
    emails and Add Resource (developer, 2026-12-20)."""
    view = SettingsView(ctk_root, groups=[_course(3)], on_save=lambda *_: None)
    view.pack(fill="both", expand=True)
    try:
        card = view.cards[0]
        ctk_root.update()
        assert not card.resource_rows_frame.winfo_ismapped()
        heading_to_button = card.add_resource_button.winfo_y()
        assert heading_to_button < 60

        row = card.add_resource_row()
        ctk_root.update()
        assert card.resource_rows_frame.winfo_ismapped()
        assert card.resource_rows_frame.winfo_y() < card.add_resource_button.winfo_y()  # rows sit above the button

        card._remove_resource_row(row)
        ctk_root.update()
        assert not card.resource_rows_frame.winfo_ismapped()
    finally:
        view.destroy()


def _course_with_rows(template_id="T1"):
    return Group(
        name="D424", group_id="G1", is_course=True, course_code="D424", has_tasks=True, task_count=3,
        task_emails={"1": {"template_id": template_id, "subject": "x"}},
    )


def test_every_email_row_has_new_edit_and_delete(ctk_root):
    group = _course_with_rows()
    group.has_objective_assessment = True
    view = SettingsView(ctk_root, groups=[group], on_save=lambda *_: None, templates=[("T1", "Task 1 email")],
                        delete_template=lambda _id: True)
    try:
        buttons = [w.cget("text") for w in view.cards[0].emails_frame.winfo_children() if isinstance(w, ctk.CTkButton)]
        oa_buttons = [
            w.cget("text") for f in view.cards[0].emails_frame.winfo_children() if isinstance(f, ctk.CTkFrame)
            for w in f.winfo_children() if isinstance(w, ctk.CTkButton)
        ]
        assert buttons.count("❌ Delete") == 2  # Passed Task 1 and 2
        assert "❌ Delete" in oa_buttons and "➕ New" in oa_buttons and "✏️ Edit" in oa_buttons
    finally:
        view.destroy()


def test_delete_asks_names_other_uses_then_clears_the_rows(ctk_root):
    templates = [("T1", "Task 1 email")]
    deleted = []

    def delete(template_id):
        deleted.append(template_id)
        templates.clear()
        return True

    class _Template:
        id, name = "T1", "Task 1 email"

    view = SettingsView(
        ctk_root, groups=[_course_with_rows()], on_save=lambda *_: None, load_templates=lambda: list(templates),
        get_template=lambda _id: _Template(), delete_template=delete,
        find_template_uses=lambda _id: ["Action: D424 Welcome"],
    )
    try:
        card = view.cards[0]
        assert card._email_widgets[1].get() == "Task 1 email"
        with patch("src.views.email_change_confirm.messagebox.askyesno", return_value=True) as ask:
            card._delete_chosen(1)
        message = ask.call_args[0][1]
        assert "• Action: D424 Welcome" in message and "'Task 1 email'" in message
        assert deleted == ["T1"]
        assert view.cards[0]._email_widgets[1].get() == "(no email)"
    finally:
        view.destroy()


def test_delete_with_no_other_uses_doesnt_mention_them_and_no_keeps_it(ctk_root):
    deleted = []

    class _Template:
        id, name = "T1", "Task 1 email"

    view = SettingsView(
        ctk_root, groups=[_course_with_rows()], on_save=lambda *_: None, templates=[("T1", "Task 1 email")],
        get_template=lambda _id: _Template(), delete_template=deleted.append, find_template_uses=lambda _id: [],
    )
    try:
        with patch("src.views.email_change_confirm.messagebox.askyesno", return_value=False) as ask:
            view.cards[0]._delete_chosen(1)
        assert "Other Actions" not in ask.call_args[0][1]
        assert deleted == []
    finally:
        view.destroy()


def test_same_named_emails_have_different_labels_in_settings(ctk_root):
    view = SettingsView(
        ctk_root, groups=[_course_with_rows("bbbb2")], on_save=lambda *_: None,
        templates=[("aaaa1", "Welcome"), ("bbbb2", "Welcome")],
    )
    try:
        card = view.cards[0]
        assert card._email_widgets[1].get() == "Welcome (bbbb)"
        assert card.read()["task_emails"]["1"]["template_id"] == "bbbb2"
    finally:
        view.destroy()


def test_empty_resource_boxes_say_what_goes_in_them(ctk_root):
    """New rows were two blank boxes nobody could tell apart (developer, 2026-12-20)."""
    view = SettingsView(ctk_root, groups=[_course(3)], on_save=lambda *_: None)
    try:
        card = view.cards[0]
        row = card.add_resource_row()
        assert row["title"]._entry.get() == "Enter Title of Resource"  # the hint on screen
        assert row["url"]._entry.get() == "Enter URL of Resource"
        assert row["title"].get() == "" and card.read()["resources"] == []  # hints are never saved

        saved = card.add_resource_row({"id": "abc123", "title": "Guide", "url": "http://example.test"})
        assert (saved["title"].get(), saved["url"].get()) == ("Guide", "http://example.test")
    finally:
        view.destroy()
