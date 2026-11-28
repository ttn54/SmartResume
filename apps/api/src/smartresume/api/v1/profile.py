"""Candidate profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.api.deps import get_app_settings, get_current_user
from smartresume.config import Settings
from smartresume.db.models import Subscription, User, UserCreditWallet, UserProfile
from smartresume.db.session import get_db_session
from smartresume.domain.enums import PlanCode
from smartresume.domain.schemas import UserProfileResponse, UserProfileUpdate

router = APIRouter(prefix="/profile", tags=["profile"])


async def _build_profile_response(
    session: AsyncSession, user: User, cfg: Settings
) -> UserProfileResponse:
    prof_res = await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    profile = prof_res.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    wallet_res = await session.execute(
        select(UserCreditWallet).where(UserCreditWallet.user_id == user.id)
    )
    wallet = wallet_res.scalar_one_or_none()

    sub_res = await session.execute(select(Subscription).where(Subscription.user_id == user.id))
    sub = sub_res.scalar_one_or_none()

    is_admin = user.email.strip().lower() in cfg.admin_email_set
    effective_plan = PlanCode.POWER_MONTHLY.value if is_admin else (sub.plan_code if sub else "free")

    return UserProfileResponse(
        user_id=profile.user_id,
        full_name=profile.full_name,
        phone=profile.phone,
        location=profile.location,
        github_url=profile.github_url,
        linkedin_url=profile.linkedin_url,
        portfolio_url=profile.portfolio_url,
        headline=profile.headline,
        domain_profile=profile.domain_profile,
        credit_balance=wallet.balance if wallet else 0,
        plan_code=effective_plan,
    )


@router.get("", response_model=UserProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> UserProfileResponse:
    return await _build_profile_response(session, current_user, cfg)


@router.patch("", response_model=UserProfileResponse)
async def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> UserProfileResponse:
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value)
    if "full_name" in updates and updates["full_name"] is not None:
        current_user.full_name = updates["full_name"]

    await session.commit()
    return await _build_profile_response(session, current_user, cfg)
