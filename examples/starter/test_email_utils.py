from email_utils import normalize_email


def test_strips_whitespace_and_casefolds() -> None:
    assert normalize_email("  User@Example.COM ") == "user@example.com"


def test_unicode_casefolding() -> None:
    assert normalize_email("Straße@Example.com") == "strasse@example.com"
