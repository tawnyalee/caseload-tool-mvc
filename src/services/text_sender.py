# src/services/text_sender.py
"""Abstract text delivery, plus a local fake that records what would have
been sent (for tests), and the placeholder the app uses where texting isn't
available. The real adapter (mongoose_text_sender.py) implements this same
interface.
"""
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, List, Optional, Set

from src.models.student import Student


# The most Mongoose should get in one text (developer, 2026-10-31).
MAX_TEXT_LENGTH = 150

# WGU policy: no links in texts (developer, 2026-12-20). The app doesn't
# block them; Save Action warns and lets the professor choose.
TEXT_LINK_WARNING = "WGU Policy is to not send links in texts. Are you sure you want to proceed?"
_LINK = re.compile(r"https?://|www\.|\{\{resource:", re.IGNORECASE)


def contains_link(text: str) -> bool:
    """True if `text` has a web address (http://, https://, www.) or a
    course resource from Insert Field."""
    return bool(_LINK.search(text or ""))


class TextSkipped(Exception):
    """A text deliberately not sent - e.g. the student isn't in the course's
    Mongoose department. The run lists it as skipped (to handle by hand),
    not as a failure."""


@dataclass
class TextOutcome:
    """What happened to one student's text in send_group()."""
    student: Student
    outcome: str        # "success", "skipped" or "failed"
    detail: str = ""    # for the log: what was done, or why not
    error: Optional[BaseException] = None  # the failure, for the diagnostics log


class TextSender(ABC):
    # Called with a message when a text is waiting on the professor.
    on_waiting: Optional[Callable[[str], None]] = None

    @abstractmethod
    def send(self, student: Student, body: str, message_name: str) -> str:
        """Sends or schedules a text to `student`, with `message_name` as the
        platform's label for it. Returns a short description of what
        happened, for the log. Raises TextSkipped when it deliberately
        didn't send, or any other exception if sending failed."""
        raise NotImplementedError

    def send_group(self, students: List[Student], body: str, message_name: str) -> List[TextOutcome]:
        """The same text to several students of one course, one outcome each,
        in order. By default one send() each; Mongoose overrides this to
        schedule one message to all of them (developer, 2026-11-08). One
        student's problem never costs another their text."""
        outcomes = []
        for student in students:
            try:
                outcomes.append(TextOutcome(student, "success", self.send(student, body, message_name)))
            except TextSkipped as exc:
                outcomes.append(TextOutcome(student, "skipped", str(exc)))
            except Exception as exc:
                outcomes.append(TextOutcome(student, "failed", str(exc), exc))
        return outcomes

    def ensure_ready(self) -> None:
        """Called once before a run that sends texts (e.g. to log in), so a
        problem stops the run before the first student. No-op by default."""

    def open_login_tab(self) -> bool:
        """Opens the texting site's login at startup, right after the
        Salesforce login, without waiting. Returns whether it opened one
        (then wait_for_login follows). No-op by default."""
        return False

    def wait_for_login(self) -> None:
        """Waits for the login open_login_tab() started. No-op by default."""

    def finish(self) -> None:
        """Called once after such a run, even if it failed or was stopped
        (e.g. to close the browser). No-op by default."""

    def close(self) -> None:
        """Ends any connection kept between runs. Must not raise. No-op by
        default."""


class FakeTextSender(TextSender):
    """Records every send() call instead of texting anyone. `fail_for` lets
    tests/dev simulate specific numbers failing, deterministically."""

    def __init__(self, fail_for: Optional[Set[str]] = None):
        self.fail_for = fail_for or set()
        self.sent: List[dict] = []

    def send(self, student: Student, body: str, message_name: str) -> str:
        if student.phone in self.fail_for:
            raise RuntimeError(f"Simulated text failure for {student.phone}")
        self.sent.append({"to": student.phone, "subject": message_name, "body": body})
        return "Sent"


class UnavailableTextSender(TextSender):
    """Every send fails with a plain explanation, so a run with "Send Text"
    checked shows each text as failed in the results window - instead of
    FakeTextSender's quiet "success" for a text that never went out."""

    MESSAGE = "Texting isn't set up in this app yet - no text was sent."

    def send(self, student: Student, body: str, message_name: str) -> str:
        raise RuntimeError(self.MESSAGE)
