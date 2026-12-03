"""Read-only transaction HTTP APIs."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import AuthenticatedUser, get_current_user
from app.models.enums import (
    SortField,
    SortOrder,
    TransactionCategory,
    TransactionDirection,
    TransactionStatus,
    PaymentMethod,
)
from app.schemas.transaction import (
    AggregateParams,
    AggregateResult,
    GroupParams,
    GroupResult,
    TransactionFilters,
    TransactionListResponse,
    TransactionOut,
    TransactionSearchParams,
)
from app.services.transaction_service import transaction_service

router = APIRouter(prefix="/v1/transactions", tags=["transactions"])


@router.get("", response_model=TransactionListResponse)
async def list_transactions(
    user: AuthenticatedUser = Depends(get_current_user),
    merchant_name: str | None = None,
    counterparty_name: str | None = None,
    upi_id: str | None = None,
    category: TransactionCategory | None = None,
    payment_method: PaymentMethod | None = None,
    direction: TransactionDirection | None = None,
    status_filter: TransactionStatus | None = Query(default=None, alias="status"),
    min_amount: float | None = None,
    max_amount: float | None = None,
    query: str | None = None,
    sort_by: SortField = SortField.CREATED_AT,
    sort_order: SortOrder = SortOrder.DESC,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> TransactionListResponse:
    filters = TransactionFilters(
        merchant_name=merchant_name,
        counterparty_name=counterparty_name,
        upi_id=upi_id,
        category=category,
        payment_method=payment_method,
        direction=direction,
        status=status_filter,
        min_amount=min_amount,
        max_amount=max_amount,
        query=query,
    )
    return transaction_service.search(
        user.user_id,
        TransactionSearchParams(
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        ),
    )


@router.get("/{transaction_id}", response_model=TransactionOut)
async def get_transaction(
    transaction_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> TransactionOut:
    details = transaction_service.get_details(user.user_id, transaction_id)
    if details is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return details


@router.get("/{transaction_id}/status")
async def get_transaction_status(
    transaction_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    result = transaction_service.get_status(user.user_id, transaction_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return result


@router.post("/aggregate", response_model=AggregateResult)
async def aggregate_transactions(
    params: AggregateParams,
    user: AuthenticatedUser = Depends(get_current_user),
) -> AggregateResult:
    return transaction_service.aggregate(user.user_id, params)


@router.post("/group", response_model=GroupResult)
async def group_transactions(
    params: GroupParams,
    user: AuthenticatedUser = Depends(get_current_user),
) -> GroupResult:
    return transaction_service.group(user.user_id, params)
