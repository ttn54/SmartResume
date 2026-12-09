"""SSRF-safe Job Posting URL extractor (ATS public APIs + JSON-LD JobPosting + HTML readability fallback)."""

from __future__ import annotations

import asyncio
import html as html_lib
import ipaddress
import json
import re
import socket
from urllib.parse import parse_qs, urljoin, urlparse

import httpx
from pydantic import BaseModel

_MAX_BODY_BYTES = 2_000_000
_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style|noscript|svg|header|footer|nav|aside|iframe|form)\b[^>]*>.*?</\1>",
    re.I | re.S,
)
_JSONLD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S,
)
_TAG_RE = re.compile(r"<[^>]+>")
_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
_BOT_WALL_MARKERS = (
    "just a moment...",
    "enable javascript and cookies to continue",
    "verify you are human",
    "attention required! | cloudflare",
    "please sign in to view this job",
    "join linkedin to view",
    "access denied",
    "checking your browser before accessing",
)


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


def _validate_url_syntax(url: str) -> tuple[str, str, int]:
    """Validate URL scheme/hostname/IP literal without DNS I/O; return (raw, host, port)."""
    raw = (url or "").strip()
    if not raw:
        raise UnsafeURLError("URL is required.")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeURLError("Only http:// and https:// URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "0.0.0.0"} or host.endswith(".local") or host.endswith(".internal"):
        raise UnsafeURLError("Local or internal hostnames are not allowed.")

    try:
        ipaddress.ip_address(host)
    except ValueError:
        is_ip_literal = False
    else:
        is_ip_literal = True
    if is_ip_literal and _is_forbidden_ip(host):
        raise UnsafeURLError("Private, loopback, or link-local IP addresses are not allowed.")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return raw, host, port


def _check_resolved_infos(host: str, infos: list) -> None:
    if not infos:
        raise UnsafeURLError(f"Hostname '{host}' resolved to no addresses.")
    for info in infos:
        sockaddr = info[4]
        if sockaddr and _is_forbidden_ip(str(sockaddr[0])):
            raise UnsafeURLError("Target URL resolves to a restricted network address.")


def validate_public_http_url(url: str) -> str:
    """Validate URL is public http/https and does not resolve to private/loopback/metadata IPs."""
    raw, host, port = _validate_url_syntax(url)
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UnsafeURLError(f"Could not resolve hostname '{host}'.") from exc
    _check_resolved_infos(host, infos)
    return raw


async def validate_public_http_url_async(url: str) -> str:
    """Async SSRF validator that resolves DNS off the event loop."""
    raw, host, port = _validate_url_syntax(url)
    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, host, port, 0, socket.SOCK_STREAM)
    except OSError as exc:
        raise UnsafeURLError(f"Could not resolve hostname '{host}'.") from exc
    _check_resolved_infos(host, infos)
    return raw


def _strip_html(raw: str) -> str:
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw)
    cleaned = re.sub(r"<(br|p|div|li|tr|h[1-6]|section)\b[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _extract_meta(html_text: str, name: str) -> str:
    """Extract meta content regardless of attribute order (property/name before or after content)."""
    p1 = re.search(
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(name)}["\'][^>]+content=["\']([^"\']+)["\']',
        html_text,
        re.I,
    )
    if p1:
        return html_lib.unescape(p1.group(1)).strip()
    p2 = re.search(
        rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']{re.escape(name)}["\']',
        html_text,
        re.I,
    )
    return html_lib.unescape(p2.group(1)).strip() if p2 else ""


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


def _looks_like_bot_wall(text: str) -> bool:
    low = text.lower()[:1500]
    return any(marker in low for marker in _BOT_WALL_MARKERS)


def _company_from_url(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    host = re.sub(r"^(www|jobs|careers|boards|apply|job-boards|eu\.boards)\.", "", host)
    base = host.split(".")[0] if host else "Company"
    return base.replace("-", " ").title()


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

    # 2. Fallback: <meta og:title> / <title> + focused <main>/<article> body text
    og_title = _extract_meta(html_text, "og:title")
    og_site = _extract_meta(html_text, "og:site_name")
    title_m = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    raw_title = og_title or (html_lib.unescape(title_m.group(1)).strip() if title_m else "")
    raw_title = re.sub(r"\s+", " ", raw_title)

    title = raw_title
    company = og_site or _company_from_url(url)
    for sep in (" at ", " @ ", " | ", " - ", " \u2014 "):
        if sep in raw_title:
            left, right = raw_title.split(sep, 1)
            if len(left.strip()) >= 3 and len(right.strip()) >= 2:
                title = left.strip()
                candidate_co = right.split("|")[0].split("-")[0].split("\u2014")[0].strip()
                if candidate_co and candidate_co.lower() not in {"jobs", "careers", "linkedin", "indeed"}:
                    company = candidate_co
                break

    # Prefer <main> or <article> when rich enough to avoid nav/footer clutter
    focused_html = html_text
    for tag in ("main", "article"):
        m = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", html_text, re.I | re.S)
        if m and len(_strip_html(m.group(1))) >= 180:
            focused_html = m.group(1)
            break

    visible = _strip_html(focused_html)
    if _looks_like_bot_wall(visible) or (raw_title and _looks_like_bot_wall(raw_title)):
        raise ValueError(
            "This job board blocks automated page reads (login or anti-bot gate). "
            "Copy and paste the job description text below - tailoring works identically!"
        )
    if len(visible) < 40:
        raise ValueError(
            "Could not extract enough job description text from this URL (page may be JavaScript-only or behind login). "
            "Paste the job description text directly below."
        )

    return ExtractedJobPosting(
        title=(title or "Target Role")[:200],
        company=(company or "Company")[:180],
        location="",
        job_description=visible[:12000],
        apply_url=url,
        source="html_fallback",
    )


def _extract_linkedin_job_id(url: str) -> str | None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if "linkedin.com" not in host:
        return None
    m = re.search(r"/jobs/view/(?:[^/]+-)?(\d{6,15})", parsed.path)
    if m:
        return m.group(1)
    qs = parse_qs(parsed.query)
    for key in ("currentJobId", "jobId"):
        vals = qs.get(key)
        if vals and vals[0].isdigit():
            return vals[0]
    return None


def _parse_linkedin_guest_html(html_text: str, original_url: str) -> ExtractedJobPosting | None:
    title_m = re.search(r'class="[^"]*top-card-layout__title[^"]*"[^>]*>(.*?)</', html_text, re.I | re.S)
    company_m = re.search(r'class="[^"]*topcard__org-name-link[^"]*"[^>]*>(.*?)</', html_text, re.I | re.S)
    if not company_m:
        company_m = re.search(r'class="[^"]*topcard__flavor[^"]*"[^>]*>(.*?)</', html_text, re.I | re.S)
    loc_m = re.search(r'class="[^"]*topcard__flavor--bullet[^"]*"[^>]*>(.*?)</', html_text, re.I | re.S)
    desc_m = re.search(
        r'class="[^"]*show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>',
        html_text,
        re.I | re.S,
    )
    if not desc_m:
        return None
    title = _strip_html(title_m.group(1)).strip() if title_m else ""
    company = _strip_html(company_m.group(1)).strip() if company_m else ""
    location = _strip_html(loc_m.group(1)).strip() if loc_m else ""
    desc = _strip_html(desc_m.group(1)).strip()
    if len(desc) < 40:
        return None
    return ExtractedJobPosting(
        title=(title or "Target Role")[:200],
        company=(company or "Company")[:180],
        location=location[:160],
        job_description=desc[:12000],
        apply_url=original_url,
        source="linkedin_guest_api",
    )


async def _try_ats_public_api(client: httpx.AsyncClient, url: str) -> ExtractedJobPosting | None:
    """Use official public JSON/guest APIs for Greenhouse, Lever, Ashby, SmartRecruiters, and LinkedIn."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/")

    # 1. Greenhouse: boards.greenhouse.io/{board}/jobs/{id} or job-boards(.eu).greenhouse.io/{board}/jobs/{id}
    gh_m = re.match(r"^/([^/]+)/jobs/(\d+)$", path)
    if "greenhouse.io" in host and gh_m:
        board, job_id = gh_m.group(1), gh_m.group(2)
        api_url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}?content=true"
        r = await client.get(api_url, headers={"Accept": "application/json"})
        if r.status_code == 200:
            data = r.json()
            title = str(data.get("title") or "").strip()
            raw_content = html_lib.unescape(str(data.get("content") or ""))
            desc = _strip_html(raw_content)
            loc = str((data.get("location") or {}).get("name") or "").strip()
            company = str(data.get("company_name") or "").strip() or board.replace("-", " ").title()
            if title and len(desc) >= 40:
                return ExtractedJobPosting(
                    title=title[:200],
                    company=company[:180],
                    location=loc[:160],
                    job_description=desc[:12000],
                    apply_url=url,
                    source="greenhouse_api",
                )

    # 2. Lever: jobs(.eu).lever.co/{company}/{posting_id}
    lever_m = re.match(r"^/([^/]+)/([0-9a-fA-F-]{8,64})(?:/apply)?$", path)
    if "lever.co" in host and lever_m:
        company_slug, posting_id = lever_m.group(1), lever_m.group(2)
        api_base = "https://api.eu.lever.co" if ".eu." in host else "https://api.lever.co"
        r = await client.get(f"{api_base}/v0/postings/{company_slug}/{posting_id}", headers={"Accept": "application/json"})
        if r.status_code == 200:
            data = r.json()
            title = str(data.get("text") or "").strip()
            cats = data.get("categories") or {}
            loc = str(cats.get("location") or "").strip()
            parts: list[str] = []
            if data.get("descriptionPlain"):
                parts.append(str(data["descriptionPlain"]).strip())
            elif data.get("description"):
                parts.append(_strip_html(str(data["description"])))
            for sec in data.get("lists") or []:
                if isinstance(sec, dict):
                    sec_title = str(sec.get("text") or "").strip()
                    sec_body = _strip_html(str(sec.get("content") or ""))
                    if sec_title or sec_body:
                        parts.append(f"{sec_title}\n{sec_body}".strip())
            if data.get("additionalPlain"):
                parts.append(str(data["additionalPlain"]).strip())
            desc = "\n\n".join(p for p in parts if p)
            if title and len(desc) >= 40:
                return ExtractedJobPosting(
                    title=title[:200],
                    company=company_slug.replace("-", " ").title()[:180],
                    location=loc[:160],
                    job_description=desc[:12000],
                    apply_url=url,
                    source="lever_api",
                )

    # 3. Ashby: jobs.ashbyhq.com/{company}/{job_id}
    ashby_m = re.match(r"^/([^/]+)/([0-9a-fA-F-]{8,64})(?:/application)?$", path)
    if "ashbyhq.com" in host and ashby_m:
        company_slug, job_id = ashby_m.group(1), ashby_m.group(2)
        r = await client.get(
            f"https://api.ashbyhq.com/posting-api/job-board/{company_slug}",
            headers={"Accept": "application/json"},
        )
        if r.status_code == 200:
            board_data = r.json()
            for j in board_data.get("jobs") or []:
                if str(j.get("id") or "").lower() == job_id.lower() or job_id.lower() in str(j.get("jobUrl") or "").lower():
                    title = str(j.get("title") or "").strip()
                    desc = str(j.get("descriptionPlain") or "") or _strip_html(str(j.get("descriptionHtml") or ""))
                    loc = str(j.get("location") or "").strip()
                    if title and len(desc) >= 40:
                        return ExtractedJobPosting(
                            title=title[:200],
                            company=company_slug.replace("-", " ").title()[:180],
                            location=loc[:160],
                            job_description=desc[:12000],
                            apply_url=url,
                            source="ashby_api",
                        )

    # 4. SmartRecruiters: jobs.smartrecruiters.com/{company}/{posting_id}
    sr_m = re.match(r"^/([^/]+)/([^/]+)$", path)
    if "smartrecruiters.com" in host and sr_m:
        company_slug, raw_id = sr_m.group(1), sr_m.group(2)
        posting_id = raw_id.split("-")[0]
        r = await client.get(
            f"https://api.smartrecruiters.com/v1/companies/{company_slug}/postings/{posting_id}",
            headers={"Accept": "application/json"},
        )
        if r.status_code == 200:
            data = r.json()
            title = str(data.get("name") or "").strip()
            co = str((data.get("company") or {}).get("name") or company_slug.replace("-", " ").title()).strip()
            loc_obj = data.get("location") or {}
            loc = ", ".join(p for p in [str(loc_obj.get("city") or ""), str(loc_obj.get("region") or ""), str(loc_obj.get("country") or "")] if p)
            sections = (data.get("jobAd") or {}).get("sections") or {}
            parts = [
                f"{sec.get('title', '')}\n{_strip_html(str(sec.get('text') or ''))}".strip()
                for sec in sections.values()
                if isinstance(sec, dict) and sec.get("text")
            ]
            desc = "\n\n".join(parts)
            if title and len(desc) >= 40:
                return ExtractedJobPosting(
                    title=title[:200],
                    company=co[:180],
                    location=loc[:160],
                    job_description=desc[:12000],
                    apply_url=url,
                    source="smartrecruiters_api",
                )

    # 5. LinkedIn public guest posting endpoint (works without LinkedIn login!)
    li_id = _extract_linkedin_job_id(url)
    if li_id:
        r = await client.get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{li_id}")
        if r.status_code == 200:
            parsed_li = _parse_linkedin_guest_html(r.text, url)
            if parsed_li:
                return parsed_li

    return None


_REDIRECT_STATUSES = {301, 302, 303, 307, 308}


async def _get_with_validated_redirects(
    client: httpx.AsyncClient,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    max_redirects: int = 5,
) -> httpx.Response:
    """Perform GET while validating every redirect target BEFORE opening a connection to it."""
    current = await validate_public_http_url_async(url)
    for _ in range(max_redirects + 1):
        resp = await client.get(current, headers=headers)
        if resp.status_code in _REDIRECT_STATUSES:
            location = (resp.headers.get("location") or "").strip()
            if not location:
                return resp
            next_url = urljoin(current, location)
            current = await validate_public_http_url_async(next_url)
            continue
        return resp
    raise ValueError("Too many redirects while fetching job posting URL.")


async def fetch_and_extract_job_url(url: str) -> ExtractedJobPosting:
    """Safely fetch a public job posting URL and extract structured fields."""
    safe_url = await validate_public_http_url_async(url)
    async with httpx.AsyncClient(
        timeout=12.0,
        follow_redirects=False,
        headers=_BROWSER_HEADERS,
    ) as client:
        # 1. Try fast, clean public ATS APIs first (Greenhouse, Lever, Ashby, SmartRecruiters, LinkedIn guest)
        try:
            ats_result = await _try_ats_public_api(client, safe_url)
            if ats_result is not None:
                return ats_result
        except Exception:
            pass

        # 2. Fetch page directly with browser-like headers + pre-hop SSRF validation on every redirect
        resp = await _get_with_validated_redirects(client, safe_url, max_redirects=5)
        if resp.status_code in {401, 403, 429}:
            raise ValueError(
                f"This site returned HTTP {resp.status_code} (login or bot protection). "
                "Copy and paste the job description text below - SmartResume will tailor it identically!"
            )
        resp.raise_for_status()
        body = resp.content[:_MAX_BODY_BYTES].decode("utf-8", errors="replace")
    return parse_job_html(body, str(resp.url))
