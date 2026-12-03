"""Transaction history and detail endpoints."""

from fastapi import APIRouter, HTTPException, Query

from app.repositories.transactions import transaction_repository
from app.schemas.transaction import (
    TransactionListResponse,
    TransactionResponse,
    TransactionStatus,
)

router = APIRouter(prefix="/v1/transactions", tags=["transactions"])


@router.get("", response_model=TransactionListResponse)
async def list_transactions(
    user_id: str | None = Query(None, description="Filter by user ID"),
    merchant_id: str | None = Query(None, description="Filter by merchant ID"),
    status: TransactionStatus | None = Query(None, description="Filter by status"),
) -> TransactionListResponse:
    """Transaction history."""
    items = transaction_repository.list(
        user_id=user_id,
        merchant_id=merchant_id,
        status=status,
    )
    return TransactionListResponse(
        items=[TransactionResponse.model_validate(t) for t in items],
        total=len(items),
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(transaction_id: str) -> TransactionResponse:
    """Transaction details."""
    txn = transaction_repository.get_by_id(transaction_id)
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return TransactionResponse.model_validate(txn)
