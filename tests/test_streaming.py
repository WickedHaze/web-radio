from radio.streaming import parse_range


def test_parse_range_forms():
    assert parse_range("bytes=0-99") == (0, 99)
    assert parse_range("bytes=100-") == (100, None)
    assert parse_range("bytes=-500", size=1000) == (500, 999)
    assert parse_range(None) is None
    assert parse_range("bytes=50-10") is None
    assert parse_range("bytes=abc") is None
