"""Pluggable transactional email delivery (Resend API, SMTP SSL/STARTTLS, or dev-log fallback)."""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

import httpx
import structlog

from smartresume.config import Settings

logger = structlog.get_logger(__name__)


def is_email_configured(cfg: Settings) -> bool:
    """Return True when either Resend API or SMTP delivery is configured."""
    return bool((cfg.resend_api_key or "").strip() or (cfg.smtp_host or "").strip())


async def send_email(
    cfg: Settings,
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str = "",
    reply_to: str | None = None,
) -> dict[str, object]:
    """Send transactional email via Resend API, SMTP (port 465 SSL or 587 STARTTLS), or dev log."""
    plain = text_body or subject
    last_error: str | None = None
    cleaned_reply_to = (reply_to or "").strip()

    if (cfg.resend_api_key or "").strip():
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                headers = {"Authorization": f"Bearer {cfg.resend_api_key.strip()}"}
                from_addr = cfg.mail_from_address
                payload: dict[str, object] = {
                    "from": from_addr,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                    "text": plain,
                }
                if cleaned_reply_to:
                    payload["reply_to"] = cleaned_reply_to
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers=headers,
                    json=payload,
                )
                if resp.is_success:
                    return {"delivered": True, "provider": "resend", "from": from_addr, "id": resp.json().get("id", "")}
                # If custom domain isn't verified in Resend yet, retry once with Resend's onboarding sender
                if resp.status_code == 403 and "onboarding@resend.dev" not in from_addr.lower() and "domain is not verified" in resp.text.lower():
                    logger.warning("resend_domain_unverified_fallback", configured_from=from_addr, to=to_email)
                    fallback_from = "SmartResume <onboarding@resend.dev>"
                    retry_payload = dict(payload)
                    retry_payload["from"] = fallback_from
                    retry_resp = await client.post(
                        "https://api.resend.com/emails",
                        headers=headers,
                        json=retry_payload,
                    )
                    if retry_resp.is_success:
                        return {
                            "delivered": True,
                            "provider": "resend",
                            "from": fallback_from,
                            "id": retry_resp.json().get("id", ""),
                        }
                    last_error = f"Resend HTTP {retry_resp.status_code}: {retry_resp.text[:300]}"
                    logger.error("resend_retry_failed", to=to_email, status=retry_resp.status_code, body=retry_resp.text[:300])
                else:
                    last_error = f"Resend HTTP {resp.status_code}: {resp.text[:300]}"
                    logger.error("resend_send_failed", to=to_email, status=resp.status_code, body=resp.text[:300])
        except Exception as exc:
            last_error = f"Resend error: {exc}"
            logger.error("resend_send_exception", to=to_email, error=str(exc))

    if (cfg.smtp_host or "").strip():
        def _send_smtp() -> None:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = cfg.mail_from_address
            msg["To"] = to_email
            if cleaned_reply_to:
                msg["Reply-To"] = cleaned_reply_to
            msg.set_content(plain)
            msg.add_alternative(html_body, subtype="html")
            host = cfg.smtp_host.strip()
            port = int(cfg.smtp_port)
            if port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                    if cfg.smtp_username and cfg.smtp_password:
                        server.login(cfg.smtp_username, cfg.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=15) as server:
                    server.ehlo()
                    if cfg.smtp_use_tls:
                        server.starttls()
                        server.ehlo()
                    if cfg.smtp_username and cfg.smtp_password:
                        server.login(cfg.smtp_username, cfg.smtp_password)
                    server.send_message(msg)

        try:
            await asyncio.to_thread(_send_smtp)
            return {"delivered": True, "provider": "smtp"}
        except Exception as exc:
            last_error = f"SMTP error: {exc}"
            logger.error("smtp_send_failed", to=to_email, host=cfg.smtp_host, port=cfg.smtp_port, error=str(exc))

    if last_error:
        return {"delivered": False, "provider": "error", "error": last_error}

    logger.info("transactional_email_dev_fallback", to=to_email, subject=subject)
    return {"delivered": False, "provider": "dev_log"}


def build_reset_password_html(reset_url: str, full_name: str = "") -> str:
    greeting = f"Hi {full_name}," if full_name else "Hi there,"
    return (
        '<div style="font-family:Inter,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;'
        'max-width:520px;margin:0 auto;padding:24px;color:#09090b;line-height:1.6;">'
        '<div style="font-size:16px;font-weight:700;letter-spacing:-0.02em;margin-bottom:16px;">SmartResume</div>'
        f"<p style=\"margin:0 0 12px;\">{greeting}</p>"
        '<p style="margin:0 0 20px;color:#3f3f46;">We received a request to reset your SmartResume password. '
        "Click the button below within 30 minutes to choose a new password:</p>"
        f'<p style="margin:0 0 20px;"><a href="{reset_url}" '
        'style="display:inline-block;padding:10px 20px;background:#09090b;color:#ffffff;'
        'text-decoration:none;border-radius:8px;font-weight:600;font-size:14px;">Reset Password</a></p>'
        '<p style="margin:0 0 8px;font-size:12px;color:#71717a;">Or copy and paste this link into your browser:</p>'
        f'<p style="margin:0 0 20px;font-size:12px;word-break:break-all;color:#3f3f46;">{reset_url}</p>'
        '<p style="margin:0;font-size:12px;color:#71717a;">If you did not request this, you can safely ignore this email.</p>'
        "</div>"
    )


def build_verify_email_html(verify_url: str, full_name: str = "") -> str:
    greeting = f"Hi {full_name}," if full_name else "Hi there,"
    return (
        '<div style="font-family:Inter,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;'
        'max-width:520px;margin:0 auto;padding:24px;color:#09090b;line-height:1.6;">'
        '<div style="font-size:16px;font-weight:700;letter-spacing:-0.02em;margin-bottom:16px;">SmartResume</div>'
        f"<p style=\"margin:0 0 12px;\">{greeting}</p>"
        '<p style="margin:0 0 20px;color:#3f3f46;">Please verify your email address to enable full SmartResume account alerts and forwarding:</p>'
        f'<p style="margin:0 0 20px;"><a href="{verify_url}" '
        'style="display:inline-block;padding:10px 20px;background:#059669;color:#ffffff;'
        'text-decoration:none;border-radius:8px;font-weight:600;font-size:14px;">Verify Email</a></p>'
        f'<p style="margin:0;font-size:12px;word-break:break-all;color:#3f3f46;">{verify_url}</p>'
        "</div>"
    )
