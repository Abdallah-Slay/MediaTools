import pytest


def test_parse_links_splits_dedupes_and_flags_garbage(mt):
    text = "https://youtu.be/AAA\nhttps://www.youtube.com/watch?v=BBB, https://youtu.be/AAA  junk\n\n"
    links, bad = mt.parse_links(text)
    assert links == ["https://youtu.be/AAA", "https://www.youtube.com/watch?v=BBB"]
    assert bad == ["junk"]


def test_parse_links_empty(mt):
    assert mt.parse_links("  \n ") == ([], [])


@pytest.mark.parametrize("bad", ['https://x.com/"; calc #', "ftp://x.com/a", "javascript:alert(1)"])
def test_parse_links_rejects_unsafe_tokens(mt, bad):
    links, rejected = mt.parse_links(bad)
    assert links == []
    assert rejected


@pytest.mark.parametrize("url,expected", [
    ("https://www.youtube.com/playlist?list=PL123", True),
    ("https://music.youtube.com/playlist?list=OLAK5uy_x", True),
    ("https://music.youtube.com/browse/MPREb_abc", True),
    ("https://www.youtube.com/watch?v=abc&list=PL123", False),     # one video that happens to carry a list
    ("https://youtu.be/abc?list=PL123", False),
    ("https://music.youtube.com/watch?v=abc&list=RDAMVM", False),
    ("https://www.youtube.com/shorts/abc", False),
    ("https://www.youtube.com/watch?v=abc", False),
])
def test_is_playlist_url(mt, url, expected):
    assert mt.is_playlist_url(url) is expected


@pytest.mark.parametrize("url,ok", [
    ("https://youtu.be/x", True), ("http://a.b/c", True),
    ("--exec=calc", False), ("youtu.be/x", False), ('https://a.b/"x', False), ("https://a b", False),
])
def test_is_http_url(mt, url, ok):
    assert mt.is_http_url(url) is ok


def test_short_url(mt):
    assert mt._short_url("https://www.youtube.com/watch?v=abc") == "youtube.com/watch?v=abc"
    assert len(mt._short_url("https://example.com/" + "a" * 200)) == 48
