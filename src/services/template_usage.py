# src/services/template_usage.py
"""What uses an email, so deleting one can warn first (developer,
2026-12-20): every email box has New, Edit and Delete, and Delete asks "Are
you sure?". If other Actions or Dashboard sends (a course's task emails or
OA passed email in Settings) use the email, the question lists them, since
deleting it leaves them with nothing to send. Everything is matched by the
email's ID, never its name.
"""
from typing import Iterable, List, Optional

from src.models.group import Group
from src.services.task_emails import support_label


def template_uses(
    template_id: str,
    actions: Iterable,
    groups: Iterable[Group],
    skip_action_id: Optional[str] = None,
) -> List[str]:
    """One line per saved Action or course email row using `template_id`,
    e.g. "Action: D424 Welcome" or "D424 - Passed Task 2 (Dashboard: Send Task
    Emails)". `skip_action_id` leaves out the Action open on screen, which
    has its own warning."""
    if not template_id:
        return []
    uses = [
        f"Action: {action.name}"
        for action in actions
        if getattr(action, "template_id", None) == template_id and getattr(action, "id", None) != skip_action_id
    ]
    for group in groups:
        for number in group.task_email_rows():
            row = group.task_emails.get(Group.task_email_key(number, group.sequential_tasks), {})
            if row.get("template_id") == template_id:
                label = f"Passed Task {number}" if group.sequential_tasks else support_label(number)
                uses.append(f"{group.name} - {label} (Dashboard: Send Task Emails)")
        if group.is_course and group.has_objective_assessment and group.oa_email_template_id == template_id:
            uses.append(f"{group.name} - OA passed email (Dashboard: Send OA Emails)")
    return uses
