"""Purchases, sales and operating expenses."""
from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from app.database import Base, TimestampMixin, utcnow

class StockReceipt(Base, TimestampMixin):
    __tablename__ = "stock_receipts"
    __table_args__ = (CheckConstraint("quantity > 0"), CheckConstraint("unit_cost >= 0"), Index("ix_receipts_date", "occurred_at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14,3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    supplier: Mapped[Optional[str]] = mapped_column(String(250))
    reference_number: Mapped[Optional[str]] = mapped_column(String(120))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))

class MedicineSale(Base, TimestampMixin):
    __tablename__ = "medicine_sales"
    __table_args__ = (CheckConstraint("quantity > 0"), CheckConstraint("unit_price >= 0"), Index("ix_sales_date", "occurred_at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14,3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False, default="CASH", server_default="CASH")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))

class OperatingExpense(Base, TimestampMixin):
    __tablename__ = "operating_expenses"
    __table_args__ = (CheckConstraint("amount >= 0"), Index("ix_expenses_date", "occurred_at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False, default="CASH", server_default="CASH")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))


class DailyCashReconciliation(Base, TimestampMixin):
    """End-of-day cash count and reconciliation."""
    __tablename__ = "daily_cash_reconciliations"
    __table_args__ = (
        CheckConstraint("opening_cash >= 0"),
        CheckConstraint("cash_sales >= 0"),
        CheckConstraint("cash_expenses >= 0"),
        CheckConstraint("other_cash_in >= 0"),
        CheckConstraint("actual_cash >= 0"),
        Index("ix_cash_reconciliation_date", "business_date", unique=True),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    business_date: Mapped[date] = mapped_column(Date, nullable=False)
    opening_cash: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    cash_sales: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    cash_expenses: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    other_cash_in: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    actual_cash: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500))
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))

    @property
    def variance(self) -> Decimal:
        """Difference between counted cash and the expected drawer balance."""
        expected = self.opening_cash + self.cash_sales + self.other_cash_in - self.cash_expenses
        return self.actual_cash - expected


class DailySalesSummary(Base, TimestampMixin):
    """One manually entered Cash/Lipa Namba sales total per business day."""
    __tablename__ = "daily_sales_summaries"
    __table_args__ = (
        CheckConstraint("cash_sales >= 0"),
        CheckConstraint("lipa_namba_sales >= 0"),
        Index("ix_daily_sales_business_date", "business_date", unique=True),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    business_date: Mapped[date] = mapped_column(Date, nullable=False)
    cash_sales: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    lipa_namba_sales: Mapped[Decimal] = mapped_column(Numeric(14,2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500))
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))

    @property
    def total_sales(self) -> Decimal:
        return self.cash_sales + self.lipa_namba_sales
