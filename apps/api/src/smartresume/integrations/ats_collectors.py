"""Direct public ATS API collectors (Greenhouse, Lever, Ashby) + job normalizers."""

from __future__ import annotations

import asyncio
import hashlib
import html
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx

from smartresume.domain.enums import ATSProvider, WorkMode
from smartresume.integrations.enrichers import extract_known_skills

_TAG_RE = re.compile(r"<[^>]+>")
_SALARY_RE = re.compile(
    r"(CA\$|C\$|£|€|\$)\s*([\d,]{4,7})\s*(?:[-–to]+)\s*(CA\$|C\$|£|€|\$)?\s*([\d,]{4,7})",
    re.IGNORECASE,
)
_CLEARANCE_RE = re.compile(
    r"\b(us citizen(?:ship)? required|security clearance|ts/sci|must be a u\.s\. citizen|no visa sponsorship|unable to sponsor)\b",
    re.IGNORECASE,
)

_CURRENCY_TO_USD = {"USD": 1.0, "CAD": 0.73, "GBP": 1.27, "EUR": 1.08, "AUD": 0.65}


@dataclass
class NormalizedJob:
    url_hash: str
    ats_provider: str
    ats_external_id: str | None
    company: str
    role: str
    description: str
    apply_url: str
    location: str = ""
    country_code: str = ""
    work_mode: str = WorkMode.UNKNOWN.value
    required_skills: list[str] = field(default_factory=list)
    custom_questions: list[str] = field(default_factory=list)
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    salary_interval: str = "yearly"
    normalized_annual_usd_min: int | None = None
    requires_citizenship_or_clearance: bool = False
    posted_at: datetime | None = None


def strip_html(raw: str) -> str:
    text = _TAG_RE.sub(" ", html.unescape(raw or ""))
    return re.sub(r"\s+", " ", text).strip()


def compute_url_hash(url: str) -> str:
    canonical = url.strip().rstrip("/").lower()
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


def infer_work_mode(location: str, description: str) -> str:
    combined = f"{location} {description[:800]}".lower()
    if "remote" in combined and "hybrid" not in location.lower():
        return WorkMode.REMOTE.value
    if "hybrid" in combined:
        return WorkMode.HYBRID.value
    if location.strip():
        return WorkMode.ONSITE.value
    return WorkMode.UNKNOWN.value


def infer_country_code(location: str) -> str:
    low = location.lower()
    if any(k in low for k in ("canada", ", bc", ", on", ", ab", ", qc", "vancouver", "toronto", "montreal")):
        return "CA"
    if any(k in low for k in ("united kingdom", "london", ", uk")):
        return "GB"
    if any(k in low for k in ("germany", "berlin", "munich", "france", "paris", "europe", "eu")):
        return "EU"
    if any(k in low for k in ("united states", "usa", ", ca", ", ny", ", wa", ", tx", "san francisco", "new york", "seattle", "austin")):
        return "US"
    if "remote" in low:
        return "REMOTE"
    return ""


def parse_salary_from_text(text: str) -> tuple[float | None, float | None, str, int | None]:
    m = _SALARY_RE.search(text or "")
    if not m:
        return None, None, "", None
    prefix, low_s, _, high_s = m.groups()
    try:
        low = float(low_s.replace(",", ""))
        high = float(high_s.replace(",", ""))
    except ValueError:
        return None, None, "", None
    if low < 20_000:
        return None, None, "", None
    p = (prefix or "$").upper()
    currency = "CAD" if "CA" in p or "C$" in p else ("GBP" if "£" in p else ("EUR" if "€" in p else "USD"))
    usd_min = int(low * _CURRENCY_TO_USD.get(currency, 1.0))
    return low, high, currency, usd_min


async def collect_greenhouse_board(company: str, board_slug: str) -> list[NormalizedJob]:
    """Fetch open postings from Greenhouse's public Job Board API."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_slug}/jobs"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url, params={"content": "true"})
        if resp.status_code != 200:
            return []
        data = resp.json()

    jobs: list[NormalizedJob] = []
    for item in data.get("jobs", []):
        apply_url = item.get("absolute_url") or ""
        if not apply_url:
            continue
        desc = strip_html(item.get("content") or "")
        loc = (item.get("location") or {}).get("name") or ""
        sal_min, sal_max, curr, usd_min = parse_salary_from_text(desc)
        skills = [s for s, _ in extract_known_skills(desc)]
        updated = item.get("updated_at")
        posted_at = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else datetime.now(UTC)
        jobs.append(
            NormalizedJob(
                url_hash=compute_url_hash(apply_url),
                ats_provider=ATSProvider.GREENHOUSE.value,
                ats_external_id=str(item.get("id", "")),
                company=company,
                role=item.get("title") or "Untitled Role",
                description=desc[:12000],
                apply_url=apply_url,
                location=loc,
                country_code=infer_country_code(loc),
                work_mode=infer_work_mode(loc, desc),
                required_skills=skills,
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=curr,
                normalized_annual_usd_min=usd_min,
                requires_citizenship_or_clearance=bool(_CLEARANCE_RE.search(desc)),
                posted_at=posted_at,
            )
        )
    return jobs


async def collect_lever_board(company: str, board_slug: str) -> list[NormalizedJob]:
    """Fetch open postings from Lever's public Postings API."""
    url = f"https://api.lever.co/v0/postings/{board_slug}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url, params={"mode": "json"})
        if resp.status_code != 200:
            return []
        items = resp.json()

    jobs: list[NormalizedJob] = []
    for item in items if isinstance(items, list) else []:
        apply_url = item.get("hostedUrl") or item.get("applyUrl") or ""
        if not apply_url:
            continue
        desc = strip_html(item.get("descriptionPlain") or item.get("description") or "")
        cats = item.get("categories") or {}
        loc = cats.get("location") or ""
        sal_min, sal_max, curr, usd_min = parse_salary_from_text(desc)
        created_ms = item.get("createdAt")
        posted_at = (
            datetime.fromtimestamp(created_ms / 1000, tz=UTC)
            if isinstance(created_ms, (int, float))
            else datetime.now(UTC)
        )
        jobs.append(
            NormalizedJob(
                url_hash=compute_url_hash(apply_url),
                ats_provider=ATSProvider.LEVER.value,
                ats_external_id=str(item.get("id", "")),
                company=company,
                role=item.get("text") or "Untitled Role",
                description=desc[:12000],
                apply_url=apply_url,
                location=loc,
                country_code=infer_country_code(loc),
                work_mode=infer_work_mode(loc, desc),
                required_skills=[s for s, _ in extract_known_skills(desc)],
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=curr,
                normalized_annual_usd_min=usd_min,
                requires_citizenship_or_clearance=bool(_CLEARANCE_RE.search(desc)),
                posted_at=posted_at,
            )
        )
    return jobs


async def collect_ashby_board(company: str, board_slug: str) -> list[NormalizedJob]:
    """Fetch open postings from Ashby's public Job Board JSON API."""
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board_slug}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url, params={"includeCompensation": "true"})
        if resp.status_code != 200:
            return []
        data = resp.json()

    jobs: list[NormalizedJob] = []
    for item in data.get("jobs", []):
        apply_url = item.get("applyUrl") or item.get("jobUrl") or ""
        if not apply_url:
            continue
        desc = strip_html(item.get("descriptionPlain") or item.get("descriptionHtml") or "")
        loc = item.get("location") or ""
        is_remote = bool(item.get("isRemote"))
        work_mode = WorkMode.REMOTE.value if is_remote else infer_work_mode(loc, desc)
        sal_min, sal_max, curr, usd_min = parse_salary_from_text(desc)
        published = item.get("publishedAt")
        posted_at = (
            datetime.fromisoformat(published.replace("Z", "+00:00"))
            if isinstance(published, str) and published
            else datetime.now(UTC)
        )
        jobs.append(
            NormalizedJob(
                url_hash=compute_url_hash(apply_url),
                ats_provider=ATSProvider.ASHBY.value,
                ats_external_id=str(item.get("id", "")),
                company=company,
                role=item.get("title") or "Untitled Role",
                description=desc[:12000],
                apply_url=apply_url,
                location=loc or ("Remote" if is_remote else ""),
                country_code=infer_country_code(loc or ("Remote" if is_remote else "")),
                work_mode=work_mode,
                required_skills=[s for s, _ in extract_known_skills(desc)],
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=curr,
                normalized_annual_usd_min=usd_min,
                requires_citizenship_or_clearance=bool(_CLEARANCE_RE.search(desc)),
                posted_at=posted_at,
            )
        )
    return jobs


LIVE_BOARD_PRESETS: list[tuple[str, str, str]] = [
    ("Stripe", ATSProvider.GREENHOUSE.value, "stripe"),
    ("Anthropic", ATSProvider.GREENHOUSE.value, "anthropic"),
    ("Cloudflare", ATSProvider.GREENHOUSE.value, "cloudflare"),
    ("Discord", ATSProvider.GREENHOUSE.value, "discord"),
    ("Figma", ATSProvider.GREENHOUSE.value, "figma"),
    ("Databricks", ATSProvider.GREENHOUSE.value, "databricks"),
    ("Linear", ATSProvider.ASHBY.value, "linear"),
    ("Ramp", ATSProvider.ASHBY.value, "ramp"),
]

_CA_LOC_MARKERS = (
    "canada", "vancouver", "burnaby", "toronto", "montreal", "ottawa", "calgary",
    "waterloo", ", bc", ", on", ", ab", ", qc",
)
_UK_LOC_MARKERS = ("united kingdom", "london", ", uk", "manchester", "edinburgh")


def _detect_indeed_country(location: str) -> str:
    low = (location or "").lower()
    if any(m in low for m in _CA_LOC_MARKERS):
        return "canada"
    if any(m in low for m in _UK_LOC_MARKERS):
        return "uk"
    return "usa"


def _detect_ats_from_url(url: str, site: str) -> str:
    u = (url or "").lower()
    if "greenhouse.io" in u:
        return ATSProvider.GREENHOUSE.value
    if "lever.co" in u:
        return ATSProvider.LEVER.value
    if "ashbyhq.com" in u:
        return ATSProvider.ASHBY.value
    if "myworkdayjobs.com" in u or "workday" in u:
        return ATSProvider.WORKDAY.value
    if "linkedin.com" in u or site == "linkedin":
        return ATSProvider.LINKEDIN_EASY.value
    if "indeed.com" in u or site == "indeed":
        return ATSProvider.INDEED.value
    return ATSProvider.DIRECT.value


async def collect_jobspy_live(
    search_term: str,
    location: str = "",
    results_wanted: int = 20,
    offset: int = 0,
) -> list[NormalizedJob]:
    """Run live multi-board search (Indeed + LinkedIn) off the event loop via python-jobspy."""
    import pandas as pd
    from jobspy import scrape_jobs

    country = _detect_indeed_country(location)
    loc_arg = location.strip() or "Remote"

    def _scrape_sync() -> pd.DataFrame:
        sites = ["indeed", "linkedin"]
        try:
            return scrape_jobs(
                site_name=sites,
                search_term=search_term,
                location=loc_arg,
                results_wanted=results_wanted,
                offset=offset,
                country_indeed=country,
                linkedin_fetch_description=False,
            )
        except Exception:
            frames: list[pd.DataFrame] = []
            for s in sites:
                try:
                    df = scrape_jobs(
                        site_name=[s],
                        search_term=search_term,
                        location=loc_arg,
                        results_wanted=results_wanted,
                        offset=offset,
                        country_indeed=country,
                        linkedin_fetch_description=False,
                    )
                    if df is not None and not df.empty:
                        frames.append(df)
                except Exception:
                    continue
            return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    df = await asyncio.to_thread(_scrape_sync)
    if df is None or df.empty:
        return []

    def _clean_str(val: object) -> str:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""
        s = str(val).strip()
        return "" if s.lower() in {"nan", "none"} else s

    def _clean_float(val: object) -> float | None:
        try:
            f = float(val)  # type: ignore[arg-type]
            return None if pd.isna(f) else f
        except (TypeError, ValueError):
            return None

    jobs: list[NormalizedJob] = []
    for _, row in df.iterrows():
        apply_url = _clean_str(row.get("job_url_direct")) or _clean_str(row.get("job_url"))
        title = _clean_str(row.get("title"))
        if not apply_url or not title:
            continue
        company = _clean_str(row.get("company")) or "Company"
        loc = _clean_str(row.get("location")) or loc_arg
        desc = strip_html(_clean_str(row.get("description")))
        site = _clean_str(row.get("site")).lower()

        sal_min = _clean_float(row.get("min_amount"))
        sal_max = _clean_float(row.get("max_amount"))
        curr = _clean_str(row.get("currency")).upper()
        usd_min: int | None = None
        if sal_min and sal_min >= 20_000:
            usd_min = int(sal_min * _CURRENCY_TO_USD.get(curr or "USD", 1.0))
        elif desc:
            sal_min, sal_max, curr, usd_min = parse_salary_from_text(desc)

        is_remote = bool(row.get("is_remote")) if not pd.isna(row.get("is_remote")) else False
        work_mode = WorkMode.REMOTE.value if is_remote else infer_work_mode(loc, desc)

        posted_raw = row.get("date_posted")
        posted_at = datetime.now(UTC)
        if posted_raw is not None and not (isinstance(posted_raw, float) and pd.isna(posted_raw)):
            try:
                posted_at = datetime.fromisoformat(str(posted_raw)[:10]).replace(tzinfo=UTC)
            except ValueError:
                pass

        jobs.append(
            NormalizedJob(
                url_hash=compute_url_hash(apply_url),
                ats_provider=_detect_ats_from_url(apply_url, site),
                ats_external_id=_clean_str(row.get("id")) or None,
                company=company,
                role=title,
                description=desc[:12000],
                apply_url=apply_url,
                location=loc,
                country_code=infer_country_code(loc),
                work_mode=work_mode,
                required_skills=[s for s, _ in extract_known_skills(f"{title} {desc}")],
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=curr,
                normalized_annual_usd_min=usd_min,
                requires_citizenship_or_clearance=bool(_CLEARANCE_RE.search(desc)),
                posted_at=posted_at,
            )
        )
    return jobs


async def verify_job_url_live(url: str) -> bool:
    """Lightweight pre-apply ghost-job liveness check (prevents burning credits on 404/closed roles)."""
    if not url.startswith(("http://", "https://")):
        return False
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            resp = await client.head(url)
            if resp.status_code == 405:
                resp = await client.get(url)
            return 200 <= resp.status_code < 400
    except Exception:
        return False
