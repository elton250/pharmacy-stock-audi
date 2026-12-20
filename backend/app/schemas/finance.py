"""Financial transaction schemas."""
from datetime import datetime
from typing import Literal
from decimal import Decimal
from pydantic import BaseModel, Field
class ReceiptCreate(BaseModel):
    medicine_id:int
    quantity:Decimal=Field(gt=0,le=1_000_000_000)
    unit_cost:Decimal=Field(ge=0,le=1_000_000_000)
    supplier:str|None=Field(default=None,max_length=250)
    reference_number:str|None=Field(default=None,max_length=120)
    occurred_at:datetime|None=None
class SaleCreate(BaseModel):
    medicine_id:int
    quantity:Decimal=Field(gt=0,le=1_000_000_000)
    unit_price:Decimal=Field(ge=0,le=1_000_000_000)
    payment_method: Literal["CASH", "LIPA_NAMBA"] = "CASH"
    occurred_at:datetime|None=None
class ExpenseCreate(BaseModel):
    category:str=Field(min_length=1,max_length=100)
    description:str=Field(min_length=1,max_length=500)
    amount:Decimal=Field(ge=0,le=1_000_000_000)
    payment_method: Literal["CASH", "LIPA_NAMBA"] = "CASH"
    occurred_at:datetime|None=None


from datetime import date as Date

class CashReconciliationCreate(BaseModel):
    business_date: Date
    opening_cash: Decimal = Field(ge=0, le=1_000_000_000)
    cash_sales: Decimal | None = Field(default=None, ge=0, le=1_000_000_000)
    cash_expenses: Decimal | None = Field(default=None, ge=0, le=1_000_000_000)
    other_cash_in: Decimal = Field(default=0, ge=0, le=1_000_000_000)
    actual_cash: Decimal = Field(ge=0, le=1_000_000_000)
    notes: str | None = Field(default=None, max_length=500)


class DailySalesSummaryUpsert(BaseModel):
    business_date: Date
    cash_sales: Decimal = Field(ge=0, le=1_000_000_000)
    lipa_namba_sales: Decimal = Field(ge=0, le=1_000_000_000)
    notes: str | None = Field(default=None, max_length=500)
