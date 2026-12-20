from src.views.email_change_confirm import DELETE_TITLE, confirm_email_delete


def _asked(args, answer=True):
    seen = {}

    def ask(title, message):
        seen.update(title=title, message=message)
        return answer

    return confirm_email_delete(*args, ask=ask), seen


def test_with_no_other_uses_it_only_asks_are_you_sure():
    result, seen = _asked(args=("Welcome", []))
    assert result is True
    assert seen["title"] == DELETE_TITLE
    assert seen["message"] == "Are you sure you want to delete the email 'Welcome'?\n\nThis can't be undone."


def test_other_uses_are_listed_before_the_question():
    result, seen = _asked(args=("Welcome", ["Action: A", "D424 - OA passed email (Dashboard: Send OA Emails)"]),
                          answer=False)
    assert result is False
    assert seen["message"].startswith("Other Actions or Dashboard sends use this email:\n\n• Action: A\n• D424")
    assert "Are you sure you want to delete the email 'Welcome'?" in seen["message"]
