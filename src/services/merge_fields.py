# src/services/merge_fields.py
"""Mail-merge token substitution for email subject/body. Supports exactly the
fields chosen for end-user personalization - not the full filterable-field
registry, since drafting an email is a different concern from filtering the
roster.
"""
from dataclasses import dataclass
from typing import Callable, Dict

from src.models.student import Student
from src.services import course_resources
from src.services.task_utils import MAX_TASK_NUMBER, current_task_number, passed_task_number


@dataclass
class MergeField:
    token: str  # what the user inserts into subject/body, e.g. "{{student_name}}"
    label: str  # shown in the "Insert Field" picker, e.g. "Student Name"
    resolve: Callable[[Student], str]


def _last_submitted_task(student: Student) -> str:
    """The highest-numbered task the student has submitted, submitted or
    not - see task_utils.get_latest_task_number. Blank if nothing's been
    submitted at all (there's no "Task 0")."""
    if student.latest_task_number is None:
        return ""
    return f"Task {student.latest_task_number}"


def _last_passed_task(student: Student) -> str:
    """Only knowable when the student's most recent submission was itself a
    pass - there's no per-task pass/fail history on this data (see
    task_utils's module docstring), only the status of whichever task is
    latest. Blank rather than a guess in every other case (currently in
    revisions, pending evaluation, or nothing submitted)."""
    passed = passed_task_number(student)
    return f"Task {passed}" if passed is not None else ""


def _next_task(student: Student) -> str:
    """The task the student hasn't submitted yet: Task 1 if nothing's been
    submitted, otherwise one past the last submitted task. Blank once
    they're past Task 15 - there's nothing left to point them to."""
    next_number = 1 if student.latest_task_number is None else student.latest_task_number + 1
    if next_number > MAX_TASK_NUMBER:
        return ""
    return f"Task {next_number}"


def _current_task(student: Student) -> str:
    """The first task not yet passed (task_utils.current_task_number), using
    the student's course settings: whether tasks go in order, and how many."""
    group = course_resources.group_for_course(student.course_code)
    if group is not None:
        number = current_task_number(
            student, sequential=group.sequential_tasks, task_count=group.task_count if group.has_tasks else 0,
        )
    else:
        number = current_task_number(student)
    return f"Task {number}" if number is not None else ""


MERGE_FIELDS: Dict[str, MergeField] = {
    # The name to greet them by: first_name is the preferred name when there
    # is one (name_utils). Never the full name (developer, 2026-10-31).
    "student_name": MergeField("{{student_name}}", "Student First Name", lambda s: s.first_name),
    "course_code": MergeField("{{course_code}}", "Course Code", lambda s: s.course_code),
    "last_submitted_task": MergeField("{{last_submitted_task}}", "Last Submitted Task", _last_submitted_task),
    "last_passed_task": MergeField("{{last_passed_task}}", "Last Passed Task", _last_passed_task),
    "next_task": MergeField("{{next_task}}", "Next Task", _next_task),
    "current_task": MergeField("{{current_task}}", "Current Task", _current_task),
}


def render_merge_fields(text: str, student: Student, as_html: bool = False) -> str:
    """Replaces every supported {{token}} occurrence in `text` with
    `student`'s value. A token that isn't recognized is left as-is - it
    might be literal text the sender typed on purpose, not a typo'd field.
    Course resource tokens become links when `as_html` (an email being
    sent; a deleted resource raises MissingResource), otherwise
    "Title (URL)" - see course_resources.render_resources."""
    for field in MERGE_FIELDS.values():
        if field.token in text:
            text = text.replace(field.token, field.resolve(student))
    return course_resources.render_resources(text, as_html=as_html)
