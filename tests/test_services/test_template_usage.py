from src.models.action import Action
from src.models.group import Group
from src.services.template_usage import template_uses


def test_lists_actions_and_course_rows_using_the_email_by_id():
    actions = [
        Action(name="D424 Welcome", template_id="T1", action_id="A1"),
        Action(name="Same Name Other Email", template_id="T2", action_id="A2"),
        Action(name="Open On Screen", template_id="T1", action_id="A3"),
    ]
    in_order = Group(name="D424", is_course=True, course_code="D424", has_tasks=True, task_count=3,
                     has_objective_assessment=True, oa_email_template_id="T1",
                     task_emails={"2": {"template_id": "T1"}, "9": {"template_id": "T1"}})
    any_order = Group(name="D502", is_course=True, course_code="D502", has_tasks=True, task_count=2,
                      sequential_tasks=False, task_emails={"support1": {"template_id": "T1"}})

    uses = template_uses("T1", actions, [in_order, any_order], skip_action_id="A3")

    assert uses == [
        "Action: D424 Welcome",
        "D424 - Passed Task 2 (Dashboard: Send Task Emails)",  # task 9 isn't a row, so it isn't used
        "D424 - OA passed email (Dashboard: Send OA Emails)",
        "D502 - Task 1 Support (Dashboard: Send Task Emails)",
    ]


def test_nothing_uses_it():
    assert template_uses("T9", [Action(name="X", template_id="T1")], [Group(name="G")]) == []


def test_an_oa_email_only_counts_while_the_course_has_an_oa():
    group = Group(name="D424", is_course=True, has_objective_assessment=False, oa_email_template_id="T1")
    assert template_uses("T1", [], [group]) == []
