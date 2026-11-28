"""Transparent Stripe Billing + Immutable Double-Entry Credit Ledger."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.db.models import (
    CreditLedgerEntry,
    StripeEvent,
    Subscription,
    UserCreditWallet,
)
from smartresume.domain.enums import CreditTxType, PlanCode


@dataclass(frozen=True)
class PlanDefinition:
    code: str
    name: str
    price_usd: int
    billing_interval: str
    monthly_credits: int
    highlights: list[str]


PRICING_CATALOG: list[PlanDefinition] = [
    PlanDefinition(
        code=PlanCode.FREE.value,
        name="Free",
        price_usd=0,
        billing_interval="month",
        monthly_credits=5,
        highlights=[
            "Unlimited job search & Match Evidence cards",
            "Public ATS Resume Scanner & Cover Letter Studio",
            "3 fact-grounded tailored resumes / month",
            "2 AI Mock Interviews + permanent tracker & export",
        ],
    ),
    PlanDefinition(
        code=PlanCode.PRO_MONTHLY.value,
        name="Pro",
        price_usd=19,
        billing_interval="month",
        monthly_credits=50,
        highlights=[
            "Unlimited tailored resumes & cover letters (PDF/DOCX/TXT)",
            "Hosted shareable resume links (/r/{slug})",
            "Answer Library + Dedicated Smart Reply Inbox",
            "50 non-expiring Auto-Apply credits / month (Review Mode)",
            "Automatic +1 credit refund on failed or expired jobs",
        ],
    ),
    PlanDefinition(
        code=PlanCode.POWER_MONTHLY.value,
        name="Power (Swarm)",
        price_usd=49,
        billing_interval="month",
        monthly_credits=250,
        highlights=[
            "Everything in Pro + Hybrid & Full Auto modes",
            "250 non-expiring Auto-Apply credits / month",
            "Priority tailoring queue + Live Interview Coach",
            "Full Public OAuth 2.1 MCP Server read+write access",
            "Permanent read & ZIP/CSV export even after cancelling",
        ],
    ),
]

CREDIT_PACKS: dict[str, tuple[int, int]] = {
    "pack_100": (100, 25),
    "pack_300": (300, 60),
}


class InsufficientCreditsError(Exception):
    pass


class BillingService:
    """Manages plans and transactional double-entry credit accounting."""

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

    async def switch_plan(self, *, user_id: uuid.UUID, plan_code: str) -> dict:
        plan = next((p for p in PRICING_CATALOG if p.code == plan_code), None)
        if plan is None:
            raise ValueError(f"Unknown plan_code: {plan_code}")

        res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = res.scalar_one_or_none()
        if sub is None:
            sub = Subscription(user_id=user_id, plan_code=plan.code, status="active")
            self.session.add(sub)
        else:
            sub.plan_code = plan.code
            sub.status = "active"
            sub.cancel_at_period_end = False
        await self.session.commit()

        balance = (await self._lock_wallet(user_id)).balance
        if plan.monthly_credits > 0 and plan.code != PlanCode.FREE.value:
            balance = await self.grant_credits(
                user_id=user_id,
                amount=plan.monthly_credits,
                tx_type=CreditTxType.GRANT_SUBSCRIPTION,
                idempotency_key=f"plan-switch:{user_id}:{plan.code}:{uuid.uuid4().hex[:8]}",
                note=f"Activated {plan.name} plan (+{plan.monthly_credits} credits)",
            )
        return {"plan_code": plan.code, "status": "active", "credit_balance": balance}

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

    async def get_billing_summary(self, user_id: uuid.UUID) -> dict:
        sub_res = await self.session.execute(
            select(Subscription).where(Subscription.user_id == user_id)
        )
        sub = sub_res.scalar_one_or_none()
        wallet = await self._lock_wallet(user_id)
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
        return {
            "plan_code": sub.plan_code if sub else PlanCode.FREE.value,
            "subscription_status": sub.status if sub else "active",
            "cancel_at_period_end": sub.cancel_at_period_end if sub else False,
            "credit_balance": wallet.balance,
            "ledger": entries,
        }
