"""Shared customer & case data isolation and access-control helpers."""

import uuid

from sqlalchemy import exists, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.exceptions import AuthorizationError, NotFoundError
from app.modules.case_management.models import CustomerCase
from app.modules.customers.models import Customer
from app.modules.users.models import User


def customer_access_filter(user: User):
    """Return SQLAlchemy filter restricting Customer rows to those authorized for `user`."""
    if user.role == UserRole.SUPER_ADMIN:
        return true()
    if user.role == UserRole.TELECALLER:
        has_telecaller_case = exists().where(
            CustomerCase.customer_id == Customer.id,
            CustomerCase.telecaller_id == user.id,
        )
        return or_(Customer.created_by == user.id, has_telecaller_case)

    if user.role == UserRole.ASTROLOGER:
        has_assigned_case = exists().where(
            CustomerCase.customer_id == Customer.id,
            CustomerCase.assigned_astrologer_id == user.id,
        )
        return or_(
            Customer.assigned_astrologer_id == user.id,
            Customer.created_by == user.id,
            has_assigned_case,
        )

    raise AuthorizationError(detail="Unauthorized role")


def case_access_filter(user: User):
    """Return SQLAlchemy filter restricting CustomerCase rows to those authorized for `user`."""
    if user.role == UserRole.SUPER_ADMIN:
        return true()
    if user.role == UserRole.TELECALLER:
        return CustomerCase.telecaller_id == user.id
    if user.role == UserRole.ASTROLOGER:
        return CustomerCase.assigned_astrologer_id == user.id
    raise AuthorizationError(detail="Unauthorized role")


async def ensure_customer_access(
    db: AsyncSession,
    customer_id: uuid.UUID,
    user: User,
) -> Customer:
    """Fetch an active customer and verify that `user` is authorized to access it."""
    customer = (
        await db.execute(
            select(Customer).where(
                Customer.id == customer_id,
                Customer.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()

    if customer is None:
        raise NotFoundError(
            detail="Customer not found", error_code="CUSTOMER_NOT_FOUND"
        )

    if user.role == UserRole.SUPER_ADMIN:
        return customer

    if user.role == UserRole.TELECALLER:
        if customer.created_by == user.id:
            return customer
        has_case = (
            await db.execute(
                select(CustomerCase.id)
                .where(
                    CustomerCase.customer_id == customer.id,
                    CustomerCase.telecaller_id == user.id,
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if has_case is not None:
            return customer

    elif user.role == UserRole.ASTROLOGER:
        if (
            customer.assigned_astrologer_id == user.id
            or customer.created_by == user.id
        ):
            return customer
        has_case = (
            await db.execute(
                select(CustomerCase.id)
                .where(
                    CustomerCase.customer_id == customer.id,
                    CustomerCase.assigned_astrologer_id == user.id,
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if has_case is not None:
            return customer

    raise AuthorizationError(
        detail="You are not authorized to access this customer record",
        error_code="CUSTOMER_ACCESS_DENIED",
    )


async def ensure_case_access(
    db: AsyncSession,
    case_id: uuid.UUID,
    user: User,
) -> CustomerCase:
    """Fetch a consultation case and verify that `user` is authorized to access it."""
    case = (
        await db.execute(select(CustomerCase).where(CustomerCase.id == case_id))
    ).scalar_one_or_none()

    if case is None:
        raise NotFoundError(detail="Case not found", error_code="CASE_NOT_FOUND")

    if user.role == UserRole.SUPER_ADMIN:
        return case
    if user.role == UserRole.TELECALLER and case.telecaller_id == user.id:
        return case
    if user.role == UserRole.ASTROLOGER and case.assigned_astrologer_id == user.id:
        return case

    raise AuthorizationError(
        detail="You are not authorized to access this consultation case",
        error_code="CASE_ACCESS_DENIED",
    )
