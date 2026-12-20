from src.services.mongoose_compose import department_matches


def test_department_label_matches_on_its_first_word_ignoring_case():
    assert department_matches("D424", "D424")
    assert department_matches("d424 Capstone", "D424")
    assert not department_matches("D4240", "D424")
    assert not department_matches("C769", "D424")
    assert not department_matches("", "D424")


from unittest.mock import MagicMock

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from src.services.mongoose_compose import confirm_scheduled


def test_schedule_counts_once_mongoose_closes_the_form():
    name_box = MagicMock()
    confirm_scheduled(MagicMock(), name_box)
    assert name_box.wait_for.call_args.kwargs["state"] == "hidden"


def test_a_form_left_open_after_schedule_is_a_failure_not_a_success():
    name_box = MagicMock()
    name_box.wait_for.side_effect = PlaywrightTimeoutError("still there")
    with pytest.raises(RuntimeError, match="may not be scheduled"):
        confirm_scheduled(MagicMock(), name_box)


from src.services.mongoose_compose import (
    NOT_FOUND_TEXT, RECIPIENT_SEARCH_TIMEOUT_MS, NoMongooseMatch, add_recipient,
)


def _search_page(results):
    """A stand-in Mongoose page whose search shows results (None) or times
    out (an exception), in order."""
    page = MagicMock()
    options = page.locator.return_value.filter.return_value
    options.first.wait_for.side_effect = results
    box = page.get_by_role.return_value.filter.return_value.first
    return page, options, box


def test_a_slow_search_is_given_30_seconds_and_typed_again_once():
    """More than half of a live run came back "not found" while those
    students were in Mongoose (developer, 2026-12-17): 10 s was too short."""
    page, options, box = _search_page([PlaywrightTimeoutError("slow"), None])

    add_recipient(page, "003ABC")

    assert RECIPIENT_SEARCH_TIMEOUT_MS == 30_000
    assert options.first.wait_for.call_args.kwargs["timeout"] == 30_000
    assert box.press_sequentially.call_count == 2  # typed the ID twice


def test_nobody_after_both_searches_is_skipped_with_a_message_that_says_so():
    page, _options, _box = _search_page([PlaywrightTimeoutError("x"), PlaywrightTimeoutError("x")])

    with pytest.raises(NoMongooseMatch) as caught:
        add_recipient(page, "003ABC")

    assert str(caught.value) == NOT_FOUND_TEXT
    assert "30 seconds" in NOT_FOUND_TEXT and "searched 2 times" in NOT_FOUND_TEXT


def test_each_texting_step_waits_30_seconds():
    """A live welcome run on v0.1.15 (2026-12-20) failed about half its texts
    on "Timeout 10000ms exceeded" waiting for the message box."""
    from src.services.mongoose_compose import STEP_TIMEOUT_MS, click, set_message

    assert STEP_TIMEOUT_MS == 30_000
    page = MagicMock()
    set_message(page, "Hi")  # clicks the message box, then types
    area = page.get_by_test_id.return_value.get_by_test_id.return_value
    assert area.click.call_args.kwargs["timeout"] == 30_000

    locator = MagicMock()
    click(locator, MagicMock())
    assert locator.click.call_args.kwargs["timeout"] == 30_000
