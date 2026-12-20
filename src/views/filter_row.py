# src/views/filter_row.py
"""A single filter-condition row for AddActionView's filter builder.

Reads FILTERABLE_FIELDS to drive which fields/operators are selectable at
all - an invalid field+operator combination can never even be chosen -
and swaps its value-input widget based on the selected field's kind and
operator: a plain text entry, a DatePickerEntry (two, for Between), a
MultiSelectEntry popup checkbox picker for IsOneOf (see
docs/filter_engine_requirements.md), or nothing at all for
IsEmpty/IsNotEmpty.
"""
import re
from typing import Callable, Dict, List, Optional

import customtkinter as ctk

from src.services.filterable_fields import (
    FILTERABLE_FIELDS, FieldKind, Operator, field_label, field_label_sort_key,
)
from src.views.date_picker import DatePickerEntry
from src.views.multi_select_entry import MultiSelectEntry

_NO_VALUE_OPERATORS = {Operator.IS_EMPTY.value, Operator.IS_NOT_EMPTY.value}
_MULTI_VALUE_OPERATORS = {Operator.IS_ONE_OF.value}
_TWO_VALUE_OPERATORS = {Operator.BETWEEN.value}
# Date operators whose value is a number of days, not a date. They used to
# fall through to the date picker, so "more than N days ago" could never match.
_DAY_COUNT_OPERATORS = {
    Operator.MORE_THAN_DAYS_AGO.value, Operator.WITHIN_NEXT_DAYS.value, Operator.WITHIN_LAST_DAYS.value,
}

# The dropdown shows friendly labels; saved filters keep the field name.
_LABEL_TO_FIELD_NAME = {field_label(name): name for name in FILTERABLE_FIELDS}
FIELD_LABELS_SORTED = sorted(_LABEL_TO_FIELD_NAME, key=field_label_sort_key)


class FilterRow(ctk.CTkFrame):
    def __init__(
        self,
        master,
        get_live_values: Optional[Callable[[str], List[str]]] = None,
        on_remove: Optional[Callable[["FilterRow"], None]] = None,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._get_live_values = get_live_values or (lambda field_name: [])
        self._on_remove = on_remove
        self._value_widgets: List = []

        # Read-only: typing into the box wouldn't fire `command`, leaving the
        # operator list out of step with the field shown.
        self.field_dropdown = ctk.CTkComboBox(
            self, values=FIELD_LABELS_SORTED, width=220, state="readonly", command=self._on_field_changed
        )
        self.field_dropdown.pack(side="left", padx=(0, 5))

        self.operator_dropdown = ctk.CTkComboBox(self, width=170, command=self._on_operator_changed)
        self.operator_dropdown.pack(side="left", padx=5)

        self.value_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.value_frame.pack(side="left", padx=5)

        self.remove_button = ctk.CTkButton(
            self, text="❌", width=30, fg_color="transparent", hover_color="#331111",
            command=self._handle_remove,
        )
        self.remove_button.pack(side="right", padx=(5, 0))

        # CTkComboBox's `command` only fires on user interaction, not on
        # .set(), so the initial field/operator/value-widget state has to
        # be wired up manually here to avoid starting out empty/mismatched.
        if FIELD_LABELS_SORTED:
            self.field_dropdown.set(FIELD_LABELS_SORTED[0])
            self._on_field_changed(FIELD_LABELS_SORTED[0])

    def _handle_remove(self) -> None:
        if self._on_remove:
            self._on_remove(self)
        self.destroy()

    def select_field(self, field_name: str) -> None:
        """Selects a field by its name (as saved in a filter), not its label."""
        label = field_label(field_name)
        self.field_dropdown.set(label)
        self._on_field_changed(label)

    def _current_field_def(self):
        return FILTERABLE_FIELDS.get(_LABEL_TO_FIELD_NAME.get(self.field_dropdown.get()))

    def _on_field_changed(self, _selected_field: str) -> None:
        field_def = self._current_field_def()
        operator_values = [op.value for op in field_def.operators] if field_def else []
        self.operator_dropdown.configure(values=operator_values)
        if operator_values:
            self.operator_dropdown.set(operator_values[0])
        else:
            self.operator_dropdown.set("")
        self._rebuild_value_widgets()

    def _on_operator_changed(self, _selected_operator: str) -> None:
        self._rebuild_value_widgets()

    def _rebuild_value_widgets(self) -> None:
        for widget in self._value_widgets:
            widget.destroy()
        self._value_widgets = []

        field_def = self._current_field_def()
        operator = self.operator_dropdown.get()
        if field_def is None or not operator:
            return

        if operator in _NO_VALUE_OPERATORS:
            return

        if operator in _MULTI_VALUE_OPERATORS:
            options = field_def.fixed_values or self._get_live_values(field_def.name)
            picker = MultiSelectEntry(self.value_frame, options=options)
            picker.pack(side="left")
            self._value_widgets = [picker]
            return

        if operator in _TWO_VALUE_OPERATORS and field_def.kind == FieldKind.DATE:
            start = DatePickerEntry(self.value_frame)
            start.pack(side="left")
            to_label = ctk.CTkLabel(self.value_frame, text="to")
            to_label.pack(side="left", padx=5)
            end = DatePickerEntry(self.value_frame)
            end.pack(side="left")
            self._value_widgets = [start, to_label, end]
            return

        if operator in _DAY_COUNT_OPERATORS:
            days = ctk.CTkEntry(self.value_frame, width=60, placeholder_text="N")
            days.pack(side="left")
            days_label = ctk.CTkLabel(self.value_frame, text="days")
            days_label.pack(side="left", padx=5)
            self._value_widgets = [days, days_label]
            return

        if field_def.kind == FieldKind.DATE:
            picker = DatePickerEntry(self.value_frame)
            picker.pack(side="left")
            self._value_widgets = [picker]
            return

        if field_def.kind == FieldKind.BOOLEAN:
            dropdown = ctk.CTkComboBox(self.value_frame, values=["TRUE", "FALSE"], width=100)
            dropdown.set("TRUE")
            dropdown.pack(side="left")
            self._value_widgets = [dropdown]
            return

        entry = ctk.CTkEntry(self.value_frame, width=150, placeholder_text="Value...")
        entry.pack(side="left")
        self._value_widgets = [entry]

    def to_condition(self) -> Optional[Dict]:
        """Returns this row as a filter-condition dict matching what
        filter_engine.matches_student() expects, or None if the row isn't
        usable yet (e.g. no field/operator selected, or a required value
        hasn't been filled in)."""
        field_def = self._current_field_def()
        operator = self.operator_dropdown.get()
        if field_def is None or not operator:
            return None

        condition = {"field": field_def.name, "operator": operator}

        if operator in _NO_VALUE_OPERATORS:
            return condition

        if operator in _MULTI_VALUE_OPERATORS:
            if not self._value_widgets:
                return None
            selected = self._value_widgets[0].get_selected()
            if not selected:
                return None
            condition["value"] = selected
            return condition

        if operator in _TWO_VALUE_OPERATORS:
            if len(self._value_widgets) < 3:
                return None
            start_value, end_value = self._value_widgets[0].get(), self._value_widgets[2].get()
            if not start_value or not end_value:
                return None
            condition["value"] = [start_value, end_value]
            return condition

        if not self._value_widgets:
            return None
        value = self._value_widgets[0].get()
        if not value:
            return None
        condition["value"] = value
        return condition


def live_field_values(field_name: str, groups, student_provider) -> List[str]:
    """The sorted, deduplicated, non-blank values currently in the roster for
    `field_name`: what a live field's multi-select options are built from.
    Course codes also include every course configured in Settings, so that
    dropdown works before the roster loads (first session, or not logged
    in). Shared by the Action screen and the Dashboard's Ad-hoc Email."""
    values = set()
    if field_name == "course_code":
        values |= {
            g.scoped_course_code for g in (groups or [])
            if getattr(g, "scoped_course_code", "")  # Group objects; tests may pass plain names
        }
    if student_provider is None:
        return sorted(values)
    try:
        students = student_provider.get_students()
    except Exception:
        # Roster not loaded (e.g. not logged in to Salesforce): only the
        # configured courses. Before 2026-10-22 this silently blocked
        # opening the editor for any action with such a filter.
        return sorted(values)
    values |= {
        getattr(student, field_name, "").strip()
        for student in students
        if getattr(student, field_name, "").strip()
    }
    return sorted(values)


# How the Ad-hoc Email pop-up words each rule (developer, 2026-12-20:
# "Field, rule, value", e.g. "Course Code is one of D424").
_DAY_COUNT_WORDING = {
    Operator.MORE_THAN_DAYS_AGO.value: "more than {} days ago",
    Operator.WITHIN_NEXT_DAYS.value: "within the next {} days",
    Operator.WITHIN_LAST_DAYS.value: "within the last {} days",
}


def _operator_words(operator: str) -> str:
    """"IsOneOf" -> "is one of", "DoesNotContain" -> "does not contain"."""
    return re.sub(r"(?<!^)(?=[A-Z])", " ", operator).lower()


def describe_condition(condition: Dict) -> str:
    """One filter as words: field label, rule, value."""
    label = field_label(condition["field"])
    operator = condition["operator"]
    value = condition.get("value")
    if operator in _NO_VALUE_OPERATORS:
        return f"{label} {_operator_words(operator)}"
    if operator in _DAY_COUNT_WORDING:
        return f"{label} {_DAY_COUNT_WORDING[operator].format(value)}"
    if operator in _TWO_VALUE_OPERATORS and isinstance(value, (list, tuple)) and len(value) == 2:
        return f"{label} between {value[0]} and {value[1]}"
    if isinstance(value, (list, tuple)):
        value = " or ".join(str(v) for v in value)
    return f"{label} {_operator_words(operator)} {value}"
