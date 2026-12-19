"""Tests for SafeHttpClient, User-Agent enforcement, caching, byte cap, and HTML cue locator."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from openmizan.adapters import SEC_PUBLIC_DOMAIN_RIGHTS, SafeHttpClient, locate_keyword_cues, normalize_cik


def test_user_agent_rejects_missing_email_or_noreply() -> None:
    with pytest.raises(ValueError, match="real contact email"):
        SafeHttpClient(user_agent="")
    with pytest.raises(ValueError, match="real contact email"):
        SafeHttpClient(user_agent="OpenMizan/0.1 (https://github.com/LuaySakr/OpenMizan)")
    with pytest.raises(ValueError, match="real contact email"):
        SafeHttpClient(user_agent="OpenMizan dev@users.noreply.github.com")


def test_rate_limit_bounds() -> None:
    with pytest.raises(ValueError, match="fair-access"):
        SafeHttpClient(user_agent="OpenMizan contact@openmizan.org", requests_per_second=11.0)
    with pytest.raises(ValueError, match="fair-access"):
        SafeHttpClient(user_agent="OpenMizan contact@openmizan.org", requests_per_second=0.0)


def test_normalize_cik_pads_and_validates() -> None:
    assert normalize_cik("320193") == "0000320193"
    assert normalize_cik("CIK0000320193") == "0000320193"
    with pytest.raises(ValueError, match="Invalid CIK"):
        normalize_cik("abc")


def test_safe_http_client_caches_and_enforces_byte_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0

    class _FakeResponse:
        def __init__(self, body: bytes, status: int = 200) -> None:
            self._body = body
            self.status_code = status
            self.request = httpx.Request("GET", "https://data.sec.gov/test.json")

        def raise_for_status(self) -> None:
            return None

        def iter_bytes(self) -> list[bytes]:
            return [self._body]

        def __enter__(self) -> _FakeResponse:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    class _FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def stream(self, method: str, url: str, headers: dict[str, str]) -> _FakeResponse:
            nonlocal calls
            calls += 1
            return _FakeResponse(b'{"ok":true}')

        def __enter__(self) -> _FakeClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    client = SafeHttpClient(user_agent="OpenMizan contact@openmizan.org", cache_dir=tmp_path)
    body1, snap1 = client.fetch("https://data.sec.gov/test.json", SEC_PUBLIC_DOMAIN_RIGHTS)
    body2, snap2 = client.fetch("https://data.sec.gov/test.json", SEC_PUBLIC_DOMAIN_RIGHTS)
    assert body1 == body2 == b'{"ok":true}'
    assert snap1.sha256 == snap2.sha256
    assert calls == 1

    # Fresh client hits disk cache without making network calls
    client2 = SafeHttpClient(user_agent="OpenMizan contact@openmizan.org", cache_dir=tmp_path)
    body3, _ = client2.fetch("https://data.sec.gov/test.json", SEC_PUBLIC_DOMAIN_RIGHTS)
    assert body3 == b'{"ok":true}'
    assert calls == 1

    # Oversized payload rejected against max_bytes cap
    small_client = SafeHttpClient(user_agent="OpenMizan contact@openmizan.org", max_bytes=4)
    with pytest.raises(ValueError, match="max_bytes"):
        small_client.fetch("https://data.sec.gov/big.json", SEC_PUBLIC_DOMAIN_RIGHTS)


def test_html_keyword_cue_locator_ignores_scripts() -> None:
    html = (
        "<html><script>var x = 'casino gambling';</script>"
        "<body><p>The company issued senior notes and commercial paper.</p></body></html>"
    )
    hits = locate_keyword_cues(html)
    assert hits["interest_bearing_debt"] == ["commercial paper", "senior notes"]
    assert "gambling" not in hits
