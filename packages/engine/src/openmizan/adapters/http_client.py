"""Polite, rate-limited, byte-capped HTTP client with content-addressed snapshot caching."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from openmizan.models.evidence import RightsMetadata, SourceSnapshot

DEFAULT_MAX_BYTES = 25 * 1024 * 1024  # 25 MiB cap protects against oversized filings/OOM


class SafeHttpClient:
    """Enforces descriptive User-Agent, global token-bucket throttling, backoff, and SHA-256 caching."""

    def __init__(
        self,
        user_agent: str,
        cache_dir: Path | None = None,
        requests_per_second: float = 5.0,
        max_bytes: int = DEFAULT_MAX_BYTES,
        max_retries: int = 3,
        timeout_seconds: float = 30.0,
    ) -> None:
        cleaned = user_agent.strip()
        if not cleaned or "@" not in cleaned or "noreply" in cleaned.lower():
            raise ValueError(
                "SafeHttpClient requires a descriptive User-Agent containing project name and a "
                "real contact email address (e.g., 'OpenMizan contact@openmizan.org'); noreply addresses "
                "are rejected by SEC EDGAR fair-access filtering."
            )
        if requests_per_second <= 0 or requests_per_second > 10:
            raise ValueError("requests_per_second must be in (0, 10] to respect fair-access limits.")

        self.user_agent = cleaned
        self.cache_dir = cache_dir
        self.min_interval = 1.0 / requests_per_second
        self.max_bytes = max_bytes
        self.max_retries = max_retries
        self.timeout_seconds = timeout_seconds
        self._lock = threading.Lock()
        self._last_request_ts = 0.0
        self._in_memory_cache: dict[str, tuple[bytes, SourceSnapshot]] = {}

    def _throttle(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self.min_interval - (now - self._last_request_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_request_ts = time.monotonic()

    def _cache_paths(self, url: str) -> tuple[Path, Path] | None:
        if self.cache_dir is None:
            return None
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.cache_dir / f"{key}.bin", self.cache_dir / f"{key}.meta.json"

    def fetch(self, url: str, rights: RightsMetadata) -> tuple[bytes, SourceSnapshot]:
        if url in self._in_memory_cache:
            return self._in_memory_cache[url]

        paths = self._cache_paths(url)
        if paths is not None and paths[0].exists() and paths[1].exists():
            data = paths[0].read_bytes()
            meta = SourceSnapshot.model_validate_json(paths[1].read_text(encoding="utf-8"))
            self._in_memory_cache[url] = (data, meta)
            return data, meta

        headers = {"User-Agent": self.user_agent, "Accept-Encoding": "gzip, deflate"}
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                with (
                    httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client,
                    client.stream("GET", url, headers=headers) as resp,
                ):
                    if resp.status_code in (429, 500, 502, 503, 504):
                        raise httpx.HTTPStatusError(
                            f"Transient HTTP {resp.status_code}",
                            request=resp.request,
                            response=resp,
                        )
                    resp.raise_for_status()
                    chunks: list[bytes] = []
                    total = 0
                    for chunk in resp.iter_bytes():
                        total += len(chunk)
                        if total > self.max_bytes:
                            raise ValueError(
                                f"Response from {url} exceeded max_bytes cap ({self.max_bytes})."
                            )
                        chunks.append(chunk)
                    body = b"".join(chunks)
                sha = hashlib.sha256(body).hexdigest()
                snap = SourceSnapshot(
                    snapshot_id=f"snap-{sha[:16]}",
                    url=url,
                    fetched_at=datetime.now(UTC),
                    sha256=sha,
                    byte_length=len(body),
                    rights=rights,
                )
                if paths is not None and rights.retention_permitted:
                    paths[0].parent.mkdir(parents=True, exist_ok=True)
                    paths[0].write_bytes(body)
                    paths[1].write_text(
                        json.dumps(snap.model_dump(mode="json"), sort_keys=True, indent=2),
                        encoding="utf-8",
                    )
                self._in_memory_cache[url] = (body, snap)
                return body, snap
            except (httpx.HTTPStatusError, httpx.TransportError) as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    break
                time.sleep(min(2.0**attempt, 8.0))

        assert last_exc is not None
        raise last_exc
