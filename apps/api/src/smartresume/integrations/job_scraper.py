"""SSRF-safe Job Posting URL extractor (JSON-LD JobPosting + HTML readability fallback)."""

from __future__ import annotations

import html as html_lib
import ipaddress
import json
import re
import socket
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel

_MAX_BODY_BYTES = 2_000_000
_SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript|svg|header|footer|nav)\b[^>]*>.*?</\1>", re.I | re.S)
_JSONLD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S,
)
_TAG_RE = re.compile(r"<[^>]+>")


class ExtractedJobPosting(BaseModel):
    title: str
    company: str
    location: str = ""
    job_description: str
    apply_url: str
    source: str = "url_extract"


class UnsafeURLError(ValueError):
    """Raised when a URL fails SSRF / scheme / private-network validation."""


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_public_http_url(url: str) -> str:
    """Validate URL is public http/https and does not resolve to private/loopback/metadata IPs."""
    raw = (url or "").strip()
    if not raw:
        raise UnsafeURLError("URL is required.")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeURLError("Only http:// and https:// URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "0.0.0.0"} or host.endswith(".local") or host.endswith(".internal"):
        raise UnsafeURLError("Local or internal hostnames are not allowed.")

    # Direct IP literal check
    try:
        if _is_forbidden_ip(host):
            raise UnsafeURLError("Private, loopback, or link-local IP addresses are not allowed.")
    except UnsafeURLError:
        raise
    except ValueError:
        pass

    # DNS resolution check to prevent DNS rebinding to internal IPs
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UnsafeURLError(f"Could not resolve hostname '{host}'.") from exc

    if not infos:
        raise UnsafeURLError(f"Hostname '{host}' resolved to no addresses.")
    for info in infos:
        sockaddr = info[4]
        if sockaddr and _is_forbidden_ip(str(sockaddr[0])):
            raise UnsafeURLError("Target URL resolves to a restricted network address.")
    return raw


def _strip_html(raw: str) -> str:
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw)
    cleaned = re.sub(r"<(br|p|div|li|tr|h[1-6])\b[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _find_job_posting_ld(obj: object) -> dict | None:
    if isinstance(obj, dict):
        t = obj.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            return obj
        if "@graph" in obj and isinstance(obj["@graph"], list):
            for item in obj["@graph"]:
                found = _find_job_posting_ld(item)
                if found:
                    return found
        for val in obj.values():
            found = _find_job_posting_ld(val)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_job_posting_ld(item)
            if found:
                return found
    return None


def parse_job_html(html_text: str, url: str) -> ExtractedJobPosting:
    """Extract job title, company, location, and clean description from HTML."""
    # 1. Prefer structured JSON-LD JobPosting schema
    for match in _JSONLD_RE.finditer(html_text):
        blob = match.group(1).strip()
        if not blob:
            continue
        try:
            data = json.loads(blob)
        except json.JSONDecodeError:
            continue
        posting = _find_job_posting_ld(data)
        if posting:
            title = str(posting.get("title") or "").strip()
            org = posting.get("hiringOrganization")
            company = ""
            if isinstance(org, dict):
                company = str(org.get("name") or "").strip()
            elif isinstance(org, str):
                company = org.strip()

            loc = ""
            job_loc = posting.get("jobLocation")
            if isinstance(job_loc, list) and job_loc:
                job_loc = job_loc[0]
            if isinstance(job_loc, dict):
                addr = job_loc.get("address")
                if isinstance(addr, dict):
                    parts = [
                        str(addr.get("addressLocality") or "").strip(),
                        str(addr.get("addressRegion") or "").strip(),
                        str(addr.get("addressCountry") or "").strip(),
                    ]
                    loc = ", ".join(p for p in parts if p)
                elif isinstance(addr, str):
                    loc = addr.strip()
            if str(posting.get("jobLocationType") or "").upper() == "TELECOMMUTE":
                loc = f"Remote{f' ({loc})' if loc else ''}"

            raw_desc = str(posting.get("description") or "")
            desc = _strip_html(raw_desc) if "<" in raw_desc else html_lib.unescape(raw_desc).strip()
            if title and len(desc) >= 40:
                return ExtractedJobPosting(
                    title=title[:200],
                    company=(company or _company_from_url(url))[:180],
                    location=loc[:160],
                    job_description=desc[:12000],
                    apply_url=url,
                    source="json_ld",
                )

    # 2. Fallback: <meta property="og:title"> / <title> + clean visible body text
    og_title_m = re.search(
        r'<meta[^>]+(?:property|name)=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
        html_text,
        re.I,
    )
    title_m = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    raw_title = html_lib.unescape(og_title_m.group(1) if og_title_m else (title_m.group(1) if title_m else "")).strip()
    raw_title = re.sub(r"\s+", " ", raw_title)

    title = raw_title
    company = _company_from_url(url)
    for sep in (" at ", " @ ", " | ", " - "):
        if sep in raw_title:
            left, right = raw_title.split(sep, 1)
            if len(left.strip()) >= 3 and len(right.strip()) >= 2:
                title = left.strip()
                company = right.split("|")[0].split("-")[0].strip() or company
                break

    visible = _strip_html(html_text)
    if len(visible) < 40:
        raise ValueError("Could not extract enough job description text from this URL. Try pasting the JD directly.")

    return ExtractedJobPosting(
        title=(title or "Target Role")[:200],
        company=(company or "Company")[:180],
        location="",
        job_description=visible[:12000],
        apply_url=url,
        source="html_fallback",
    )


def _company_from_url(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    host = re.sub(r"^(www|jobs|careers|boards|apply)\.", "", host)
    base = host.split(".")[0] if host else "Company"
    return base.replace("-", " ").title()


async def fetch_and_extract_job_url(url: str) -> ExtractedJobPosting:
    """Safely fetch a public job posting URL and extract structured fields."""
    safe_url = validate_public_http_url(url)
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; SmartResumeBot/1.0; +https://smartresume.dev)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, max_redirects=4, headers=headers) as client:
        resp = await client.get(safe_url)
        # Re-validate final URL after any redirects to prevent redirect-to-localhost SSRF
        validate_public_http_url(str(resp.url))
        resp.raise_for_status()
        body = resp.content[:_MAX_BODY_BYTES].decode("utf-8", errors="replace")
    return parse_job_html(body, str(resp.url))
