"""Transparent Stripe Billing, Plan Quotas & Immutable Double-Entry Credit Ledger."""

from __future__ import annotations

import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import httpx
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.config import Settings, settings
from smartresume.db.models import (
    ApplicationKit,
    CreditLedgerEntry,
    InterviewSession,
    StripeEvent,
    Subscription,
    User,
    UserCreditWallet,
)
from smartresume.domain.enums import CreditTxType, PlanCode


@dataclass(frozen=True)
class PlanDefinition:
    code: str
    name: str
    price_usd: int
    annual_price_usd: int
    billing_interval: str
    monthly_credits: int
    highlights: list[str]


PRICING_CATALOG: list[PlanDefinition] = [
    PlanDefinition(
        code=PlanCode.FREE.value,
        name="Free (Beta)",
        price_usd=0,
        annual_price_usd=0,
        billing_interval="month",
        monthly_credits=10,
        highlights=[
            "10 fact-grounded tailored resumes / month (Beta)",
            "5 formal 1-page cover letters / month",
            "2 AI STAR Mock Interviews / month",
            "Unlimited job search, Kanban tracker & CSV export",
            "AI Reply Assistant & ATS Answer Library",
        ],
    ),
    PlanDefinition(
        code=PlanCode.PRO_MONTHLY.value,
        name="Pro",
        price_usd=10,
        annual_price_usd=8,
        billing_interval="month",
        monthly_credits=50,
        highlights=[
            "Unlimited tailored resumes & inline live ATS editor",
            "Unlimited formal 1-page Cover Letters (PDF & DOCX)",
            "Direct Job URL extractor + 5-file Application Packet .zip",
            "Hosted shareable resume links (/r/{slug}) + recruiter analytics",
            "Unlimited AI STAR Mock Interviews + AI Reply Assistant & Answer Library",
            "Formal Stripe PDF invoices & one-click self-serve cancel",
        ],
    ),
]

CREDIT_PACKS: dict[str, tuple[int, int]] = {
    "pack_100": (100, 15),
    "pack_300": (300, 35),
}

QuotaFeature = Literal["tailor", "cover_letter", "interview"]

# None means unlimited
PLAN_ENTITLEMENTS: dict[str, dict[str, int | None]] = {
    PlanCode.FREE.value: {
        "tailor": 10,
        "cover_letter": 5,
        "interview": 2,
    },
    PlanCode.PRO_MONTHLY.value: {
        "tailor": None,
        "cover_letter": None,
        "interview": None,
    },
    PlanCode.PRO_ANNUAL.value: {
        "tailor": None,
        "cover_letter": None,
        "interview": None,
    },
    PlanCode.POWER_MONTHLY.value: {
        "tailor": None,
        "cover_letter": None,
        "interview": None,
    },
    PlanCode.POWER_ANNUAL.value: {
        "tailor": None,
        "cover_letter": None,
        "interview": None,
    },
}


class InsufficientCreditsError(Exception):
    pass


class QuotaExceededError(Exception):
    def __init__(self, feature: str, limit: int, used: int, plan_code: str) -> None:
        self.feature = feature
        self.limit = limit
        self.used = used
        self.plan_code = plan_code
        super().__init__(
            f"Monthly {feature.replace('_', ' ')} limit reached ({used}/{limit} on {plan_code} plan). Upgrade to Pro ($10/mo unlimited) to continue."
        )

    def to_http_detail(self) -> dict[str, object]:
        return {
            "code": "QUOTA_EXCEEDED",
            "feature": self.feature,
            "limit": self.limit,
            "used": self.used,
            "plan_code": self.plan_code,
            "message": str(self),
            "upgrade_url": "/app/billing",
        }


class ProFeatureRequiredError(Exception):
    def __init__(self, feature: str, feature_label: str, plan_code: str) -> None:
        self.feature = feature
        self.feature_label = feature_label
        self.plan_code = plan_code
        super().__init__(
            f"{feature_label} is included in SmartResume Pro ($10/mo, or $8/mo billed annually). Upgrade to unlock unlimited access."
        )

    def to_http_detail(self) -> dict[str, object]:
        return {
            "code": "PRO_REQUIRED",
            "feature": self.feature,
            "feature_label": self.feature_label,
            "plan_code": self.plan_code,
            "message": str(self),
            "upgrade_url": "/app/billing",
        }


def verify_stripe_signature(payload_bytes: bytes, sig_header: str, webhook_secret: str) -> bool:
    """Verify Stripe-Signature header (HMAC-SHA256) with 5-minute replay tolerance."""
    if not sig_header or not webhook_secret:
        return False
    parts: dict[str, list[str]] = {}
    for item in sig_header.split(","):
        if "=" in item:
            k, v = item.strip().split("=", 1)
            parts.setdefault(k, []).append(v)
    timestamps = parts.get("t", [])
    v1_sigs = parts.get("v1", [])
    if not timestamps or not v1_sigs:
        return False
    try:
        ts = int(timestamps[0])
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > 300:
        return False
    signed_payload = f"{ts}.".encode() + payload_bytes
    expected = hmac.new(webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in v1_sigs)


def _month_start_utc() -> datetime:
    now = datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class BillingService:
    """Manages Stripe checkout/portal/webhooks, monthly quotas, and double-entry credits."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _lock_wallet(self, user_id: uuid.UUID) -> UserCreditWallet:
        stmt = select(UserCreditWallet).where(UserCreditWallet.user_id == user_id)
        if self.session.bind and self.session.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()
        res = await self.session.execute(stmt)
        wallet = res.scalar_one_or_none()
        if wallet is None:
            wallet = UserCreditWallet(user_id=user_id, balance=0)
            self.session.add(wallet)
            await self.session.flush()
        return wallet

    async def _idempotency_exists(self, key: str) -> bool:
        res = await self.session.execute(
            select(CreditLedgerEntry).where(CreditLedgerEntry.idempotency_key == key)
        )
        return res.scalar_one_or_none() is not None

    async def _is_admin_user(self, user_id: uuid.UUID, cfg: Settings | None = None) -> bool:
        active_cfg = cfg or settings
        u_res = await self.session.execute(select(User.email).where(User.id == user_id))
        email = (u_res.scalar_one_or_none() or "").strip().lower()
        return bool(email and email in active_cfg.admin_email_set)

    async def get_plan_code(self, user_id: uuid.UUID, cfg: Settings | None = None) -> str:
        if await self._is_admin_user(user_id, cfg):
            return PlanCode.POWER_MONTHLY.value
        res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = res.scalar_one_or_none()
        if sub is None or sub.status not in {"active", "trialing"}:
            return PlanCode.FREE.value
        return sub.plan_code

    async def enforce_pro_feature(
        self,
        user_id: uuid.UUID,
        feature: str,
        feature_label: str,
        cfg: Settings | None = None,
    ) -> None:
        plan_code = await self.get_plan_code(user_id, cfg)
        if plan_code == PlanCode.FREE.value:
            raise ProFeatureRequiredError(
                feature=feature,
                feature_label=feature_label,
                plan_code=plan_code,
            )

    async def get_monthly_usage(self, user_id: uuid.UUID) -> dict:
        plan_code = await self.get_plan_code(user_id)
        entitlements = PLAN_ENTITLEMENTS.get(plan_code, PLAN_ENTITLEMENTS[PlanCode.FREE.value])
        since = _month_start_utc()

        tailor_count = int(
            (
                await self.session.execute(
                    select(func.count(ApplicationKit.id)).where(
                        ApplicationKit.user_id == user_id,
                        ApplicationKit.created_at >= since,
                    )
                )
            ).scalar_one()
            or 0
        )
        cl_count = int(
            (
                await self.session.execute(
                    select(func.count(ApplicationKit.id)).where(
                        ApplicationKit.user_id == user_id,
                        ApplicationKit.created_at >= since,
                        ApplicationKit.cover_letter_text.is_not(None),
                    )
                )
            ).scalar_one()
            or 0
        )
        interview_count = int(
            (
                await self.session.execute(
                    select(func.count(InterviewSession.id)).where(
                        InterviewSession.user_id == user_id,
                        InterviewSession.created_at >= since,
                    )
                )
            ).scalar_one()
            or 0
        )
        return {
            "plan_code": plan_code,
            "period_start": since.isoformat(),
            "tailor": {"used": tailor_count, "limit": entitlements["tailor"]},
            "cover_letter": {"used": cl_count, "limit": entitlements["cover_letter"]},
            "interview": {"used": interview_count, "limit": entitlements["interview"]},
        }

    async def enforce_quota(self, user_id: uuid.UUID, feature: QuotaFeature) -> bool:
        """Enforce monthly plan allowance; if exceeded on Free, automatically spend 1 non-expiring credit if available.

        Returns True if an overage credit was consumed, False if covered by the plan's included allowance.
        """
        usage = await self.get_monthly_usage(user_id)
        bucket = usage[feature]
        limit = bucket["limit"]
        used = bucket["used"]
        if limit is None or used < limit:
            return False

        # Free monthly allowance exhausted -> seamlessly fall back to non-expiring credits (1 credit per extra action)
        wallet = await self._lock_wallet(user_id)
        if wallet.balance >= 1:
            wallet.balance -= 1
            label = feature.replace("_", " ")
            self.session.add(
                CreditLedgerEntry(
                    user_id=user_id,
                    delta=-1,
                    tx_type=CreditTxType.RESERVE_APPLY.value,
                    reference_id=f"overage:{feature}:{used + 1}",
                    idempotency_key=f"overage:{user_id}:{feature}:{uuid.uuid4().hex[:10]}",
                    note=f"Extra {label} past Free monthly allowance (1 credit)",
                )
            )
            await self.session.commit()
            return True

        raise QuotaExceededError(feature=feature, limit=limit, used=used, plan_code=usage["plan_code"])

    async def grant_credits(
        self,
        *,
        user_id: uuid.UUID,
        amount: int,
        tx_type: CreditTxType,
        idempotency_key: str,
        reference_id: str | None = None,
        note: str = "",
    ) -> int:
        if amount <= 0:
            raise ValueError("Grant amount must be positive.")
        if await self._idempotency_exists(idempotency_key):
            wallet = await self._lock_wallet(user_id)
            return wallet.balance

        wallet = await self._lock_wallet(user_id)
        wallet.balance += amount
        self.session.add(
            CreditLedgerEntry(
                user_id=user_id,
                delta=amount,
                tx_type=tx_type.value,
                reference_id=reference_id,
                idempotency_key=idempotency_key,
                note=note,
            )
        )
        await self.session.commit()
        return wallet.balance

    async def reserve_credit(
        self,
        *,
        user_id: uuid.UUID,
        idempotency_key: str,
        reference_id: str,
        note: str = "Auto-Apply submission",
    ) -> int:
        if await self._idempotency_exists(idempotency_key):
            wallet = await self._lock_wallet(user_id)
            return wallet.balance

        wallet = await self._lock_wallet(user_id)
        if wallet.balance < 1:
            raise InsufficientCreditsError("Not enough Auto-Apply credits. Upgrade or top up a credit pack.")

        wallet.balance -= 1
        self.session.add(
            CreditLedgerEntry(
                user_id=user_id,
                delta=-1,
                tx_type=CreditTxType.RESERVE_APPLY.value,
                reference_id=reference_id,
                idempotency_key=idempotency_key,
                note=note,
            )
        )
        await self.session.commit()
        return wallet.balance

    async def refund_credit(
        self,
        *,
        user_id: uuid.UUID,
        tx_type: CreditTxType,
        idempotency_key: str,
        reference_id: str,
        note: str,
    ) -> int:
        return await self.grant_credits(
            user_id=user_id,
            amount=1,
            tx_type=tx_type,
            idempotency_key=idempotency_key,
            reference_id=reference_id,
            note=note,
        )

    async def switch_plan(
        self,
        *,
        user_id: uuid.UUID,
        plan_code: str,
        stripe_customer_id: str | None = None,
        stripe_subscription_id: str | None = None,
        status: str = "active",
    ) -> dict:
        valid_codes = {
            PlanCode.FREE.value,
            PlanCode.PRO_MONTHLY.value,
            PlanCode.PRO_ANNUAL.value,
            PlanCode.POWER_MONTHLY.value,
            PlanCode.POWER_ANNUAL.value,
        }
        if plan_code not in valid_codes:
            raise ValueError(f"Unknown plan_code: {plan_code}")

        res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = res.scalar_one_or_none()
        if sub is None:
            sub = Subscription(
                user_id=user_id,
                plan_code=plan_code,
                status=status,
                stripe_customer_id=stripe_customer_id,
                stripe_subscription_id=stripe_subscription_id,
            )
            self.session.add(sub)
        else:
            sub.plan_code = plan_code
            sub.status = status
            sub.cancel_at_period_end = False
            if stripe_customer_id:
                sub.stripe_customer_id = stripe_customer_id
            if stripe_subscription_id:
                sub.stripe_subscription_id = stripe_subscription_id
        await self.session.commit()

        monthly_credits = 250 if plan_code.startswith("power") else (50 if plan_code.startswith("pro") else 0)
        balance = (await self._lock_wallet(user_id)).balance
        if monthly_credits > 0 and status == "active":
            balance = await self.grant_credits(
                user_id=user_id,
                amount=monthly_credits,
                tx_type=CreditTxType.GRANT_SUBSCRIPTION,
                idempotency_key=f"plan-switch:{user_id}:{plan_code}:{uuid.uuid4().hex[:8]}",
                note=f"Activated {plan_code} plan (+{monthly_credits} credits)",
            )
        return {"plan_code": plan_code, "status": status, "credit_balance": balance}

    async def purchase_credit_pack(self, *, user_id: uuid.UUID, pack_code: str) -> dict:
        if pack_code not in CREDIT_PACKS:
            raise ValueError(f"Unknown pack_code: {pack_code}")
        credits, price = CREDIT_PACKS[pack_code]
        balance = await self.grant_credits(
            user_id=user_id,
            amount=credits,
            tx_type=CreditTxType.GRANT_PACK,
            idempotency_key=f"pack:{user_id}:{pack_code}:{uuid.uuid4().hex[:10]}",
            note=f"Purchased {credits} non-expiring credits (${price})",
        )
        return {"pack_code": pack_code, "credits_added": credits, "credit_balance": balance}

    async def create_stripe_checkout(
        self,
        *,
        user: User,
        cfg: Settings,
        mode: Literal["subscription", "payment"],
        plan_code: str | None = None,
        pack_code: str | None = None,
    ) -> dict:
        if not cfg.stripe_secret_key:
            raise RuntimeError("Stripe billing is not configured on this server yet.")

        price_map = {
            PlanCode.PRO_MONTHLY.value: cfg.stripe_price_pro_monthly,
            PlanCode.PRO_ANNUAL.value: cfg.stripe_price_pro_annual,
            PlanCode.POWER_MONTHLY.value: cfg.stripe_price_power_monthly,
            PlanCode.POWER_ANNUAL.value: cfg.stripe_price_power_annual,
            "pack_100": cfg.stripe_price_pack_100,
            "pack_300": cfg.stripe_price_pack_300,
        }
        key = plan_code if mode == "subscription" else pack_code
        if not key or key not in price_map:
            raise ValueError(f"Invalid billing item: {key}")

        base = cfg.app_base_url.rstrip("/")
        # Reuse existing Stripe customer_id when present (prevents duplicate Customer records in Stripe)
        sub_res = await self.session.execute(select(Subscription).where(Subscription.user_id == user.id))
        existing_sub = sub_res.scalar_one_or_none()

        # If user already has an active Stripe subscription and requests another subscription checkout,
        # route them directly to Stripe Customer Portal's subscription_update flow for clean prorated
        # upgrades (Pro -> Ultra) or period-end downgrades (Ultra -> Pro) with zero double billing!
        if (
            mode == "subscription"
            and existing_sub is not None
            and existing_sub.stripe_customer_id
            and existing_sub.stripe_subscription_id
            and existing_sub.status in {"active", "trialing"}
        ):
            portal = await self.create_stripe_portal(
                user_id=user.id,
                cfg=cfg,
                flow_subscription_id=existing_sub.stripe_subscription_id,
            )
            return {"checkout_url": portal["portal_url"], "session_id": "portal_redirect"}

        form: dict[str, str] = {
            "mode": mode,
            "success_url": f"{base}/app/billing?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
            "cancel_url": f"{base}/app/billing?checkout=cancelled",
            "allow_promotion_codes": "true",
            "client_reference_id": str(user.id),
            "metadata[user_id]": str(user.id),
            "line_items[0][quantity]": "1",
        }
        if existing_sub and existing_sub.stripe_customer_id:
            form["customer"] = existing_sub.stripe_customer_id
            form["customer_update[address]"] = "auto"
        else:
            form["customer_email"] = user.email
            if mode == "payment":
                form["customer_creation"] = "always"

        if cfg.stripe_automatic_tax:
            form["automatic_tax[enabled]"] = "true"

        if mode == "payment":
            # Generate formal Stripe PDF invoices for one-time credit packs too
            form["invoice_creation[enabled]"] = "true"

        if plan_code:
            form["metadata[plan_code]"] = plan_code
            if mode == "subscription":
                # Propagate metadata onto the Subscription object itself so renewal/update webhooks always know user_id & plan_code
                form["subscription_data[metadata][user_id]"] = str(user.id)
                form["subscription_data[metadata][plan_code]"] = plan_code
        if pack_code:
            creds, _price = CREDIT_PACKS[pack_code]
            form["metadata[pack_code]"] = pack_code
            form["metadata[credits]"] = str(creds)

        configured_price_id = price_map[key]
        if configured_price_id:
            form["line_items[0][price]"] = configured_price_id
        else:
            # Inline price_data fallback so Stripe test mode works even before pre-creating Price IDs
            if mode == "subscription":
                is_annual = key.endswith("_annual")
                is_ultra = key.startswith("power")
                unit_amount = (2000 * 12 if is_annual else 2500) if is_ultra else (800 * 12 if is_annual else 1000)
                plan_label = ("Ultra" if is_ultra else "Pro") + (" Annual" if is_annual else " Monthly")
                form["line_items[0][price_data][currency]"] = "usd"
                form["line_items[0][price_data][unit_amount]"] = str(unit_amount)
                form["line_items[0][price_data][recurring][interval]"] = "year" if is_annual else "month"
                form["line_items[0][price_data][product_data][name]"] = f"SmartResume {plan_label}"
            else:
                creds, price_usd = CREDIT_PACKS[key]
                form["line_items[0][price_data][currency]"] = "usd"
                form["line_items[0][price_data][unit_amount]"] = str(price_usd * 100)
                form["line_items[0][price_data][product_data][name]"] = f"SmartResume {creds} Credit Pack"

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.stripe.com/v1/checkout/sessions",
                data=form,
                headers={"Authorization": f"Bearer {cfg.stripe_secret_key}"},
            )
            resp.raise_for_status()
            data = resp.json()
        return {"checkout_url": data["url"], "session_id": data["id"]}

    async def create_stripe_portal(
        self,
        *,
        user_id: uuid.UUID,
        cfg: Settings,
        flow_subscription_id: str | None = None,
    ) -> dict:
        if not cfg.stripe_secret_key:
            raise RuntimeError("Stripe billing is not configured on this server yet.")
        res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = res.scalar_one_or_none()
        if sub is None or not sub.stripe_customer_id:
            raise ValueError("No active Stripe customer profile found for this account yet.")
        base_form = {
            "customer": sub.stripe_customer_id,
            "return_url": f"{cfg.app_base_url.rstrip('/')}/app/billing",
        }
        headers = {"Authorization": f"Bearer {cfg.stripe_secret_key}"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            if flow_subscription_id:
                flow_form = {
                    **base_form,
                    "flow_data[type]": "subscription_update",
                    "flow_data[subscription_update][subscription]": flow_subscription_id,
                }
                resp = await client.post(
                    "https://api.stripe.com/v1/billing_portal/sessions",
                    data=flow_form,
                    headers=headers,
                )
                if resp.is_success:
                    return {"portal_url": resp.json()["url"]}
            resp = await client.post(
                "https://api.stripe.com/v1/billing_portal/sessions",
                data=base_form,
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
        return {"portal_url": data["url"]}

    async def list_stripe_invoices(self, *, user_id: uuid.UUID, cfg: Settings) -> dict:
        """Fetch formal Stripe PDF invoices for this user's Stripe customer."""
        res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = res.scalar_one_or_none()
        if not cfg.stripe_secret_key or sub is None or not sub.stripe_customer_id:
            return {"has_stripe_customer": bool(sub and sub.stripe_customer_id), "invoices": []}

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.stripe.com/v1/invoices",
                params={"customer": sub.stripe_customer_id, "limit": 20},
                headers={"Authorization": f"Bearer {cfg.stripe_secret_key}"},
            )
            if not resp.is_success:
                return {"has_stripe_customer": True, "invoices": []}
            payload = resp.json()

        invoices: list[dict] = []
        for inv in payload.get("data") or []:
            if not isinstance(inv, dict):
                continue
            created_ts = int(inv.get("created") or 0)
            lines = (inv.get("lines") or {}).get("data") if isinstance(inv.get("lines"), dict) else []
            first_desc = ""
            if isinstance(lines, list) and lines and isinstance(lines[0], dict):
                first_desc = str(lines[0].get("description") or "")
            invoices.append(
                {
                    "id": str(inv.get("id") or ""),
                    "number": str(inv.get("number") or inv.get("id") or ""),
                    "status": str(inv.get("status") or "open"),
                    "amount_paid_cents": int(inv.get("amount_paid") or 0),
                    "amount_due_cents": int(inv.get("amount_due") or 0),
                    "currency": str(inv.get("currency") or "usd").upper(),
                    "description": first_desc or str(inv.get("billing_reason") or "SmartResume Invoice"),
                    "created_at": datetime.fromtimestamp(created_ts, tz=UTC).isoformat() if created_ts else "",
                    "hosted_invoice_url": str(inv.get("hosted_invoice_url") or ""),
                    "invoice_pdf": str(inv.get("invoice_pdf") or ""),
                }
            )
        return {"has_stripe_customer": True, "invoices": invoices}

    async def record_stripe_event_once(self, event_id: str, event_type: str) -> bool:
        """Return True if this Stripe event is new and recorded; False if duplicate."""
        res = await self.session.execute(
            select(StripeEvent).where(StripeEvent.event_id == event_id)
        )
        if res.scalar_one_or_none() is not None:
            return False
        self.session.add(StripeEvent(event_id=event_id, event_type=event_type))
        await self.session.commit()
        return True

    async def process_stripe_event(self, event: dict, cfg: Settings | None = None) -> dict:
        active_cfg = cfg or settings
        event_id = str(event.get("id") or "")
        event_type = str(event.get("type") or "")
        if not event_id or not event_type:
            raise ValueError("Invalid Stripe event payload.")

        is_new = await self.record_stripe_event_once(event_id, event_type)
        if not is_new:
            return {"status": "duplicate_ignored", "event_id": event_id}

        obj = (event.get("data") or {}).get("object") if isinstance(event.get("data"), dict) else {}
        metadata = obj.get("metadata") if isinstance(obj, dict) and isinstance(obj.get("metadata"), dict) else {}

        # Support both official Stripe event shape and flat test payload shape
        raw_uid = metadata.get("user_id") or obj.get("client_reference_id") or event.get("user_id")
        parsed_uid: uuid.UUID | None = None
        if raw_uid:
            try:
                parsed_uid = uuid.UUID(str(raw_uid))
            except ValueError:
                parsed_uid = None

        if event_type == "checkout.session.completed":
            credits_val = int(metadata.get("credits") or event.get("credits") or 0)
            plan_code = str(metadata.get("plan_code") or "")
            if parsed_uid and plan_code:
                await self.switch_plan(
                    user_id=parsed_uid,
                    plan_code=plan_code,
                    stripe_customer_id=str(obj.get("customer") or "") or None,
                    stripe_subscription_id=str(obj.get("subscription") or "") or None,
                    status="active",
                )
            elif parsed_uid and credits_val > 0:
                # Save stripe_customer_id even on one-time credit pack purchases so Billing Portal & future checkouts reuse it
                cust_id = str(obj.get("customer") or "") or None
                if cust_id:
                    s_res = await self.session.execute(select(Subscription).where(Subscription.user_id == parsed_uid))
                    s_row = s_res.scalar_one_or_none()
                    if s_row is None:
                        self.session.add(
                            Subscription(
                                user_id=parsed_uid,
                                plan_code=PlanCode.FREE.value,
                                status="active",
                                stripe_customer_id=cust_id,
                            )
                        )
                    elif not s_row.stripe_customer_id:
                        s_row.stripe_customer_id = cust_id
                await self.grant_credits(
                    user_id=parsed_uid,
                    amount=credits_val,
                    tx_type=CreditTxType.GRANT_PACK,
                    idempotency_key=f"stripe:{event_id}",
                    reference_id=event_id,
                    note="Stripe checkout credit pack",
                )
        elif event_type == "invoice.paid":
            # Grant monthly renewal credits on subscription_cycle invoices (never double-grant initial checkout)
            billing_reason = str(obj.get("billing_reason") or "")
            if billing_reason == "subscription_cycle":
                cust_id = str(obj.get("customer") or "")
                parent_sub = (
                    (obj.get("parent") or {}).get("subscription_details") or {}
                    if isinstance(obj.get("parent"), dict)
                    else {}
                )
                sub_id = str(obj.get("subscription") or parent_sub.get("subscription") or "")
                stmt = select(Subscription)
                if sub_id:
                    stmt = stmt.where(Subscription.stripe_subscription_id == sub_id)
                elif cust_id:
                    stmt = stmt.where(Subscription.stripe_customer_id == cust_id)
                else:
                    stmt = None
                if stmt is not None:
                    res = await self.session.execute(stmt)
                    sub = res.scalar_one_or_none()
                    if sub is not None:
                        sub.status = "active"
                        # Sync plan_code from the paid renewal invoice line item so scheduled period-end
                        # downgrades (e.g. Ultra -> Pro) grant the new tier's credits even if invoice.paid
                        # arrives before customer.subscription.updated.
                        price_to_plan = {
                            pid: code
                            for pid, code in (
                                (active_cfg.stripe_price_pro_monthly, PlanCode.PRO_MONTHLY.value),
                                (active_cfg.stripe_price_pro_annual, PlanCode.PRO_ANNUAL.value),
                                (active_cfg.stripe_price_power_monthly, PlanCode.POWER_MONTHLY.value),
                                (active_cfg.stripe_price_power_annual, PlanCode.POWER_ANNUAL.value),
                            )
                            if pid
                        }
                        lines_data = (obj.get("lines") or {}).get("data") if isinstance(obj.get("lines"), dict) else None
                        inv_price_id = ""
                        if isinstance(lines_data, list):
                            for line_item in lines_data:
                                if not isinstance(line_item, dict):
                                    continue
                                pricing = line_item.get("pricing") if isinstance(line_item.get("pricing"), dict) else {}
                                price_details = (
                                    pricing.get("price_details")
                                    if isinstance(pricing.get("price_details"), dict)
                                    else {}
                                )
                                legacy_price = line_item.get("price") if isinstance(line_item.get("price"), dict) else {}
                                candidate = str(price_details.get("price") or legacy_price.get("id") or "")
                                if candidate in price_to_plan:
                                    inv_price_id = candidate
                                    break
                        if inv_price_id:
                            sub.plan_code = price_to_plan[inv_price_id]
                        renew_credits = 250 if sub.plan_code.startswith("power") else (50 if sub.plan_code.startswith("pro") else 0)
                        if renew_credits > 0:
                            await self.grant_credits(
                                user_id=sub.user_id,
                                amount=renew_credits,
                                tx_type=CreditTxType.GRANT_SUBSCRIPTION,
                                idempotency_key=f"stripe:invoice:{event_id}",
                                reference_id=event_id,
                                note=f"Monthly renewal credits ({sub.plan_code})",
                            )
        elif event_type == "customer.subscription.updated":
            sub_id = str(obj.get("id") or "")
            cust_id = str(obj.get("customer") or "")
            stmt = select(Subscription)
            if sub_id:
                stmt = stmt.where(Subscription.stripe_subscription_id == sub_id)
            elif cust_id:
                stmt = stmt.where(Subscription.stripe_customer_id == cust_id)
            elif parsed_uid:
                stmt = stmt.where(Subscription.user_id == parsed_uid)
            res = await self.session.execute(stmt)
            sub = res.scalar_one_or_none()
            if sub is not None:
                old_plan = sub.plan_code
                sub.status = str(obj.get("status") or sub.status)
                sub.cancel_at_period_end = bool(obj.get("cancel_at_period_end", sub.cancel_at_period_end))
                # Resolve plan_code from Stripe Price ID first (handles Customer Portal & Dashboard Pro <-> Ultra switches)
                price_to_plan = {
                    pid: code
                    for pid, code in (
                        (active_cfg.stripe_price_pro_monthly, PlanCode.PRO_MONTHLY.value),
                        (active_cfg.stripe_price_pro_annual, PlanCode.PRO_ANNUAL.value),
                        (active_cfg.stripe_price_power_monthly, PlanCode.POWER_MONTHLY.value),
                        (active_cfg.stripe_price_power_annual, PlanCode.POWER_ANNUAL.value),
                    )
                    if pid
                }
                items_data = (obj.get("items") or {}).get("data") if isinstance(obj.get("items"), dict) else None
                item_price_id = ""
                if isinstance(items_data, list) and items_data and isinstance(items_data[0], dict):
                    price_obj = items_data[0].get("price")
                    if isinstance(price_obj, dict):
                        item_price_id = str(price_obj.get("id") or "")
                if item_price_id and item_price_id in price_to_plan:
                    sub.plan_code = price_to_plan[item_price_id]
                elif metadata.get("plan_code"):
                    sub.plan_code = str(metadata["plan_code"])
                await self.session.commit()

                # Grant the credit difference immediately on tier upgrade (e.g. Pro 50 -> Ultra 250 = +200 credits)
                old_credits = 250 if old_plan.startswith("power") else (50 if old_plan.startswith("pro") else 0)
                new_credits = 250 if sub.plan_code.startswith("power") else (50 if sub.plan_code.startswith("pro") else 0)
                upgrade_delta = new_credits - old_credits
                if sub.status == "active" and upgrade_delta > 0:
                    period_ym = _month_start_utc().strftime("%Y-%m")
                    await self.grant_credits(
                        user_id=sub.user_id,
                        amount=upgrade_delta,
                        tx_type=CreditTxType.GRANT_SUBSCRIPTION,
                        idempotency_key=f"stripe:upgrade:{sub.user_id}:{sub.plan_code}:{period_ym}",
                        reference_id=event_id,
                        note=f"Plan upgrade credit adjustment ({old_plan} -> {sub.plan_code}, +{upgrade_delta} credits)",
                    )
        elif event_type == "customer.subscription.deleted":
            sub_id = str(obj.get("id") or "")
            cust_id = str(obj.get("customer") or "")
            stmt = select(Subscription)
            if sub_id:
                stmt = stmt.where(Subscription.stripe_subscription_id == sub_id)
            elif cust_id:
                stmt = stmt.where(Subscription.stripe_customer_id == cust_id)
            elif parsed_uid:
                stmt = stmt.where(Subscription.user_id == parsed_uid)
            res = await self.session.execute(stmt)
            sub = res.scalar_one_or_none()
            if sub is not None:
                sub.plan_code = PlanCode.FREE.value
                sub.status = "canceled"
                sub.cancel_at_period_end = False
                await self.session.commit()
        elif event_type == "invoice.payment_failed":
            cust_id = str(obj.get("customer") or "")
            if cust_id:
                res = await self.session.execute(
                    select(Subscription).where(Subscription.stripe_customer_id == cust_id)
                )
                sub = res.scalar_one_or_none()
                if sub is not None:
                    sub.status = "past_due"
                    await self.session.commit()

        return {"status": "processed", "event_id": event_id}

    async def get_billing_summary(self, user_id: uuid.UUID, cfg: Settings | None = None) -> dict:
        sub_res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = sub_res.scalar_one_or_none()
        wallet = await self._lock_wallet(user_id)
        usage = await self.get_monthly_usage(user_id)
        ledger_res = await self.session.execute(
            select(CreditLedgerEntry)
            .where(CreditLedgerEntry.user_id == user_id)
            .order_by(desc(CreditLedgerEntry.created_at))
            .limit(50)
        )
        entries = [
            {
                "id": str(e.id),
                "delta": e.delta,
                "tx_type": e.tx_type,
                "reference_id": e.reference_id,
                "note": e.note,
                "created_at": e.created_at.isoformat(),
            }
            for e in ledger_res.scalars().all()
        ]
        is_admin = await self._is_admin_user(user_id, cfg)
        effective_plan = PlanCode.POWER_MONTHLY.value if is_admin else (sub.plan_code if sub else PlanCode.FREE.value)
        return {
            "plan_code": effective_plan,
            "is_admin": is_admin,
            "subscription_status": "active" if is_admin else (sub.status if sub else "active"),
            "cancel_at_period_end": False if is_admin else (sub.cancel_at_period_end if sub else False),
            "has_stripe_customer": bool(sub and sub.stripe_customer_id),
            "stripe_configured": bool(cfg and cfg.stripe_secret_key),
            "credit_balance": wallet.balance,
            "usage": usage,
            "ledger": entries,
        }
