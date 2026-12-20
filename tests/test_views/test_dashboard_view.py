from unittest.mock import patch

import customtkinter as ctk
import pytest
from src.views.dashboard_view import DashboardView


class MockController:
    def __init__(self):
        self.welcome_clicked = False
        self.batch_runner_opened = False
        self.ad_hoc_calls = []
        self.signature_provider = None

    def handle_send_welcome_emails(self):
        self.welcome_clicked = True

    def handle_open_batch_runner(self, task_days_text=""):
        self.batch_runner_opened = True
        self.batch_task_days_text = task_days_text

    def handle_send_ad_hoc_email(self, **kwargs):
        self.ad_hoc_calls.append(kwargs)


@pytest.fixture(scope="session")
def ctk_root():
    app = ctk.CTk()
    app.withdraw()
    yield app
    app.destroy()


def test_dashboard_view_has_all_three_sections(ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)

    assert isinstance(view.btn_send_welcome, ctk.CTkButton)
    assert isinstance(view.btn_send_all, ctk.CTkButton)
    assert isinstance(view.btn_run_batch, ctk.CTkButton)
    # The ad-hoc section is inline on the dashboard now, not a modal.
    assert isinstance(view.adhoc_subject, ctk.CTkEntry)
    assert isinstance(view.adhoc_body_text, ctk.CTkTextbox)
    assert isinstance(view.adhoc_note_subject, ctk.CTkEntry)
    assert isinstance(view.adhoc_note_body, ctk.CTkTextbox)
    assert isinstance(view.adhoc_followup_note, ctk.CTkEntry)


def test_send_welcome_button_calls_controller(ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)

    view.btn_send_welcome.invoke()

    assert controller.welcome_clicked is True


def test_run_batch_button_calls_controller(ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)

    view.task_days_entry.insert(0, "3")
    view.btn_run_batch.invoke()

    assert controller.batch_runner_opened is True
    assert controller.batch_task_days_text == "3"


@patch("src.views.dashboard_view.messagebox.showwarning")
def test_send_all_with_empty_subject_is_rejected(mock_showwarning, ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)
    view.adhoc_body_text.insert("0.0", "Some message")

    view.btn_send_all.invoke()

    mock_showwarning.assert_called_once()
    assert controller.ad_hoc_calls == []


@patch("src.views.dashboard_view.messagebox.showwarning")
def test_send_all_with_empty_body_is_rejected(mock_showwarning, ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)
    view.adhoc_subject.insert(0, "Class Canceled")

    view.btn_send_all.invoke()

    mock_showwarning.assert_called_once()
    assert controller.ad_hoc_calls == []


@patch("src.views.dashboard_view.messagebox.askokcancel", return_value=False)
def test_send_all_cancelled_at_confirmation_does_not_call_controller(mock_confirm, ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)
    view.adhoc_subject.insert(0, "Class Canceled")
    view.adhoc_body_text.insert("0.0", "No class today.")

    view.btn_send_all.invoke()

    assert mock_confirm.called
    assert controller.ad_hoc_calls == []


@patch("src.views.dashboard_view.messagebox.askokcancel", return_value=True)
def test_send_all_confirmed_calls_controller_with_email_and_note_fields(mock_confirm, ctk_root):
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)
    view.adhoc_subject.insert(0, "Class Canceled")
    view.adhoc_body_text.insert("0.0", "No class today.")
    view.adhoc_note_subject.insert(0, "Broadcast sent")
    view.adhoc_note_body.insert("0.0", "Notified of cancellation")
    view.adhoc_followup_note.insert(0, "Class canceled - see broadcast")

    view.btn_send_all.invoke()

    assert len(controller.ad_hoc_calls) == 1
    call = controller.ad_hoc_calls[0]
    assert call["subject"] == "Class Canceled"
    assert "No class today." in call["body"]
    assert call["note_subject"] == "Broadcast sent"
    assert call["note_body"] == "Notified of cancellation"
    assert call["follow_up_note"] == "Class canceled - see broadcast"


@patch("src.views.dashboard_view.messagebox.askokcancel", return_value=True)
def test_send_all_note_fields_are_optional(mock_confirm, ctk_root):
    """The note section is identical to a regular Action's optional note
    step - a broadcast email should still send with no note filled in."""
    controller = MockController()
    view = DashboardView(master=ctk_root, controller=controller)
    view.adhoc_subject.insert(0, "Class Canceled")
    view.adhoc_body_text.insert("0.0", "No class today.")

    view.btn_send_all.invoke()

    assert len(controller.ad_hoc_calls) == 1
    call = controller.ad_hoc_calls[0]
    assert call["note_subject"] == ""
    assert call["note_body"] == ""
    assert call["follow_up_note"] == ""


def test_the_oa_button_warns_to_keep_direct_saves_on(ctk_root):
    from src.views.dashboard_view import OA_DIRECT_SAVE_WARNING
    view = DashboardView(master=ctk_root, controller=MockController())
    texts = [w.cget("text") for w in view.scrollable_container.winfo_children() if isinstance(w, ctk.CTkLabel)]
    assert OA_DIRECT_SAVE_WARNING in texts
    assert "Save notes directly to Salesforce (faster)" in OA_DIRECT_SAVE_WARNING


# --- Ad-hoc Email filters (developer, 2026-12-20) ---------------------------

def _filled_view(ctk_root):
    view = DashboardView(master=ctk_root, controller=MockController())
    view.adhoc_subject.insert(0, "Check-in")
    view.adhoc_body_text.insert("0.0", "Hi")
    return view


def _course_filter(view, code="D424"):
    row = view._add_adhoc_filter_row()
    row.select_field("course_code")
    row.operator_dropdown.set("IsOneOf"); row._on_operator_changed("IsOneOf")
    row._value_widgets[0].set_selected([code])
    return row


def test_the_section_is_called_ad_hoc_email_and_starts_with_only_the_add_button(ctk_root):
    view = DashboardView(master=ctk_root, controller=MockController())
    headers = [w.cget("text") for w in view.scrollable_container.winfo_children() if isinstance(w, ctk.CTkLabel)]
    assert "📢 Ad-hoc Email" in headers and "📢 Send Email to All Students" not in headers
    assert view.adhoc_filter_rows == [] and view.adhoc_filters() == []


@patch("src.views.dashboard_view.messagebox.askokcancel", return_value=True)
def test_filters_are_listed_in_the_pop_up_sent_to_the_controller_and_then_cleared(mock_confirm, ctk_root):
    view = _filled_view(ctk_root)
    _course_filter(view)

    view.btn_send_all.invoke()

    text = mock_confirm.call_args[0][1]
    assert "This will send this email to EVERY student meeting filters selected: Course Code is one of D424." in text
    assert view.controller.ad_hoc_calls[0]["filters"] == [
        {"field": "course_code", "operator": "IsOneOf", "value": ["D424"]}
    ]
    assert view.adhoc_filter_rows == []


@patch("src.views.dashboard_view.messagebox.askokcancel", return_value=False)
def test_filters_clear_when_the_pop_up_is_cancelled_too(mock_confirm, ctk_root):
    view = _filled_view(ctk_root)
    _course_filter(view)

    view.btn_send_all.invoke()

    assert view.controller.ad_hoc_calls == []
    assert view.adhoc_filter_rows == []


@patch("src.views.dashboard_view.messagebox.askokcancel", return_value=True)
def test_with_no_filters_the_pop_up_keeps_todays_wording(mock_confirm, ctk_root):
    view = _filled_view(ctk_root)
    view._add_adhoc_filter_row()  # added but left blank: filters nothing

    view.btn_send_all.invoke()

    assert "This will send this email to EVERY student on the roster." in mock_confirm.call_args[0][1]
    assert view.controller.ad_hoc_calls[0]["filters"] == []


def test_ad_hoc_note_fields_have_insert_field_with_resources(ctk_root):
    """Notes can record which resources were sent (developer, 2026-12-20)."""
    from src.views import merge_field_picker
    with patch.object(merge_field_picker.course_resources, "all_resources",
                      return_value=[{"course": "D424", "title": "Guide", "id": "abcdef12", "url": "http://x"}]):
        view = DashboardView(master=ctk_root, controller=MockController())

    for menu in (view.adhoc_note_subject_merge_field_menu, view.adhoc_note_body_merge_field_menu,
                 view.adhoc_followup_merge_field_menu):
        assert "D424 — Guide" in menu.cget("values")
    view.adhoc_followup_merge_field_menu._command("D424 — Guide")
    assert view.adhoc_followup_note.get() == "{{resource:Guide|abcdef12}}"
