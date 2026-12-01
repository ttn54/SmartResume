"""Multi-template Resume & Cover Letter renderer: HTML, ATS-selectable PDF, DOCX, TXT."""

from __future__ import annotations

import io
import re
from typing import Literal

from docx import Document
from docx.shared import Inches, Pt
from fpdf import FPDF
from jinja2 import BaseLoader, Environment
from markupsafe import Markup, escape

from smartresume.domain.experience import TailoredResumePayload

_MD_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def _scrub_em_dash(text: str) -> str:
    if "\u2014" not in (text or ""):
        return text
    return re.sub(r"\s*\u2014\s*", " - ", text)


def _mdbold_html(text: str) -> Markup:
    escaped = str(escape(_scrub_em_dash(text)))
    return Markup(_MD_BOLD_RE.sub(r"<strong>\1</strong>", escaped))


def _clean_url_display(url: str) -> tuple[str, str]:
    """Return (clean_label_without_scheme, full_https_href) for contact links."""
    raw = (url or "").strip()
    if not raw:
        return "", ""
    href = raw if re.match(r"^https?://", raw, re.I) else f"https://{raw}"
    label = re.sub(r"^https?://(?:www\.)?", "", href, flags=re.I).rstrip("/")
    return label, href


def _contact_items(contact: dict[str, str]) -> list[tuple[str, str | None]]:
    """Build contact bar items in exact order: Location | Phone | Email | LinkedIn | GitHub | Portfolio."""
    items: list[tuple[str, str | None]] = []
    loc = re.sub(r",(?=[A-Za-z])", ", ", (contact.get("location") or "").strip())
    phone = (contact.get("phone") or "").strip()
    email = (contact.get("email") or "").strip()
    if loc:
        items.append((loc, None))
    if phone:
        items.append((phone, None))
    if email:
        items.append((email, f"mailto:{email}"))
    for key in ("linkedin_url", "github_url", "portfolio_url"):
        label, href = _clean_url_display(contact.get(key, ""))
        if label:
            items.append((label, href))
    return items


def _format_project_title(name: str, url: str) -> str:
    if not url:
        return name
    clean_url, _ = _clean_url_display(url)
    if clean_url.lower().startswith("github.com/"):
        clean_url = "GitHub"
    return f"{name} - {clean_url}" if "(" in name else f"{name} ({clean_url})"


def _format_gpa(gpa: str) -> str:
    clean = (gpa or "").strip()
    if not clean:
        return ""
    if "%" in clean:
        return f"Academic Average: {clean}"
    return f"GPA: {clean}"


def _section_titles(domain: str) -> dict[str, str]:
    """Return industry-authentic resume section headings for any domain."""
    d = (domain or "general").lower()
    if d in {"swe", "data_ml", "hardware_ce"}:
        return {
            "skills": "Technical Skills",
            "experience": "Experience",
            "projects": "Technical Projects",
        }
    if d == "research":
        return {
            "skills": "Research & Laboratory Skills",
            "experience": "Research & Clinical Experience",
            "projects": "Leadership & Community Involvement",
        }
    if d == "healthcare":
        return {
            "skills": "Clinical Skills & Competencies",
            "experience": "Clinical & Healthcare Experience",
            "projects": "Community & Leadership",
        }
    if d == "finance":
        return {
            "skills": "Financial & Technical Skills",
            "experience": "Professional Experience",
            "projects": "Leadership & Extracurriculars",
        }
    if d == "consulting":
        return {
            "skills": "Skills & Competencies",
            "experience": "Professional Experience",
            "projects": "Leadership & Activities",
        }
    if d == "retail_ops":
        return {
            "skills": "Skills & Competencies",
            "experience": "Experience",
            "projects": "Volunteer & Community",
        }
    return {
        "skills": "Skills & Competencies",
        "experience": "Experience",
        "projects": "Projects & Leadership",
    }

TemplateName = Literal["latex_swe", "harvard", "modern", "classic"]

_TEMPLATE_STYLES: dict[str, dict[str, str]] = {
    "latex_swe": {
        "font": "'Georgia', 'Times New Roman', serif",
        "accent": "#0f172a",
        "header_align": "center",
        "border": "1.5px solid #0f172a",
        "header_bg": "transparent",
        "header_pad": "0",
        "header_border": "none",
        "header_radius": "0",
        "h1_size": "20pt",
        "h2_variant": "normal",
        "h2_bg": "transparent",
        "h2_pad": "0 0 2px 0",
        "top_bar": "none",
    },
    "harvard": {
        "font": "'Times New Roman', Times, serif",
        "accent": "#111111",
        "header_align": "center",
        "border": "2.5px double #111111",
        "header_bg": "transparent",
        "header_pad": "0 0 10px 0",
        "header_border": "border-bottom: 3px double #111111;",
        "header_radius": "0",
        "h1_size": "21pt",
        "h2_variant": "small-caps",
        "h2_bg": "transparent",
        "h2_pad": "0 0 3px 0",
        "top_bar": "none",
    },
    "modern": {
        "font": "'Outfit', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif",
        "accent": "#4F46E5",
        "header_align": "left",
        "border": "2px solid #4F46E5",
        "header_bg": "#EEF2FF",
        "header_pad": "14px 18px",
        "header_border": "border-left: 5px solid #4F46E5;",
        "header_radius": "8px",
        "h1_size": "21pt",
        "h2_variant": "normal",
        "h2_bg": "#F8FAFC",
        "h2_pad": "3px 8px",
        "top_bar": "none",
    },
    "classic": {
        "font": "'Helvetica Neue', Arial, sans-serif",
        "accent": "#334155",
        "header_align": "left",
        "border": "1px solid #CBD5E1",
        "header_bg": "transparent",
        "header_pad": "0 0 10px 0",
        "header_border": "border-bottom: 2px solid #334155;",
        "header_radius": "0",
        "h1_size": "19pt",
        "h2_variant": "normal",
        "h2_bg": "transparent",
        "h2_pad": "0 0 2px 0",
        "top_bar": "4px solid #334155",
    },
}

_RESUME_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="color-scheme" content="light" />
<title>{{ contact.full_name or 'Resume' }} - SmartResume</title>
<style>
  @page { size: letter; margin: 0.42in 0.48in; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { background: #ffffff; color: #111827; }
  body {
    font-family: {{ style.font }};
    font-size: 9.8pt;
    line-height: 1.4;
    max-width: 816px;
    min-height: 1056px;
    margin: 0 auto;
    padding: 34px 44px;
    border-top: {{ style.top_bar }};
  }
  header {
    text-align: {{ style.header_align }};
    margin-bottom: 12px;
    background: {{ style.header_bg }};
    padding: {{ style.header_pad }};
    border-radius: {{ style.header_radius }};
    {{ style.header_border }}
  }
  h1 { font-size: {{ style.h1_size }}; color: {{ style.accent }}; letter-spacing: -0.02em; }
  .contact { font-size: 9pt; color: #475569; margin-top: 3px; }
  .contact a { color: inherit; text-decoration: none; border-bottom: 1px solid #cbd5e1; }
  .contact a:hover { color: {{ style.accent }}; border-bottom-color: {{ style.accent }}; }
  section { margin-top: 11px; }
  h2 {
    font-size: 10.2pt;
    text-transform: uppercase;
    font-variant: {{ style.h2_variant }};
    letter-spacing: 0.06em;
    color: {{ style.accent }};
    border-bottom: {{ style.border }};
    background: {{ style.h2_bg }};
    padding: {{ style.h2_pad }};
    margin-bottom: 6px;
  }
  .entry { margin-bottom: 8px; }
  .entry-head { display: flex; justify-content: space-between; gap: 12px; font-weight: 700; }
  .entry-head .date { font-weight: 500; font-style: italic; color: #334155; white-space: nowrap; }
  .entry-head .meta { font-weight: 400; font-style: italic; color: #475569; }
  .entry-sub { display: flex; justify-content: space-between; font-size: 9.2pt; color: #475569; font-style: italic; }
  ul { margin-left: 17px; margin-top: 3px; }
  li { margin-bottom: 2.5px; }
  .skills-row { margin-bottom: 3px; }
  @media print {
    body { padding: 0; min-height: auto; max-width: none; }
  }
</style>
</head>
<body>
  <header>
    <h1>{{ contact.full_name or 'Candidate Name' }}</h1>
    <div class="contact">
      {%- for label, href in contact_items -%}
        {%- if not loop.first %} | {% endif -%}
        {%- if href -%}<a href="{{ href }}" target="_blank" rel="noreferrer">{{ label }}</a>{%- else -%}{{ label }}{%- endif -%}
      {%- endfor -%}
    </div>
  </header>

  {% if resume.tailored_summary %}
  <section>
    <h2>Summary</h2>
    <p>{{ resume.tailored_summary | mdbold }}</p>
  </section>
  {% endif %}

  {% if not resume.experiences and resume.educations %}
  <section>
    <h2>Education</h2>
    {% for edu in resume.educations %}
    <div class="entry">
      <div class="entry-head"><span>{{ edu.institution }}</span><span class="date">{{ edu.start_date }}{% if edu.end_date %} – {{ edu.end_date }}{% endif %}</span></div>
      <div class="entry-sub"><span>{{ edu.degree }}{% if edu.gpa %} - {{ edu.gpa | fmtgpa }}{% endif %}</span><span>{{ edu.location }}</span></div>
      {% if edu.coursework %}
      <ul><li><strong>Relevant Coursework:</strong> {{ edu.coursework | join(', ') }}</li></ul>
      {% endif %}
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if resume.skills_by_category %}
  <section>
    <h2>{{ headings.skills }}</h2>
    {% for cat, items in resume.skills_by_category.items() %}
    <div class="skills-row"><strong>{{ cat }}:</strong> {{ items | join(', ') }}</div>
    {% endfor %}
  </section>
  {% endif %}

  {% if resume.experiences %}
  <section>
    <h2>{{ headings.experience }}</h2>
    {% for exp in resume.experiences %}
    <div class="entry">
      <div class="entry-head"><span>{{ exp.title }}</span><span class="date">{{ exp.start_date }}{% if exp.end_date %} – {{ exp.end_date }}{% endif %}</span></div>
      {% if exp.company or exp.location %}<div class="entry-sub"><span>{{ exp.company }}</span><span>{{ exp.location }}</span></div>{% endif %}
      <ul>
        {% for b in exp.bullets %}<li>{{ b.text | mdbold }}</li>{% endfor %}
      </ul>
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if resume.projects %}
  <section>
    <h2>{{ headings.projects }}</h2>
    {% for proj in resume.projects %}
    <div class="entry">
      <div class="entry-head">
        <span>{{ proj.name }}{% if proj.url %} <span class="meta">{% set disp_url = 'GitHub' if 'github.com/' in proj.url.lower() else proj.url.replace('https://', '').replace('http://', '') %}{% if '(' in proj.name %}- <a href="{{ proj.url if proj.url.startswith('http') else 'https://' + proj.url }}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:none;">{{ disp_url }}</a>{% else %}(<a href="{{ proj.url if proj.url.startswith('http') else 'https://' + proj.url }}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:none;">{{ disp_url }}</a>){% endif %}</span>{% endif %}{% if proj.tech_stack and is_tech_domain %} | <span class="meta">{{ proj.tech_stack | join(', ') }}</span>{% endif %}</span>
        <span class="date">{{ proj.date }}</span>
      </div>
      <ul>
        {% for b in proj.bullets %}<li>{{ b.text | mdbold }}</li>{% endfor %}
      </ul>
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if resume.experiences and resume.educations %}
  <section>
    <h2>Education</h2>
    {% for edu in resume.educations %}
    <div class="entry">
      <div class="entry-head"><span>{{ edu.institution }}</span><span class="date">{{ edu.start_date }}{% if edu.end_date %} – {{ edu.end_date }}{% endif %}</span></div>
      <div class="entry-sub"><span>{{ edu.degree }}{% if edu.gpa %} - {{ edu.gpa | fmtgpa }}{% endif %}</span><span>{{ edu.location }}</span></div>
      {% if edu.coursework %}
      <ul><li><strong>Relevant Coursework:</strong> {{ edu.coursework | join(', ') }}</li></ul>
      {% endif %}
    </div>
    {% endfor %}
  </section>
  {% endif %}
</body>
</html>
"""

_jinja = Environment(loader=BaseLoader(), autoescape=True)
_jinja.filters["mdbold"] = _mdbold_html
_jinja.filters["fmtgpa"] = _format_gpa


def _ascii_safe(text: str) -> str:
    """Normalize unicode dashes/bullets for core PDF Latin-1 fonts."""
    return (
        text.replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2022", "-")
        .encode("latin-1", errors="ignore")
        .decode("latin-1")
    )


def render_resume_html(
    contact: dict[str, str],
    resume: TailoredResumePayload,
    template_name: str = "latex_swe",
    style_options: dict[str, object] | None = None,
) -> str:
    style = dict(_TEMPLATE_STYLES.get(template_name, _TEMPLATE_STYLES["latex_swe"]))
    opts = style_options or {}
    accent = str(opts.get("accent_color") or "").strip()
    if accent and re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        style["accent"] = accent
        if template_name == "modern":
            style["border"] = f"2px solid {accent}"
            style["header_border"] = f"border-left: 5px solid {accent};"
        elif template_name == "classic":
            style["top_bar"] = f"4px solid {accent}"
            style["header_border"] = f"border-bottom: 2px solid {accent};"
        else:
            style["border"] = f"1.5px solid {accent}"

    effective_resume = resume
    if opts.get("show_summary") is False:
        effective_resume = resume.model_copy(update={"tailored_summary": ""})

    contact_items = _contact_items(contact)
    headings = _section_titles(effective_resume.domain_detected)
    tpl = _jinja.from_string(_RESUME_HTML_TEMPLATE)
    return _scrub_em_dash(
        tpl.render(
            contact=contact,
            contact_items=contact_items,
            resume=effective_resume,
            style=style,
            headings=headings,
            is_tech_domain=(effective_resume.domain_detected in {"swe", "data_ml", "hardware_ce"}),
        )
    )


def _strip_md(text: str) -> str:
    return _scrub_em_dash(_MD_BOLD_RE.sub(r"\1", text))


def render_resume_txt(contact: dict[str, str], resume: TailoredResumePayload) -> bytes:
    lines: list[str] = [contact.get("full_name", "Candidate Name").upper()]
    lines.append(" | ".join(label for label, _ in _contact_items(contact)))
    lines.append("")

    if resume.tailored_summary:
        lines.extend(["SUMMARY", _strip_md(resume.tailored_summary), ""])

    headings = _section_titles(resume.domain_detected)

    def _emit_edu() -> None:
        if resume.educations:
            lines.append("EDUCATION")
            for edu in resume.educations:
                gpa = f" | {_format_gpa(edu.gpa)}" if edu.gpa else ""
                lines.append(f"{edu.institution} - {edu.degree}{gpa} ({edu.start_date} - {edu.end_date})")
                if edu.coursework:
                    lines.append(f"  - Relevant Coursework: {', '.join(edu.coursework)}")
            lines.append("")

    if not resume.experiences:
        _emit_edu()

    if resume.skills_by_category:
        lines.append(headings["skills"].upper())
        for cat, items in resume.skills_by_category.items():
            lines.append(f"  {cat}: {', '.join(items)}")
        lines.append("")

    if resume.experiences:
        lines.append(headings["experience"].upper())
        for exp in resume.experiences:
            lines.append(f"{exp.title} - {exp.company} ({exp.start_date} - {exp.end_date})")
            for b in exp.bullets:
                lines.append(f"  - {_strip_md(b.text)}")
            lines.append("")

    if resume.projects:
        lines.append(headings["projects"].upper())
        for proj in resume.projects:
            tech = f" [{', '.join(proj.tech_stack)}]" if (proj.tech_stack and resume.domain_detected in {"swe", "data_ml", "hardware_ce"}) else ""
            lines.append(f"{_format_project_title(proj.name, proj.url)}{tech} ({proj.date})")
            for b in proj.bullets:
                lines.append(f"  - {_strip_md(b.text)}")
            lines.append("")

    if resume.experiences:
        _emit_edu()

    return _scrub_em_dash("\n".join(lines)).encode("utf-8")


def render_resume_docx(contact: dict[str, str], resume: TailoredResumePayload) -> bytes:
    doc = Document()
    title = doc.add_heading(contact.get("full_name") or "Candidate Name", level=0)
    for run in title.runs:
        run.font.size = Pt(18)

    p_contact = doc.add_paragraph(" | ".join(label for label, _ in _contact_items(contact)))
    if p_contact.runs:
        p_contact.runs[0].font.size = Pt(9.5)

    if resume.tailored_summary:
        doc.add_heading("Summary", level=1)
        doc.add_paragraph(_strip_md(resume.tailored_summary))

    headings = _section_titles(resume.domain_detected)

    def _emit_edu_docx() -> None:
        if resume.educations:
            doc.add_heading("Education", level=1)
            for edu in resume.educations:
                gpa = f" - {_format_gpa(edu.gpa)}" if edu.gpa else ""
                doc.add_paragraph(f"{edu.institution} - {edu.degree}{gpa} ({edu.start_date} – {edu.end_date})")
                if edu.coursework:
                    doc.add_paragraph(f"Relevant Coursework: {', '.join(edu.coursework)}", style="List Bullet")

    if not resume.experiences:
        _emit_edu_docx()

    if resume.skills_by_category:
        doc.add_heading(headings["skills"], level=1)
        for cat, items in resume.skills_by_category.items():
            p = doc.add_paragraph()
            r_cat = p.add_run(f"{cat}: ")
            r_cat.bold = True
            p.add_run(", ".join(items))

    if resume.experiences:
        doc.add_heading(headings["experience"], level=1)
        for exp in resume.experiences:
            p = doc.add_paragraph()
            r = p.add_run(_scrub_em_dash(f"{exp.title} - {exp.company}  ({exp.start_date} – {exp.end_date})"))
            r.bold = True
            for b in exp.bullets:
                doc.add_paragraph(_strip_md(b.text), style="List Bullet")

    if resume.projects:
        doc.add_heading(headings["projects"], level=1)
        for proj in resume.projects:
            p = doc.add_paragraph()
            tech = f" | {', '.join(proj.tech_stack)}" if (proj.tech_stack and resume.domain_detected in {"swe", "data_ml", "hardware_ce"}) else ""
            r = p.add_run(_scrub_em_dash(f"{_format_project_title(proj.name, proj.url)}{tech}  ({proj.date})"))
            r.bold = True
            for b in proj.bullets:
                doc.add_paragraph(_strip_md(b.text), style="List Bullet")

    if resume.experiences:
        _emit_edu_docx()

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _build_pdf_with_density(
    contact: dict[str, str],
    resume: TailoredResumePayload,
    template_name: str,
    *,
    margin_x: float,
    margin_y: float,
    name_pt: float,
    section_pt: float,
    head_pt: float,
    body_pt: float,
    line_h: float,
    sec_gap: float,
    entry_gap: float,
    bullet_gap: float,
) -> tuple[bytes, int, float]:
    """Render one pass of the PDF and return (pdf_bytes, page_count, final_y_pt)."""
    pdf = FPDF(orientation="P", unit="pt", format="Letter")
    pdf.set_auto_page_break(auto=True, margin=margin_y)
    pdf.set_margins(margin_x, margin_y, margin_x)
    pdf.add_page()

    use_serif = template_name in {"latex_swe", "harvard"}
    font_family = "Times" if use_serif else "Helvetica"
    accent_map = {
        "latex_swe": (15, 23, 42),
        "harvard": (17, 17, 17),
        "modern": (79, 70, 229),
        "classic": (51, 65, 85),
    }
    accent = accent_map.get(template_name, (15, 23, 42))

    # Top visual cue for Classic template
    if template_name == "classic":
        pdf.set_fill_color(*accent)
        pdf.rect(0, 0, pdf.w, 6, style="F")

    # Modern Indigo tinted header banner with left accent stripe
    if template_name == "modern":
        box_y = pdf.get_y() - 4
        box_h = name_pt + line_h + 14
        pdf.set_fill_color(238, 242, 255)
        pdf.rect(pdf.l_margin, box_y, pdf.epw, box_h, style="F")
        pdf.set_fill_color(*accent)
        pdf.rect(pdf.l_margin, box_y, 4, box_h, style="F")
        pdf.set_xy(pdf.l_margin + 12, box_y + 5)

    # Header: Candidate Name + Pipe-Separated Contact Bar
    pdf.set_text_color(*accent)
    pdf.set_font(font_family, "B", name_pt)
    pdf.cell(
        0,
        name_pt + 2,
        _ascii_safe(contact.get("full_name") or "Candidate Name"),
        new_x="LMARGIN",
        new_y="NEXT",
        align="C" if use_serif else "L",
    )

    c_items = _contact_items(contact)
    pdf.set_text_color(51, 65, 85)
    contact_pt = max(8.2, body_pt - 0.5)
    pdf.set_font(font_family, "", contact_pt)
    sep = "  |  "
    sep_w = pdf.get_string_width(sep)
    total_w = sum(pdf.get_string_width(_ascii_safe(lbl)) for lbl, _ in c_items) + sep_w * max(0, len(c_items) - 1)
    if use_serif:
        start_x = pdf.l_margin + max(0.0, (pdf.epw - total_w) / 2.0)
    elif template_name == "modern":
        start_x = pdf.l_margin + 12
    else:
        start_x = pdf.l_margin
    pdf.set_x(start_x)
    for idx_c, (lbl, href) in enumerate(c_items):
        if idx_c > 0:
            pdf.cell(sep_w, line_h, sep)
        safe_lbl = _ascii_safe(lbl)
        w_lbl = pdf.get_string_width(safe_lbl)
        if href:
            pdf.cell(w_lbl, line_h, safe_lbl, link=href)
        else:
            pdf.cell(w_lbl, line_h, safe_lbl)
    pdf.ln(line_h)
    if template_name == "harvard":
        y_hdr = pdf.get_y() + 2
        pdf.set_draw_color(*accent)
        pdf.set_line_width(1.2)
        pdf.line(pdf.l_margin, y_hdr, pdf.w - pdf.r_margin, y_hdr)
        pdf.set_line_width(0.4)
        pdf.line(pdf.l_margin, y_hdr + 2.5, pdf.w - pdf.r_margin, y_hdr + 2.5)
        pdf.ln(5)
    elif template_name == "classic":
        y_hdr = pdf.get_y() + 2
        pdf.set_draw_color(*accent)
        pdf.set_line_width(1.4)
        pdf.line(pdf.l_margin, y_hdr, pdf.w - pdf.r_margin, y_hdr)
        pdf.ln(4)
    elif template_name == "modern":
        pdf.ln(6)
    pdf.ln(sec_gap)

    def _section_heading(label: str) -> None:
        pdf.set_x(pdf.l_margin)
        if template_name == "modern":
            y_box = pdf.get_y()
            pdf.set_fill_color(248, 250, 252)
            pdf.rect(pdf.l_margin, y_box, pdf.epw, section_pt + 4, style="F")
        pdf.set_text_color(*accent)
        pdf.set_font(font_family, "B", section_pt)
        pdf.cell(0, section_pt + 3, label.upper(), new_x="LMARGIN", new_y="NEXT")
        y = pdf.get_y()
        if template_name == "classic":
            pdf.set_draw_color(203, 213, 225)
            pdf.set_line_width(0.8)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        elif template_name == "harvard":
            pdf.set_draw_color(*accent)
            pdf.set_line_width(0.9)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.set_line_width(0.35)
            pdf.line(pdf.l_margin, y + 1.8, pdf.w - pdf.r_margin, y + 1.8)
        else:
            pdf.set_draw_color(*accent)
            pdf.set_line_width(1.2 if template_name == "modern" else 0.8)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(max(3.0, sec_gap * 0.65))
        pdf.set_text_color(15, 23, 42)

    def _fit_text(text: str, max_w: float) -> str:
        s = _ascii_safe(text)
        if pdf.get_string_width(s) <= max_w:
            return s
        while len(s) > 8 and pdf.get_string_width(s + "...") > max_w:
            s = s[:-3].rstrip(" ,|-")
        return s + "..."

    def _header_row(left_bold: str, left_italic: str, right_text: str) -> None:
        pdf.set_x(pdf.l_margin)
        right_safe = _ascii_safe(right_text)
        pdf.set_font(font_family, "I" if use_serif else "", max(8.2, head_pt - 0.5))
        right_w = min(145.0, pdf.get_string_width(right_safe) + 8.0) if right_safe else 0.0
        left_w = max(120.0, pdf.epw - right_w - (6.0 if right_safe else 0.0))
        y_start = pdf.get_y()
        row_h = head_pt + 2.8

        pdf.set_font(font_family, "B", head_pt)
        bold_txt = _fit_text(left_bold, left_w)
        bold_w = min(left_w, pdf.get_string_width(bold_txt) + 2.0)
        pdf.cell(bold_w, row_h, bold_txt, align="L")

        if left_italic and (left_w - bold_w) > 36.0:
            pdf.set_font(font_family, "I", max(8.0, head_pt - 0.6))
            rem_w = left_w - bold_w
            ital_txt = _fit_text(f" | {left_italic}", rem_w)
            pdf.cell(rem_w, row_h, ital_txt, align="L")

        if right_safe:
            pdf.set_xy(pdf.w - pdf.r_margin - right_w, y_start)
            pdf.set_font(font_family, "I" if use_serif else "", max(8.2, head_pt - 0.5))
            pdf.cell(right_w, row_h, right_safe, align="R", new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(row_h)

    def _sub_row(left_italic: str, right_italic: str) -> None:
        if not left_italic and not right_italic:
            return
        pdf.set_x(pdf.l_margin)
        pdf.set_font(font_family, "I", max(8.0, body_pt - 0.2))
        right_safe = _ascii_safe(right_italic)
        right_w = min(135.0, pdf.get_string_width(right_safe) + 8.0) if right_safe else 0.0
        left_w = max(120.0, pdf.epw - right_w - (6.0 if right_safe else 0.0))
        left_safe = _fit_text(left_italic, left_w) if left_italic else ""
        pdf.cell(left_w, line_h, left_safe, align="L")
        if right_safe:
            pdf.set_x(pdf.w - pdf.r_margin - right_w)
            pdf.cell(right_w, line_h, right_safe, align="R", new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(line_h)

    def _bullet(text: str) -> None:
        pdf.set_x(pdf.l_margin + 10)
        pdf.set_font(font_family, "", body_pt)
        pdf.multi_cell(
            pdf.epw - 10,
            line_h,
            _ascii_safe(f"-  {text}"),
            markdown=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
        if bullet_gap > 0:
            pdf.ln(bullet_gap)

    def _render_education() -> None:
        if not resume.educations:
            return
        _section_heading("Education")
        for edu in resume.educations:
            date_str = f"{edu.start_date} - {edu.end_date}".strip(" -")
            _header_row(edu.institution, "", date_str)
            sub_left = f"{edu.degree}" + (f"  |  {_format_gpa(edu.gpa)}" if edu.gpa else "")
            _sub_row(sub_left, edu.location)
            if edu.coursework:
                _bullet(f"**Relevant Coursework:** {', '.join(edu.coursework[:8])}")
            pdf.ln(entry_gap * 0.65)
        pdf.ln(sec_gap * 0.55)

    if resume.tailored_summary:
        _section_heading("Summary")
        pdf.set_x(pdf.l_margin)
        pdf.set_font(font_family, "", body_pt)
        pdf.multi_cell(
            pdf.epw,
            line_h,
            _ascii_safe(resume.tailored_summary),
            markdown=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(sec_gap)

    if not resume.experiences:
        _render_education()

    headings = _section_titles(resume.domain_detected)

    if resume.skills_by_category:
        _section_heading(headings["skills"])
        for cat, items in resume.skills_by_category.items():
            pdf.set_x(pdf.l_margin)
            pdf.set_font(font_family, "", body_pt)
            pdf.multi_cell(
                pdf.epw,
                line_h,
                _ascii_safe(f"**{cat}:** {', '.join(items)}"),
                markdown=True,
                new_x="LMARGIN",
                new_y="NEXT",
            )
            if bullet_gap > 0:
                pdf.ln(bullet_gap * 0.6)
        pdf.ln(sec_gap)

    if resume.experiences:
        _section_heading(headings["experience"])
        for exp in resume.experiences:
            date_str = f"{exp.start_date} - {exp.end_date}".strip(" -")
            _header_row(exp.title, "", date_str)
            _sub_row(exp.company, exp.location)
            for b in exp.bullets:
                _bullet(b.text)
            pdf.ln(entry_gap)
        pdf.ln(sec_gap * 0.4)

    if resume.projects:
        _section_heading(headings["projects"])
        is_tech_domain = resume.domain_detected in {"swe", "data_ml", "hardware_ce"}
        for proj in resume.projects:
            if proj.url:
                clean_u, _ = _clean_url_display(proj.url)
                if clean_u.lower().startswith("github.com/"):
                    clean_u = "GitHub"
                title = f"{proj.name} - {clean_u}" if "(" in proj.name else f"{proj.name} ({clean_u})"
            else:
                title = proj.name
            tech = ", ".join(proj.tech_stack[:6]) if is_tech_domain else ""
            _header_row(title, tech, proj.date)
            for b in proj.bullets:
                _bullet(b.text)
            pdf.ln(entry_gap)
        pdf.ln(sec_gap * 0.4)

    if resume.experiences:
        _render_education()

    return bytes(pdf.output()), pdf.page_no(), float(pdf.get_y())


# Ordered from most spacious to tightest; US Letter height is 792pt.
_DENSITY_PROFILES: list[dict[str, float]] = [
    {"margin_x": 40.0, "margin_y": 34.0, "name_pt": 21.0, "section_pt": 10.8, "head_pt": 10.2, "body_pt": 10.0, "line_h": 13.8, "sec_gap": 7.5, "entry_gap": 5.5, "bullet_gap": 1.6},
    {"margin_x": 38.0, "margin_y": 31.0, "name_pt": 20.5, "section_pt": 10.6, "head_pt": 10.0, "body_pt": 9.8,  "line_h": 13.2, "sec_gap": 6.2, "entry_gap": 4.6, "bullet_gap": 1.2},
    {"margin_x": 36.0, "margin_y": 28.0, "name_pt": 20.0, "section_pt": 10.4, "head_pt": 9.8,  "body_pt": 9.5,  "line_h": 12.6, "sec_gap": 5.2, "entry_gap": 3.8, "bullet_gap": 0.8},
    {"margin_x": 34.0, "margin_y": 25.0, "name_pt": 19.0, "section_pt": 10.0, "head_pt": 9.5,  "body_pt": 9.2,  "line_h": 11.9, "sec_gap": 4.2, "entry_gap": 3.0, "bullet_gap": 0.4},
    {"margin_x": 32.0, "margin_y": 22.0, "name_pt": 18.0, "section_pt": 9.6,  "head_pt": 9.1,  "body_pt": 8.8,  "line_h": 11.2, "sec_gap": 3.2, "entry_gap": 2.4, "bullet_gap": 0.0},
    {"margin_x": 28.0, "margin_y": 20.0, "name_pt": 17.2, "section_pt": 9.2,  "head_pt": 8.8,  "body_pt": 8.4,  "line_h": 10.6, "sec_gap": 2.5, "entry_gap": 1.8, "bullet_gap": 0.0},
    {"margin_x": 25.0, "margin_y": 18.0, "name_pt": 16.5, "section_pt": 8.8,  "head_pt": 8.4,  "body_pt": 8.0,  "line_h": 10.0, "sec_gap": 2.0, "entry_gap": 1.4, "bullet_gap": 0.0},
]


def _trim_one_trailing_bullet(resume: TailoredResumePayload) -> TailoredResumePayload | None:
    """Drop the lowest-priority bullet (from projects first, then oldest experience) if still >1 page."""
    trimmed = resume.model_copy(deep=True)
    for proj in reversed(trimmed.projects):
        if len(proj.bullets) > 1:
            proj.bullets.pop()
            return trimmed
    if len(trimmed.projects) > 1 and trimmed.experiences:
        trimmed.projects.pop()
        return trimmed
    for exp in reversed(trimmed.experiences):
        if len(exp.bullets) > 2:
            exp.bullets.pop()
            return trimmed
    if len(trimmed.experiences) > 3:
        trimmed.experiences.pop()
        return trimmed
    return None


def render_resume_pdf(
    contact: dict[str, str],
    resume: TailoredResumePayload,
    template_name: str = "latex_swe",
    style_options: dict[str, object] | None = None,
) -> bytes:
    """Adaptive 1-page ATS-selectable PDF renderer (targets 85–96% vertical fill on 1 US Letter page)."""
    opts = style_options or {}
    if opts.get("show_summary") is False:
        resume = resume.model_copy(update={"tailored_summary": ""})
    # Start at standard Jake's-Resume density (index 2), then expand if too short or tighten if > 1 page.
    best_bytes: bytes = b""
    standard_idx = 2
    pdf_bytes, pages, final_y = _build_pdf_with_density(
        contact, resume, template_name, **_DENSITY_PROFILES[standard_idx]
    )
    if pages == 1 and final_y >= 705.0:
        return pdf_bytes

    if pages > 1:
        # Progressively tighten until it fits strictly on 1 single page
        best_bytes = pdf_bytes
        for profile in _DENSITY_PROFILES[standard_idx + 1 :]:
            cand_bytes, cand_pages, _ = _build_pdf_with_density(contact, resume, template_name, **profile)
            best_bytes = cand_bytes
            if cand_pages == 1:
                return cand_bytes
        # Last resort for exceptionally long multi-page resumes: trim lowest-priority bullets cleanly to guarantee 1 page
        working = resume
        tightest = _DENSITY_PROFILES[-1]
        for _ in range(8):
            nxt = _trim_one_trailing_bullet(working)
            if nxt is None:
                break
            working = nxt
            cand_bytes, cand_pages, _ = _build_pdf_with_density(contact, working, template_name, **tightest)
            best_bytes = cand_bytes
            if cand_pages == 1:
                return cand_bytes
        return best_bytes

    # Single page but slightly short (< 89% of 792pt): try progressively fuller profiles that still stay on 1 page
    best_bytes = pdf_bytes
    for idx in range(standard_idx - 1, -1, -1):
        cand_bytes, cand_pages, cand_y = _build_pdf_with_density(
            contact, resume, template_name, **_DENSITY_PROFILES[idx]
        )
        if cand_pages == 1:
            best_bytes = cand_bytes
            if cand_y >= 715.0:
                return cand_bytes
        else:
            break
    return best_bytes


_COVER_LETTER_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="color-scheme" content="light" />
<title>Cover Letter - {{ role }} at {{ company }}</title>
<style>
  @page { size: letter; margin: 0.85in 0.9in; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { background: #ffffff; color: #111827; }
  body {
    font-family: 'Times New Roman', Georgia, serif;
    font-size: 11pt;
    line-height: 1.55;
    max-width: 816px;
    min-height: 1056px;
    margin: 0 auto;
    padding: 64px 74px 48px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .letter-body { flex: 1; }
  .block { margin-bottom: 14px; white-space: pre-line; }
  .block.re-line { font-weight: 600; margin-top: 6px; margin-bottom: 16px; }
  .page-num {
    text-align: center;
    font-size: 9.5pt;
    color: #475569;
    margin-top: 28px;
  }
  @media print {
    body { padding: 0; min-height: auto; max-width: none; }
  }
</style>
</head>
<body>
  <div class="letter-body">
    {% for block in blocks %}
    <p class="block{% if block.startswith('Re:') %} re-line{% endif %}">{{ block }}</p>
    {% endfor %}
  </div>
  <div class="page-num">1</div>
</body>
</html>
"""


def render_cover_letter_html(body: str, role: str = "", company: str = "") -> str:
    clean_body = _scrub_em_dash(body)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", clean_body.strip()) if b.strip()]
    tpl = _jinja.from_string(_COVER_LETTER_HTML_TEMPLATE)
    return _scrub_em_dash(tpl.render(blocks=blocks, role=role, company=company))


def render_cover_letter_docx(body: str) -> bytes:
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)
    clean_body = _scrub_em_dash(body)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", clean_body.strip()) if b.strip()]
    for block in blocks:
        p = doc.add_paragraph(block)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.15
        for run in p.runs:
            run.font.name = "Times New Roman"
            run.font.size = Pt(11)
            if block.startswith("Re:"):
                run.bold = True
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render_cover_letter_pdf(body: str) -> bytes:
    """Render a formal, crisp 1-page Times New Roman business cover letter PDF matching standard co-op/SWE format."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body.strip()) if b.strip()]

    # Adaptive 1-page profiles (standard 11pt -> compact 10pt -> tight 9.4pt if long)
    profiles = [
        (68.0, 62.0, 11.0, 16.5, 11.0),
        (60.0, 52.0, 10.4, 15.0, 9.5),
        (54.0, 44.0, 9.8, 13.8, 8.0),
        (48.0, 38.0, 9.2, 12.8, 6.5),
    ]

    best_bytes = b""
    for margin_x, margin_y, font_pt, line_h, para_gap in profiles:
        pdf = FPDF(orientation="P", unit="pt", format="Letter")
        pdf.set_auto_page_break(auto=True, margin=margin_y + 18)
        pdf.set_margins(margin_x, margin_y, margin_x)
        pdf.add_page()
        pdf.set_text_color(17, 24, 39)

        for block in blocks:
            is_re = block.startswith("Re:")
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Times", "B" if is_re else "", font_pt)
            pdf.multi_cell(
                pdf.epw,
                line_h,
                _ascii_safe(block),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.ln(para_gap)

        # Centered footer page number "1" at bottom of page 1
        if pdf.page_no() == 1:
            pdf.set_auto_page_break(auto=False)
            pdf.set_xy(pdf.l_margin, pdf.h - 36)
            pdf.set_font("Times", "B", 9.5)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(pdf.epw, 12, "1", align="C")
            return bytes(pdf.output())

        best_bytes = bytes(pdf.output())

    return best_bytes
