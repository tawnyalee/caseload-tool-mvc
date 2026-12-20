# src/views/email_change_confirm.py
"""Asks "Are you sure?" whenever an email dropdown changes (developer,
2026-12-17). Several times the email chosen for an Action or a course's
Settings row changed without the professor meaning to, once sending a D413
email to D502 students, so every place that picks which email goes out
confirms the change first. Choosing No puts the old email back.

Only a change the professor makes in the dropdown asks: CustomTkinter's
dropdowns call `command` on a user's choice, not on `.set()` from code, so
opening a screen never asks.
"""
from tkinter import messagebox
from typing import Callable, List, Optional

CONFIRM_TITLE = "Change Email?"


def confirm_email_change(
    where: str, old: str, new: str,
    ask: Optional[Callable[[str, str], bool]] = None,
) -> bool:
    """True if the professor confirms changing `where`'s email from `old` to
    `new`. `ask` is for tests; it defaults to a Yes/No box."""
    ask = ask or messagebox.askyesno
    return bool(ask(
        CONFIRM_TITLE,
        f"Are you sure you want to change the email for {where}?\n\n"
        f"From: {old}\n"
        f"To: {new}",
    ))


DELETE_TITLE = "Delete Email?"


def confirm_email_delete(
    name: str, other_uses: List[str], extra: str = "",
    ask: Optional[Callable[[str, str], bool]] = None,
) -> bool:
    """"Are you sure?" before deleting an email (developer, 2026-12-20), so
    it can't be erased by accident. `other_uses` (template_usage.py) are the
    other Actions and Dashboard sends using it; they're named only when
    there are some. `extra` is anything the screen adds first, such as the
    Action screen saying the email belongs to the Action open there."""
    ask = ask or messagebox.askyesno
    message = extra
    if other_uses:
        message += (
            "Other Actions or Dashboard sends use this email:\n\n"
            + "\n".join(f"• {use}" for use in other_uses)
            + "\n\nThey won't be able to send it once it's deleted.\n\n"
        )
    message += f"Are you sure you want to delete the email '{name}'?\n\nThis can't be undone."
    return bool(ask(DELETE_TITLE, message))
