"""Pluggable transactional email delivery (Resend API, SMTP, or safe dev-log fallback)."""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

import httpx
import structlog

from smartresume.config import Settings

logger = structlog.get_logger(__name__)


async def send_email(
    cfg: Settings,
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str = "",
) -> dict[str, object]:
    """Send transactional email via Resend API, SMTP, or log-only dev fallback."""
    plain = text_body or subject

    if cfg.resend_api_key:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {cfg.resend_api_key}"},
                json={
                    "from": cfg.mail_from_address,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                    "text": plain,
                },
            )
            resp.raise_for_status()
            return {"delivered": True, "provider": "resend", "id": resp.json().get("id", "")}

    if cfg.smtp_host:
        def _send_smtp() -> None:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = cfg.mail_from_address
            msg["To"] = to_email
            msg.set_content(plain)
            msg.add_alternative(html_body, subtype="html")
            with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=12) as server:
                if cfg.smtp_use_tls:
                    server.starttls()
                if cfg.smtp_username and cfg.smtp_password:
                    server.login(cfg.smtp_username, cfg.smtp_password)
                server.send_message(msg)

        await asyncio.to_thread(_send_smtp)
        return {"delivered": True, "provider": "smtp"}

    logger.info("transactional_email_dev_fallback", to=to_email, subject=subject)
    return {"delivered": False, "provider": "dev_log"}


def build_reset_password_html(reset_url: str, full_name: str = "") -> str:
    greeting = f"Hi {full_name}," if full_name else "Hi there,"
    return (
        f"<p>{greeting}</p>"
        "<p>We received a request to reset your SmartResume password. Click the button below within 30 minutes:</p>"
        f'<p><a href="{reset_url}" style="display:inline-block;padding:10px 20px;background:#4F46E5;color:#fff;'
        'text-decoration:none;border-radius:999px;font-weight:600">Reset Password</a></p>'
        "<p>If you didn't request this, you can safely ignore this email.</p>"
    )


def build_verify_email_html(verify_url: str, full_name: str = "") -> str:
    greeting = f"Hi {full_name}," if full_name else "Hi there,"
    return (
        f"<p>{greeting}</p>"
        "<p>Welcome to SmartResume! Please verify your email address to unlock full inbox forwarding and alerts:</p>"
        f'<p><a href="{verify_url}" style="display:inline-block;padding:10px 20px;background:#059669;color:#fff;'
        'text-decoration:none;border-radius:999px;font-weight:600">Verify Email</a></p>'
    )
