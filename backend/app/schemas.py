from datetime import date, datetime
from pydantic import BaseModel


class TransactionOut(BaseModel):
    id: int
    date: date
    description: str
    amount: float
    original_amount: float
    transaction_type: str
    transaction_at: datetime | None = None
    category: str
    merchant: str
    payment_method: str
    reference_number: str
    ai_explanation: str
    notes: str
    model_config = {"from_attributes": True}


class DashboardSummary(BaseModel):
    balance: float
    income: float
    expenses: float
    transaction_count: int
    spending_by_category: list[dict]
    monthly_cashflow: list[dict]
    health: dict


class TransactionUpdate(BaseModel):
    category: str | None = None
    notes: str | None = None


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int


class VirtualAccountsOut(BaseModel):
    month: str
    accounts: list[dict]
    history: list[dict]
