"""Course resources (developer, 2026-12-17) and the Current Task field."""
import pytest

from src.models.group import Group
from src.models.student import Student
from src.services import course_resources as cr
from src.services.group_repository import GroupRepository
from src.services.merge_fields import render_merge_fields
from src.services.task_utils import current_task_number, get_latest_task_number

GUIDE = {"id": "a1b2c3d4e5", "title": "Task 3 Guide", "url": "https://example.test/t3?a=1&b=2"}


def _course(**kwargs) -> Group:
    defaults = dict(name="D424", is_course=True, course_code="D424", has_tasks=True, task_count=4)
    defaults.update(kwargs)
    return Group(**defaults)


def _student(**kwargs) -> Student:
    student = Student(salesforce_id="SF1", first_name="Jane", last_name="Doe", email="j@example.test",
                      course_code="D424", **kwargs)
    student.latest_task_number = get_latest_task_number(student)
    return student


# --- links --------------------------------------------------------------

def test_an_email_gets_a_link_with_the_resources_current_title_and_url():
    group = _course(resources=[GUIDE])
    cr.set_group_source(lambda: [group])
    token = cr.token_for(GUIDE)
    assert token == "{{resource:Task 3 Guide|a1b2c3d4e5}}"

    group.resources[0]["title"] = "Task 3 Walkthrough"  # renamed in Settings later

    html = render_merge_fields(f"<p>Read {token}</p>", _student(), as_html=True)
    assert html == '<p>Read <a href="https://example.test/t3?a=1&amp;b=2">Task 3 Walkthrough</a></p>'


def test_notes_texts_and_previews_get_the_title_and_url_as_plain_text():
    cr.set_group_source(lambda: [_course(resources=[GUIDE])])
    assert render_merge_fields(cr.token_for(GUIDE), _student()) == "Task 3 Guide (https://example.test/t3?a=1&b=2)"


def test_a_deleted_resource_fails_the_email_but_shows_in_the_review_preview():
    cr.set_group_source(lambda: [_course()])
    token = cr.token_for(GUIDE)
    assert render_merge_fields(token, _student()) == "[missing resource: Task 3 Guide]"
    with pytest.raises(cr.MissingResource, match="Task 3 Guide"):
        render_merge_fields(token, _student(), as_html=True)


def test_a_title_with_token_characters_still_makes_a_working_token():
    odd = {"id": "ffff000011", "title": "Guide | {draft}", "url": "https://example.test"}
    cr.set_group_source(lambda: [_course(resources=[odd])])
    assert render_merge_fields(cr.token_for(odd), _student()) == "Guide | {draft} (https://example.test)"


def test_settings_rows_drop_blanks_keep_ids_and_list_problems():
    rows = [
        {"id": "keepme0001", "title": " Guide ", "url": " https://example.test "},
        {"id": "", "title": "", "url": ""},
        {"id": "", "title": "No link", "url": "example.test"},
    ]
    cleaned = cr.clean_resources(rows)
    assert cleaned[0] == {"id": "keepme0001", "title": "Guide", "url": "https://example.test"}
    assert len(cleaned) == 2 and cleaned[1]["id"]  # a new row gets an internal ID
    problems = cr.resource_problems("D424", cleaned)
    assert problems == ["D424: the resource 'No link' needs a full URL starting with http:// or https://"]


def test_http_resource_urls_are_allowed():
    """Some resources start with http:// (developer, 2026-12-20)."""
    rows = cr.clean_resources([{"id": "", "title": "Old site", "url": "http://example.test/page"}])
    assert cr.resource_problems("D424", rows) == []


def test_resources_are_saved_and_loaded_with_the_course(tmp_path):
    repo = GroupRepository(tmp_path / "groups.json")
    repo.save_groups([_course(resources=[GUIDE])])
    assert repo.load_groups()[0].resources == [GUIDE]


# --- Current Task: the first task not passed -------------------------------

def test_current_task_in_order():
    nothing = _student()
    passed_2 = _student(task_1="2026-01-01 (1)", task_2="2026-01-08 (1)",
                        latest_task_status="Passed", latest_task_date="1/8/2026")
    revisions_2 = _student(task_1="2026-01-01 (1)", task_2="2026-01-08 (1)",
                           latest_task_status="Revisions Needed", latest_task_date="1/8/2026")
    waiting_2 = _student(task_1="2026-01-01 (1)", task_2="2026-01-08 (0)",
                         latest_task_status="Submitted", latest_task_date="1/8/2026")
    # Passed Task 2 after already submitting Task 3: they're on Task 3.
    passed_2_sent_3 = _student(task_1="2026-01-01 (1)", task_2="2026-01-08 (1)", task_3="2026-01-09 (0)",
                               latest_task_status="Passed", latest_task_date="1/8/2026")
    passed_last = _student(task_1="2026-01-01 (1)", task_2="2026-01-08 (1)", task_3="2026-01-09 (1)",
                           task_4="2026-01-10 (1)", latest_task_status="Passed", latest_task_date="1/10/2026")

    assert current_task_number(nothing, task_count=4) == 1
    assert current_task_number(passed_2, task_count=4) == 3
    assert current_task_number(revisions_2, task_count=4) == 2
    assert current_task_number(waiting_2, task_count=4) == 2
    assert current_task_number(passed_2_sent_3, task_count=4) == 3
    assert current_task_number(passed_last, task_count=4) is None


def test_current_task_in_any_order():
    # Task 3 sent back for revisions: that's the one they're on.
    revisions_3 = _student(task_1="2026-01-01 (1)", task_3="2026-01-08 (1)",
                           latest_task_status="Revisions Needed", latest_task_date="1/8/2026")
    # Otherwise the lowest task they haven't submitted.
    passed_3 = _student(task_1="2026-01-01 (1)", task_3="2026-01-08 (1)",
                        latest_task_status="Passed", latest_task_date="1/8/2026")
    assert current_task_number(revisions_3, sequential=False, task_count=4) == 3
    assert current_task_number(passed_3, sequential=False, task_count=4) == 2


def test_the_current_task_field_uses_the_students_course_settings():
    cr.set_group_source(lambda: [_course(sequential_tasks=False)])
    passed_3 = _student(task_1="2026-01-01 (1)", task_3="2026-01-08 (1)",
                        latest_task_status="Passed", latest_task_date="1/8/2026")
    assert render_merge_fields("You're on {{current_task}}.", passed_3) == "You're on Task 2."
