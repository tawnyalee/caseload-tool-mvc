from src.models.group import Group
from src.services import course_resources
from src.views.merge_field_picker import field_choices


def test_email_bodies_offer_every_courses_resources_and_current_task():
    a = {"id": "a1b2c3d4e5", "title": "Guide", "url": "https://example.test/a"}
    b = {"id": "f6e5d4c3b2", "title": "Guide", "url": "https://example.test/b"}
    course_resources.set_group_source(lambda: [
        Group(name="D424", is_course=True, course_code="D424", resources=[a, b]),
    ])

    choices = field_choices(include_resources=True)

    assert choices["Current Task"] == "{{current_task}}"
    assert choices["D424 — Guide"] == "{{resource:Guide|a1b2c3d4e5}}"
    assert choices["D424 — Guide (f6e5)"] == "{{resource:Guide|f6e5d4c3b2}}"  # same title, still told apart
    assert "D424 — Guide" not in field_choices()  # subjects don't list links
