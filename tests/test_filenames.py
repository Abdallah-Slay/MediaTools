def test_sanitize_keeps_arabic(mt):
    assert mt.sanitize_filename("درس 1: مقدمة في الحاسب؟") == "درس 1 مقدمة في الحاسب؟"


def test_sanitize_removes_windows_forbidden_chars(mt):
    assert mt.sanitize_filename('a<b>c:d"e/f\\g|h?i*j') == "abcdefghij"


def test_sanitize_collapses_spaces_and_has_fallback(mt):
    assert mt.sanitize_filename("  a    b  ") == "a b"
    assert mt.sanitize_filename('???***') == "downloaded_file"
