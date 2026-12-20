# src/services/id_labels.py
"""Dropdown labels for saved records, so a pick always maps back to one ID.

Everything the app saves (emails, Actions, groups, saved batches) is found
by its ID, never its name (developer, 2026-12-20: "anything saved needs to
be saved by ID and retrieved by ID" - someone may give two things the same
name). A dropdown can only show text, though, so each one shows a label and
keeps a label -> ID map next to it. Two records with the same name get the
start of their ID added, e.g. "Welcome (3f2a)", so the labels never collide.
"""
from typing import Dict, Iterable, Tuple

_MIN_ID_CHARS = 4


def unique_labels(items: Iterable[Tuple[str, str]]) -> Dict[str, str]:
    """[(id, name), ...] -> {id: label}, in the same order. A name used once
    is its own label; a repeated name gets "(<start of id>)" after it, using
    more of the ID if the first few characters happen to match too."""
    items = list(items)
    counts: Dict[str, int] = {}
    for _, name in items:
        counts[name] = counts.get(name, 0) + 1

    labels: Dict[str, str] = {}
    taken = set()
    for record_id, name in items:
        label = name
        if counts[name] > 1 or label in taken:
            length = _MIN_ID_CHARS
            label = f"{name} ({record_id[:length]})"
            while label in taken and length < len(record_id):
                length += 1
                label = f"{name} ({record_id[:length]})"
        taken.add(label)
        labels[record_id] = label
    return labels


def ids_by_label(items: Iterable[Tuple[str, str]]) -> Dict[str, str]:
    """The reverse of unique_labels: {label: id}, for reading a dropdown."""
    return {label: record_id for record_id, label in unique_labels(items).items()}
