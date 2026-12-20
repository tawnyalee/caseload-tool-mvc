# src/views/merge_field_picker.py
"""A small reusable "Insert Field" control: a dropdown that inserts a
mail-merge token (see src/services/merge_fields.py) into a target
Entry/Textbox at the current cursor position, then resets itself back to
its placeholder - same reset pattern TemplateEditorModal already uses for
its font-size menu.

Where an email body or a note is written (`include_resources=True`), it also lists
every course's resources from Settings ("D424 — Task 3 Guide"), which
insert a resource token that becomes a link when the email goes out
(course_resources.py). The list is read when the menu is built; the
editors are opened fresh, so it's current.
"""
from typing import Dict

import customtkinter as ctk

from src.services import course_resources
from src.services.merge_fields import MERGE_FIELDS

PLACEHOLDER = "Insert Field"


def field_choices(include_resources: bool = False) -> Dict[str, str]:
    """Menu label -> the token it inserts, in menu order."""
    choices = {field.label: field.token for field in MERGE_FIELDS.values()}
    if include_resources:
        for resource in course_resources.all_resources():
            label = f"{resource['course']} — {resource.get('title', '')}"
            if label in choices:  # two resources with the same title
                label = f"{label} ({resource['id'][:4]})"
            choices[label] = course_resources.token_for(resource)
    return choices


def create_merge_field_menu(
    parent, target_widget, width: int = 150, include_resources: bool = False,
) -> ctk.CTkOptionMenu:
    """Builds (but doesn't pack/grid) an "Insert Field" CTkOptionMenu that
    inserts the chosen field's token into `target_widget` at its cursor
    position. `target_widget` must support .insert("insert", text) - true
    of both CTkEntry and CTkTextbox."""
    var = ctk.StringVar(value=PLACEHOLDER)
    choices = field_choices(include_resources)

    def _on_choice(label: str):
        token = choices.get(label)
        if token:
            target_widget.insert("insert", token)
        var.set(PLACEHOLDER)

    return ctk.CTkOptionMenu(parent, values=list(choices), variable=var, command=_on_choice, width=width)
