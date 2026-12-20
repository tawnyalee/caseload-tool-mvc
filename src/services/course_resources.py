# src/services/course_resources.py
"""Course resources: links a professor keeps per course in Settings (a title
and a URL) and drops into any email from Insert Field (developer,
2026-12-17: "like a custom field drop down when creating future email
templates"). Resources aren't tied to tasks; the professor picks what fits.

An email holds a token, not the link itself: {{resource:Task 3 Guide|<id>}}.
The title in it is only there so the token is readable while editing. The
internal ID is what's looked up when the email goes out (the developer asked
for an internal ID "just in case"), so renaming a resource or changing its
URL in Settings updates every email that uses it, from then on.

Which groups exist (and so which resources) comes from `set_group_source`,
which AppController sets once to its live list of groups. Also used by
merge_fields' {{current_task}} to find a student's course settings.
"""
import html
import re
import uuid
from typing import Callable, Dict, List, Optional

from src.models.group import Group

RESOURCE_TOKEN = re.compile(r"\{\{resource:(?P<title>[^|{}]*)\|(?P<id>[0-9a-f]{6,32})\}\}")

_group_source: Callable[[], List[Group]] = lambda: []


class MissingResource(Exception):
    """An email uses a resource that was deleted from Settings. The email
    fails for that student rather than going out with a broken link."""


def set_group_source(source: Callable[[], List[Group]]) -> None:
    global _group_source
    _group_source = source


def groups() -> List[Group]:
    try:
        return list(_group_source() or [])
    except Exception:
        return []


def new_resource_id() -> str:
    return uuid.uuid4().hex[:10]


def token_for(resource: dict) -> str:
    """What Insert Field puts in an email. The title can't hold | { or },
    which would break the token."""
    title = re.sub(r"[|{}]", " ", resource.get("title", "")).strip()
    return f"{{{{resource:{title}|{resource['id']}}}}}"


def all_resources() -> List[dict]:
    """Every course's resources, for Insert Field, each with the course code
    it belongs to ("course" key)."""
    found = []
    for group in groups():
        for resource in group.resources:
            found.append({**resource, "course": group.course_code or group.name})
    return found


def find_resource(resource_id: str) -> Optional[dict]:
    for group in groups():
        for resource in group.resources:
            if resource.get("id") == resource_id:
                return resource
    return None


def group_for_course(course_code: str) -> Optional[Group]:
    code = (course_code or "").strip().lower()
    if not code:
        return None
    for group in groups():
        if group.is_course and group.course_code.strip().lower() == code:
            return group
    return None


def render_resources(text: str, as_html: bool = False) -> str:
    """Replaces each resource token. In an email (`as_html`) it becomes a
    clickable link with the resource's current title; elsewhere (notes,
    texts, review previews) "Title (URL)". A deleted resource raises
    MissingResource in an email, and shows "[missing resource: Title]"
    elsewhere so the review window shows the problem first."""
    def _replace(match: "re.Match") -> str:
        resource = find_resource(match.group("id"))
        if resource is None:
            title = match.group("title").strip()
            if as_html:
                raise MissingResource(
                    f"This email uses the resource '{title}', which was removed from Settings - "
                    "add it back or take it out of the email"
                )
            return f"[missing resource: {title}]"
        title, url = resource.get("title", ""), resource.get("url", "")
        if as_html:
            return f'<a href="{html.escape(url, quote=True)}">{html.escape(title)}</a>'
        return f"{title} ({url})"

    if "{{resource:" not in text:
        return text
    return RESOURCE_TOKEN.sub(_replace, text)


def clean_resources(rows: List[Dict[str, str]]) -> List[dict]:
    """Settings rows → what's saved: blank rows dropped, IDs kept or made."""
    cleaned = []
    for row in rows:
        title, url = row.get("title", "").strip(), row.get("url", "").strip()
        if not title and not url:
            continue
        cleaned.append({"id": row.get("id") or new_resource_id(), "title": title, "url": url})
    return cleaned


def resource_problems(course: str, rows: List[dict]) -> List[str]:
    """Why a course's resources can't be saved (empty = fine)."""
    problems = []
    for row in rows:
        title, url = row.get("title", ""), row.get("url", "")
        if not title:
            problems.append(f"{course}: the resource with URL {url} needs a title.")
        elif not re.match(r"https?://\S+$", url):
            problems.append(f"{course}: the resource '{title}' needs a full URL starting with http:// or https://")
    return problems
