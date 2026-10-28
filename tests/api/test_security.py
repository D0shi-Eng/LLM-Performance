import pytest

from llmperf.api.security import check_host, check_origin


@pytest.mark.parametrize(
    ("host", "ok"),
    [
        ("127.0.0.1:8765", True),
        ("localhost:8765", True),
        ("evil.com", False),
        ("127.0.0.1:9999", False),
        (None, False),
    ],
)
def test_check_host(host, ok):
    assert check_host(host, 8765) is ok


@pytest.mark.parametrize(
    ("origin", "ok"),
    [
        (None, True),
        ("http://127.0.0.1:8765", True),
        ("http://localhost:8765", True),
        ("http://evil.com", False),
        ("null", False),
        ("https://127.0.0.1:8765", False),
    ],
)
def test_check_origin(origin, ok):
    assert check_origin(origin, 8765) is ok
