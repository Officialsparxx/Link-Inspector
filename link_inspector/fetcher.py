from __future__ import annotations

import re
import time
from urllib.parse import urljoin, urlparse

import requests

from .models import PageInfo

USER_AGENT = "LinkInspectorGUI/1.0"
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
HREF_RE = re.compile(r"""href=["']?([^"' >]+)""", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")


class FetchError(RuntimeError):
    """Raised when a URL cannot be validated or fetched."""


def normalize_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        raise FetchError("URL is empty.")

    if not urlparse(url).scheme:
        url = f"https://{url}"

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise FetchError("Only http:// and https:// URLs are supported.")
    if not parsed.netloc:
        raise FetchError("URL must include a host, for example: example.com")
    return url


def _extract_title(html: str) -> str:
    match = TITLE_RE.search(html or "")
    if not match:
        return "No title found"
    title = TAG_RE.sub("", match.group(1))
    title = WHITESPACE_RE.sub(" ", title).strip()
    return title[:240] if title else "No title found"


def _extract_links(html: str, base_url: str, max_links: int = 40) -> list[str]:
    if max_links <= 0:
        return []

    discovered: list[str] = []
    seen: set[str] = set()
    for href in HREF_RE.findall(html or ""):
        absolute = urljoin(base_url, href.strip())
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"}:
            continue
        if absolute in seen:
            continue
        seen.add(absolute)
        discovered.append(absolute)
        if len(discovered) >= max_links:
            break
    return discovered


def _build_snippet(html: str, max_chars: int = 900) -> str:
    if not html:
        return ""
    text = TAG_RE.sub(" ", html)
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text[:max_chars]


def _request(
    method: str,
    url: str,
    timeout: int,
) -> requests.Response:
    try:
        response = requests.request(
            method=method,
            url=url,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            allow_redirects=True,
        )
    except requests.RequestException as exc:
        raise FetchError(str(exc)) from exc
    return response


def fetch_page_info(raw_url: str, timeout: int = 15, max_links: int = 40) -> PageInfo:
    normalized_url = normalize_url(raw_url)
    start = time.perf_counter()
    response = _request("GET", normalized_url, timeout=timeout)
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    content_type = response.headers.get("Content-Type", "unknown")
    response_text = response.text if "text" in content_type or "json" in content_type else ""
    title = _extract_title(response_text) if response_text else "No title found"
    discovered_links = _extract_links(response_text, response.url, max_links=max_links)
    snippet = _build_snippet(response_text)

    return PageInfo(
        requested_url=normalized_url,
        final_url=response.url,
        status_code=response.status_code,
        title=title,
        content_type=content_type,
        content_length=len(response.content or b""),
        elapsed_ms=elapsed_ms,
        headers=dict(response.headers),
        discovered_links=discovered_links,
        snippet=snippet,
    )


def validate_url(raw_url: str) -> tuple[bool, str]:
    try:
        normalized = normalize_url(raw_url)
    except FetchError as exc:
        return False, str(exc)
    return True, f"URL looks valid: {normalized}"


def head_request(raw_url: str, timeout: int = 10) -> dict[str, str | int]:
    normalized_url = normalize_url(raw_url)
    response = _request("HEAD", normalized_url, timeout=timeout)
    return {
        "requested_url": normalized_url,
        "final_url": response.url,
        "status_code": response.status_code,
        "content_type": response.headers.get("Content-Type", ""),
        "content_length": response.headers.get("Content-Length", ""),
        "server": response.headers.get("Server", ""),
    }


def raw_preview(raw_url: str, timeout: int = 10, max_chars: int = 1200) -> str:
    info = fetch_page_info(raw_url, timeout=timeout, max_links=0)
    if not info.snippet:
        return "(No readable text content in response.)"
    return info.snippet[:max_chars]

