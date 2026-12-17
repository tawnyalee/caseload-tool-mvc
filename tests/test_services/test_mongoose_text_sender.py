from datetime import datetime, timezone

from unittest.mock import MagicMock

import pytest

from src.models.student import Student
from src.services import mongoose_text_sender as mts
from src.services.mongoose_compose import NoMongooseMatch
from src.services.text_sender import TextSkipped


def _student(**overrides):
    fields = dict(salesforce_id="S1", first_name="Jane", last_name="Doe", email="j@example.test",
                  course_code="D424", timezone="CST", texting_contact_id="003AAA")
    fields.update(overrides)
    return Student(**fields)


class _NoBrowser(mts.MongooseTextSender):
    """Skips the real browser; records what would have been typed."""

    def __init__(self, mode, compose_error=None):
        super().__init__(mode)
        self.composed = []
        self.compose_error = compose_error
        self.reviewed = False

    def ensure_ready(self):
        pass

    def _go_home(self):
        pass

    def _wait_for_review(self, student):
        self.reviewed = True


@pytest.fixture
def fake_compose(monkeypatch):
    calls = []

    def compose(page, text, commit=False, say=None):
        if getattr(compose, "error", None):
            raise compose.error
        calls.append((text, commit))
        return [c for c in text.contact_ids if c in getattr(compose, "missing", ())]

    monkeypatch.setattr(mts, "compose_scheduled_text", compose)
    compose.calls = calls
    return compose


@pytest.mark.parametrize("overrides, reason", [
    ({"texting_contact_id": ""}, "No texting ID"),
    ({"course_code": ""}, "No course code"),
    ({"timezone": ""}, "No usable time zone"),
])
def test_students_it_cant_place_are_skipped_not_guessed(fake_compose, overrides, reason):
    with pytest.raises(TextSkipped, match=reason):
        _NoBrowser(mts.REVIEW).send(_student(**overrides), "Hi", "Name")
    assert fake_compose.calls == []


def test_dry_run_fills_it_in_but_never_schedules(fake_compose):
    what = _NoBrowser(mts.DRY_RUN).send(_student(), "Hi Jane", "Task 4")
    text, commit = fake_compose.calls[0]
    assert commit is False
    assert (text.course_code, text.contact_ids, text.body, text.message_name) == ("D424", ["003AAA"], "Hi Jane", "Task 4")
    assert what.startswith("TEST MODE - filled in for") and "not scheduled" in what


def test_review_mode_waits_for_the_professor(fake_compose):
    sender = _NoBrowser(mts.REVIEW)
    sender.send(_student(), "Hi", "Name")
    assert fake_compose.calls[0][1] is False
    assert sender.reviewed


def test_automatic_mode_clicks_schedule(fake_compose):
    what = _NoBrowser(mts.AUTOMATIC).send(_student(), "Hi", "Name")
    assert fake_compose.calls[0][1] is True
    assert what.startswith("Scheduled for")


def test_no_match_in_the_department_is_a_skip(fake_compose):
    fake_compose.error = NoMongooseMatch("Not found in this Mongoose department")
    with pytest.raises(TextSkipped, match=r"Not found.*\(D424\)"):
        _NoBrowser(mts.REVIEW).send(_student(), "Hi", "Name")


def test_the_time_typed_into_mongoose_is_the_same_moment_as_the_students_time():
    student_time = datetime(2026, 10, 29, 15, 0, tzinfo=timezone.utc)
    entry = mts.mongoose_entry_time(student_time)
    assert entry == student_time and entry.tzinfo is not None


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        mts.MongooseTextSender("sometimes")


def _open_sender(page):
    sender = mts.MongooseTextSender(mode=mts.REVIEW)
    sender._page = page
    return sender


def test_review_brings_mongoose_forward_and_says_its_waiting_on_you():
    page = MagicMock()
    sender = _open_sender(page)
    sender.on_waiting = MagicMock()

    sender._wait_for_review(_student())

    page.bring_to_front.assert_called_once()
    assert "click Schedule or Cancel" in sender.on_waiting.call_args[0][0]


def test_an_open_window_is_reused_between_runs():
    page = MagicMock()
    page.is_closed.return_value = False
    sender = _open_sender(page)

    sender.ensure_ready()
    sender.finish()

    assert sender._page is page
    page.goto.assert_not_called()


def _shared_window(monkeypatch, new_page=None):
    window = MagicMock()
    window.new_tab.return_value = new_page or MagicMock()
    monkeypatch.setattr(mts, "login_window", lambda: window)
    monkeypatch.setattr(mts, "acquire_playwright", MagicMock())
    monkeypatch.setattr(mts, "release_playwright", MagicMock())
    return window


def test_a_tab_the_professor_closed_is_opened_again_in_the_login_window(monkeypatch):
    closed_page, new_page = MagicMock(), MagicMock()
    closed_page.is_closed.return_value = True
    new_page.is_closed.return_value = False
    window = _shared_window(monkeypatch, new_page)
    sender = _open_sender(closed_page)

    sender.ensure_ready()

    assert sender._page is new_page
    window.new_tab.assert_called_once()
    new_page.goto.assert_called_with(mts.MONGOOSE_URL)
    new_page.wait_for_selector.assert_called_once()  # waited for the login


def test_the_startup_tab_opens_without_waiting_then_waits_on_request(monkeypatch):
    page = MagicMock()
    page.is_closed.return_value = False
    _shared_window(monkeypatch, page)
    sender = mts.MongooseTextSender()

    assert sender.open_login_tab() is True
    page.goto.assert_called_once_with(mts.MONGOOSE_URL)
    page.wait_for_selector.assert_not_called()
    assert sender.open_login_tab() is False  # already open

    sender.wait_for_login()
    page.wait_for_selector.assert_called_once()


def test_closing_the_startup_tab_ends_the_wait_and_texts_ask_again_later(monkeypatch):
    from playwright.sync_api import Error as PlaywrightError
    page = MagicMock()
    page.is_closed.return_value = False
    page.wait_for_selector.side_effect = PlaywrightError("Target closed")
    window = _shared_window(monkeypatch, page)
    sender = mts.MongooseTextSender()
    sender.open_login_tab()

    with pytest.raises(RuntimeError, match="closed before login finished"):
        sender.wait_for_login()
    assert sender._page is None
    window.close_tab.assert_called_once_with(page)


def test_closing_keeps_mongooses_sign_in(monkeypatch):
    clear = MagicMock()
    monkeypatch.setattr(mts, "clear_cached_pages", clear)
    window = _shared_window(monkeypatch)
    page = MagicMock()
    page.is_closed.return_value = False
    sender = _open_sender(page)

    sender.close()

    clear.assert_called_once_with(page.context, mts.MONGOOSE_URL, keep_local_storage=True)
    window.close_tab.assert_called_once_with(page)
    assert sender._page is None


def test_live_texting_is_automatic_by_default():
    assert mts.MongooseTextSender().mode == mts.AUTOMATIC


def test_one_course_gets_one_message_to_everyone_who_can_be_placed(fake_compose):
    students = [_student(), _student(texting_contact_id="003BBB", timezone="EST"),
                _student(texting_contact_id="", first_name="NoId")]
    outcomes = _NoBrowser(mts.AUTOMATIC).send_group(students, "Hi", "Task 3")

    assert len(fake_compose.calls) == 1
    assert fake_compose.calls[0][0].contact_ids == ["003AAA", "003BBB"]
    assert [o.outcome for o in outcomes] == ["success", "success", "skipped"]
    assert "one message to 2 students" in outcomes[0].detail
    assert "No texting ID" in outcomes[2].detail


def test_a_recipient_mongoose_cant_find_is_skipped_and_the_rest_still_get_it(fake_compose):
    fake_compose.missing = {"003BBB"}
    students = [_student(), _student(texting_contact_id="003BBB")]
    outcomes = _NoBrowser(mts.AUTOMATIC).send_group(students, "Hi", "Name")
    assert [o.outcome for o in outcomes] == ["success", "skipped"]
    assert "didn't find them" in outcomes[1].detail


def test_different_courses_are_different_messages(fake_compose):
    students = [_student(), _student(texting_contact_id="003BBB", course_code="C769")]
    _NoBrowser(mts.AUTOMATIC).send_group(students, "Hi", "Name")
    assert sorted(text.course_code for text, _ in fake_compose.calls) == ["C769", "D424"]


def test_a_big_class_is_split_into_messages_of_at_most_the_limit(fake_compose):
    students = [_student(texting_contact_id=f"003{n:03d}") for n in range(mts.MAX_RECIPIENTS + 5)]
    _NoBrowser(mts.AUTOMATIC).send_group(students, "Hi", "Name")
    assert [len(text.contact_ids) for text, _ in fake_compose.calls] == [mts.MAX_RECIPIENTS, 5]


def test_a_failed_message_fails_each_of_its_students(fake_compose):
    fake_compose.error = RuntimeError("Schedule button missing")
    outcomes = _NoBrowser(mts.AUTOMATIC).send_group([_student(), _student(texting_contact_id="003BBB")], "Hi", "N")
    assert [o.outcome for o in outcomes] == ["failed", "failed"]
    assert "Schedule button missing" in outcomes[0].detail
