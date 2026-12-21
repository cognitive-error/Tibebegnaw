from unittest.mock import Mock, patch

import pytest
import requests

from app.services.gemini import _post_with_retry


def test_gemini_timeout_is_not_retried():
    with patch(
        "app.services.gemini.requests.post",
        side_effect=requests.exceptions.Timeout("upstream timed out"),
    ) as post:
        with pytest.raises(requests.exceptions.Timeout):
            _post_with_retry(
                "https://example.test/generate",
                headers={},
                body={},
                timeout=1,
                attempts=3,
            )

    # Repeating a timed-out generation can duplicate expensive work while the
    # original upstream request may still be processing.
    assert post.call_count == 1


def test_gemini_retries_one_transient_server_error():
    unavailable = Mock(status_code=429, headers={"Retry-After": "0"})
    unavailable.ok = False
    success = Mock(status_code=200, headers={})
    success.ok = True

    with patch(
        "app.services.gemini.requests.post",
        side_effect=[unavailable, success],
    ) as post, patch("app.services.gemini.time.sleep"):
        response = _post_with_retry(
            "https://example.test/generate",
            headers={},
            body={},
            timeout=1,
            attempts=2,
        )

    assert response is success
    assert post.call_count == 2


def test_gemini_retry_attempts_are_bounded():
    response = Mock(status_code=429, headers={"Retry-After": "0"})
    response.ok = False

    with patch("app.services.gemini.requests.post", return_value=response) as post, patch(
        "app.services.gemini.time.sleep"
    ):
        _post_with_retry(
            "https://example.test/generate",
            headers={},
            body={},
            timeout=1,
            attempts=99,
        )

    assert post.call_count == 3
