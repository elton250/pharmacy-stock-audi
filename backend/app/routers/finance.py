"""Stock receipts, medicine sales and operating expenses."""
from datetime import date, datetime, timezone
from decimal import Decimal
from io import BytesIO
from fastapi import APIRouter, Depends, Request, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession
from openpyxl import Workbook
from app.database import get_db, utcnow
from app.deps import require_permission
from app.errors import ApiError
from app.audit import log_action
from app.models.medicines import Medicine
from app.models.inventory import InventoryTransaction, TransactionType
from app.models.finance import StockReceipt, MedicineSale, OperatingExpense, DailyCashReconciliation, DailySalesSummary
from app.models.users import User
from app.schemas.finance import ReceiptCreate, SaleCreate, ExpenseCreate, CashReconciliationCreate, DailySalesSummaryUpsert

router=APIRouter(prefix="/api/finance",tags=["finance"])
def _record(db, request, user, action, entity, row, data):
    log_action(db,action=action,entity_type=entity,entity_id=row.id,actor=user,after=data,request=request)

@router.post("/stock-in",status_code=201)
def stock_in(p:ReceiptCreate,request:Request,db:DbSession=Depends(get_db),user:User=Depends(require_permission("inventory:transact"))):
    m=db.get(Medicine,p.medicine_id)
    if not m or not m.is_active: raise ApiError(404,"Active medicine not found","not_found")
    at=p.occurred_at or utcnow()
    r=StockReceipt(medicine_id=m.id,quantity=p.quantity,unit_cost=p.unit_cost,supplier=p.supplier,reference_number=p.reference_number,occurred_at=at,recorded_by=user.id)
    t=InventoryTransaction(medicine_id=m.id,transaction_type=TransactionType.RECEIVED.value,quantity=p.quantity,occurred_at=at,recorded_by=user.id,reference_number=p.reference_number,notes=f"Supplier: {p.supplier or 'Not specified'}; unit cost: {p.unit_cost}")
    db.add_all([r,t]); db.flush(); _record(db,request,user,"stock.received","stock_receipt",r,{"medicine_id":m.id,"quantity":str(p.quantity),"unit_cost":str(p.unit_cost),"supplier":p.supplier}); db.commit()
    return {"id":r.id,"medicine":m.name,"quantity":r.quantity,"unit_cost":r.unit_cost,"supplier":r.supplier,"occurred_at":r.occurred_at}

@router.post("/sales",status_code=201)
def sale(p:SaleCreate,request:Request,db:DbSession=Depends(get_db),user:User=Depends(require_permission("inventory:transact"))):
    m=db.execute(select(Medicine).where(Medicine.id==p.medicine_id).with_for_update()).scalar_one_or_none()
    if not m or not m.is_active: raise ApiError(404,"Active medicine not found","not_found")
    q=db.execute(select(func.coalesce(func.sum(InventoryTransaction.quantity * __import__('sqlalchemy').case((InventoryTransaction.transaction_type.in_([TransactionType.OPENING.value,TransactionType.RECEIVED.value,TransactionType.RETURN_IN.value,TransactionType.ADJUSTMENT_POSITIVE.value]),1),else_=-1)),0)).where(InventoryTransaction.medicine_id==m.id)).scalar_one()
    if Decimal(str(q)) < p.quantity: raise ApiError(409,"Insufficient stock for this sale","insufficient_stock")
    at=p.occurred_at or utcnow()
    s=MedicineSale(medicine_id=m.id,quantity=p.quantity,unit_price=p.unit_price,payment_method=p.payment_method,occurred_at=at,recorded_by=user.id)
    t=InventoryTransaction(medicine_id=m.id,transaction_type=TransactionType.ISSUED.value,quantity=p.quantity,occurred_at=at,recorded_by=user.id,notes=f"Sale at unit price {p.unit_price}")
    db.add_all([s,t]); db.flush(); _record(db,request,user,"medicine.sold","medicine_sale",s,{"medicine_id":m.id,"quantity":str(p.quantity),"unit_price":str(p.unit_price),"payment_method":p.payment_method}); db.commit()
    return {"id":s.id,"medicine":m.name,"quantity":s.quantity,"unit_price":s.unit_price,"revenue":s.quantity*s.unit_price,"payment_method":s.payment_method,"occurred_at":s.occurred_at}

@router.post("/expenses",status_code=201)
def expense(p:ExpenseCreate,request:Request,db:DbSession=Depends(get_db),user:User=Depends(require_permission("inventory:transact"))):
    e=OperatingExpense(category=p.category.strip(),description=p.description.strip(),amount=p.amount,payment_method=p.payment_method,occurred_at=p.occurred_at or utcnow(),recorded_by=user.id)
    db.add(e); db.flush(); _record(db,request,user,"expense.recorded","operating_expense",e,{"category":e.category,"amount":str(e.amount),"payment_method":e.payment_method}); db.commit()
    return {"id":e.id,"category":e.category,"description":e.description,"amount":e.amount,"payment_method":e.payment_method,"occurred_at":e.occurred_at}

@router.get("/summary")
def summary(start:datetime|None=None,end:datetime|None=None,db:DbSession=Depends(get_db),user:User=Depends(require_permission("report:view"))):
    def total(model,col):
        q=select(func.coalesce(func.sum(col),0))
        if start:q=q.where(model.occurred_at>=start)
        if end:q=q.where(model.occurred_at<end)
        return Decimal(str(db.execute(q).scalar_one()))
    receipts=total(StockReceipt,StockReceipt.quantity)
    sales=total(MedicineSale,MedicineSale.quantity)
    from app.config import get_settings
    local_sale_day = func.date(func.timezone(get_settings().local_timezone, MedicineSale.occurred_at))
    has_summary = select(DailySalesSummary.id).where(
        DailySalesSummary.business_date == local_sale_day
    ).exists()
    legacy_revenue_query = select(func.coalesce(func.sum(MedicineSale.quantity * MedicineSale.unit_price), 0)).where(~has_summary)
    if start: legacy_revenue_query = legacy_revenue_query.where(MedicineSale.occurred_at >= start)
    if end: legacy_revenue_query = legacy_revenue_query.where(MedicineSale.occurred_at < end)
    summary_revenue_query = select(func.coalesce(func.sum(DailySalesSummary.cash_sales + DailySalesSummary.lipa_namba_sales), 0))
    if start: summary_revenue_query = summary_revenue_query.where(DailySalesSummary.business_date >= start.astimezone(__import__('zoneinfo').ZoneInfo(get_settings().local_timezone)).date())
    if end: summary_revenue_query = summary_revenue_query.where(DailySalesSummary.business_date < end.astimezone(__import__('zoneinfo').ZoneInfo(get_settings().local_timezone)).date())
    revenue = Decimal(str(db.execute(legacy_revenue_query).scalar_one())) + Decimal(str(db.execute(summary_revenue_query).scalar_one()))
    purchases=total(StockReceipt,StockReceipt.quantity*StockReceipt.unit_cost)
    expenses=total(OperatingExpense,OperatingExpense.amount)
    typesq=select(func.count(func.distinct(StockReceipt.medicine_id)))
    for model in [StockReceipt]:
        if start:typesq=typesq.where(model.occurred_at>=start)
        if end:typesq=typesq.where(model.occurred_at<end)
    return {"different_medicine_types_received":db.execute(typesq).scalar_one(),"total_units_received":receipts,"total_units_sold":sales,"sales_revenue":revenue,"purchase_cost":purchases,"operating_expenses":expenses,"gross_margin_before_operating_expenses":revenue-purchases,"net_after_purchase_cost_and_operating_expenses":revenue-purchases-expenses}


@router.get("/daily-sales")
def daily_sales(
    start: datetime | None = None,
    end: datetime | None = None,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    """Sales totals grouped by the pharmacy's configured local calendar day."""
    from app.config import get_settings

    local_day = func.date(func.timezone(get_settings().local_timezone, MedicineSale.occurred_at))
    sale_total = MedicineSale.quantity * MedicineSale.unit_price
    has_summary = select(DailySalesSummary.id).where(
        DailySalesSummary.business_date == local_day
    ).exists()
    query = select(
        local_day.label("sale_date"),
        func.count(MedicineSale.id).label("transactions"),
        func.coalesce(func.sum(MedicineSale.quantity), 0).label("units_sold"),
        func.coalesce(func.sum(sale_total), 0).label("revenue"),
        func.coalesce(func.sum(case((MedicineSale.payment_method == "CASH", sale_total), else_=0)), 0).label("cash_revenue"),
        func.coalesce(func.sum(case((MedicineSale.payment_method == "LIPA_NAMBA", sale_total), else_=0)), 0).label("lipa_namba_revenue"),
    ).where(~has_summary)
    if start:
        query = query.where(MedicineSale.occurred_at >= start)
    if end:
        query = query.where(MedicineSale.occurred_at < end)
    rows = db.execute(query.group_by(local_day)).all()
    result = {
        row.sale_date.isoformat(): {
            "date": row.sale_date.isoformat(), "transactions": row.transactions,
            "units_sold": row.units_sold, "revenue": row.revenue,
            "cash_revenue": row.cash_revenue, "lipa_namba_revenue": row.lipa_namba_revenue,
        } for row in rows
    }
    summaries = select(DailySalesSummary)
    if start:
        summaries = summaries.where(DailySalesSummary.business_date >= start.astimezone(__import__('zoneinfo').ZoneInfo(get_settings().local_timezone)).date())
    if end:
        summaries = summaries.where(DailySalesSummary.business_date < end.astimezone(__import__('zoneinfo').ZoneInfo(get_settings().local_timezone)).date())
    for row in db.execute(summaries).scalars():
        result[row.business_date.isoformat()] = {
            "date": row.business_date.isoformat(), "transactions": 0, "units_sold": 0,
            "revenue": row.total_sales, "cash_revenue": row.cash_sales,
            "lipa_namba_revenue": row.lipa_namba_sales,
        }
    return sorted(result.values(), key=lambda item: item["date"], reverse=True)


@router.get("/daily-sales-summary")
def get_daily_sales_summary(
    business_date: date,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    row = db.execute(
        select(DailySalesSummary).where(DailySalesSummary.business_date == business_date)
    ).scalar_one_or_none()
    if row is None:
        return None
    return {
        "id": row.id,
        "business_date": row.business_date.isoformat(),
        "cash_sales": row.cash_sales,
        "lipa_namba_sales": row.lipa_namba_sales,
        "total_sales": row.total_sales,
        "notes": row.notes,
        "recorded_by": row.recorded_by,
        "updated_at": row.updated_at,
    }


@router.put("/daily-sales-summary")
def upsert_daily_sales_summary(
    p: DailySalesSummaryUpsert,
    request: Request,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("inventory:transact")),
):
    row = db.execute(
        select(DailySalesSummary)
        .where(DailySalesSummary.business_date == p.business_date)
        .with_for_update()
    ).scalar_one_or_none()
    created = row is None
    if row is None:
        row = DailySalesSummary(
            business_date=p.business_date,
            cash_sales=p.cash_sales,
            lipa_namba_sales=p.lipa_namba_sales,
            notes=p.notes.strip() if p.notes else None,
            recorded_by=user.id,
        )
        db.add(row)
    else:
        row.cash_sales = p.cash_sales
        row.lipa_namba_sales = p.lipa_namba_sales
        row.notes = p.notes.strip() if p.notes else None
        row.recorded_by = user.id
    try:
        db.flush()
        _record(
            db, request, user,
            "daily_sales.created" if created else "daily_sales.updated",
            "daily_sales_summary", row,
            {
                "business_date": row.business_date.isoformat(),
                "cash_sales": str(row.cash_sales),
                "lipa_namba_sales": str(row.lipa_namba_sales),
                "total_sales": str(row.total_sales),
            },
        )
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "Daily sales summary already saved; reload and update it", "daily_sales_conflict")
    return {
        "id": row.id,
        "business_date": row.business_date.isoformat(),
        "cash_sales": row.cash_sales,
        "lipa_namba_sales": row.lipa_namba_sales,
        "total_sales": row.total_sales,
        "notes": row.notes,
        "recorded_by": row.recorded_by,
        "updated_at": row.updated_at,
    }


@router.post("/cash-reconciliation", status_code=201)
def create_cash_reconciliation(
    p: CashReconciliationCreate,
    request: Request,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("inventory:transact")),
):
    if p.cash_sales is None:
        from app.config import get_settings
        local_day = func.date(func.timezone(get_settings().local_timezone, MedicineSale.occurred_at))
        daily_summary = db.execute(
            select(DailySalesSummary).where(DailySalesSummary.business_date == p.business_date)
        ).scalar_one_or_none()
        if daily_summary is not None:
            cash_sales = daily_summary.cash_sales
        else:
            cash_sales = db.execute(
                select(func.coalesce(func.sum(MedicineSale.quantity * MedicineSale.unit_price), 0))
                .where(local_day == p.business_date, MedicineSale.payment_method == "CASH")
            ).scalar_one()
    else:
        cash_sales = p.cash_sales
    if p.cash_expenses is None:
        from app.config import get_settings
        local_expense_day = func.date(func.timezone(get_settings().local_timezone, OperatingExpense.occurred_at))
        cash_expenses = db.execute(select(func.coalesce(func.sum(OperatingExpense.amount), 0)).where(local_expense_day == p.business_date, OperatingExpense.payment_method == "CASH")).scalar_one()
    else:
        cash_expenses = p.cash_expenses
    row = DailyCashReconciliation(business_date=p.business_date, opening_cash=p.opening_cash, cash_sales=cash_sales, cash_expenses=cash_expenses, other_cash_in=p.other_cash_in, actual_cash=p.actual_cash, notes=p.notes.strip() if p.notes else None, recorded_by=user.id)
    row.expected_cash = p.opening_cash + cash_sales + p.other_cash_in - cash_expenses
    db.add(row)
    try:
        db.flush()
        _record(db, request, user, "cash.reconciled", "daily_cash_reconciliation", row, {
            "business_date": p.business_date.isoformat(),
            "expected_cash": str(row.expected_cash),
            "actual_cash": str(row.actual_cash),
            "variance": str(row.variance),
        })
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "Cash reconciliation already exists for this date", "duplicate_cash_reconciliation")
    except Exception:
        db.rollback()
        raise
    return _cash_reconciliation_payload(row)


def _cash_reconciliation_payload(row: DailyCashReconciliation):
    expected = row.opening_cash + row.cash_sales + row.other_cash_in - row.cash_expenses
    return {
        "id": row.id,
        "business_date": row.business_date.isoformat(),
        "opening_cash": row.opening_cash,
        "cash_sales": row.cash_sales,
        "cash_expenses": row.cash_expenses,
        "other_cash_in": row.other_cash_in,
        "expected_cash": expected,
        "actual_cash": row.actual_cash,
        "variance": row.actual_cash - expected,
        "notes": row.notes,
        "recorded_by": row.recorded_by,
    }


@router.get("/cash-reconciliation")
def list_cash_reconciliations(
    start: datetime | None = None,
    end: datetime | None = None,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    query = select(DailyCashReconciliation)
    if start:
        query = query.where(DailyCashReconciliation.business_date >= start.replace(tzinfo=None))
    if end:
        query = query.where(DailyCashReconciliation.business_date < end.replace(tzinfo=None))
    rows = db.execute(query.order_by(DailyCashReconciliation.business_date.desc()).limit(500)).scalars().all()
    return [_cash_reconciliation_payload(row) for row in rows]


@router.get("/receipts")
def list_receipts(
    start: datetime | None = None,
    end: datetime | None = None,
    medicine_id: int | None = None,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    q = select(StockReceipt, Medicine.name).join(Medicine, Medicine.id == StockReceipt.medicine_id)
    if start:
        q = q.where(StockReceipt.occurred_at >= start)
    if end:
        q = q.where(StockReceipt.occurred_at < end)
    if medicine_id:
        q = q.where(StockReceipt.medicine_id == medicine_id)
    rows = db.execute(q.order_by(StockReceipt.occurred_at.desc(), StockReceipt.id.desc()).limit(500)).all()
    return [
        {"id": r.id, "medicine_id": r.medicine_id, "medicine_name": name,
         "quantity": r.quantity, "unit_cost": r.unit_cost,
         "purchase_total": r.quantity * r.unit_cost, "supplier": r.supplier,
         "reference_number": r.reference_number, "occurred_at": r.occurred_at}
        for r, name in rows
    ]


@router.get("/sales")
def list_sales(
    start: datetime | None = None,
    end: datetime | None = None,
    medicine_id: int | None = None,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    q = select(MedicineSale, Medicine.name).join(Medicine, Medicine.id == MedicineSale.medicine_id)
    if start:
        q = q.where(MedicineSale.occurred_at >= start)
    if end:
        q = q.where(MedicineSale.occurred_at < end)
    if medicine_id:
        q = q.where(MedicineSale.medicine_id == medicine_id)
    rows = db.execute(q.order_by(MedicineSale.occurred_at.desc(), MedicineSale.id.desc()).limit(500)).all()
    return [
        {"id": r.id, "medicine_id": r.medicine_id, "medicine_name": name,
         "quantity": r.quantity, "unit_price": r.unit_price,
         "revenue": r.quantity * r.unit_price, "payment_method": r.payment_method, "occurred_at": r.occurred_at}
        for r, name in rows
    ]


@router.get("/expenses")
def list_expenses(
    start: datetime | None = None,
    end: datetime | None = None,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    q = select(OperatingExpense)
    if start:
        q = q.where(OperatingExpense.occurred_at >= start)
    if end:
        q = q.where(OperatingExpense.occurred_at < end)
    rows = db.execute(q.order_by(OperatingExpense.occurred_at.desc(), OperatingExpense.id.desc()).limit(500)).scalars().all()
    return [
        {"id": r.id, "category": r.category, "description": r.description,
         "amount": r.amount, "payment_method": r.payment_method, "occurred_at": r.occurred_at}
        for r in rows
    ]


@router.get("/export.xlsx")
def export_finance_report(
    start: datetime | None = None,
    end: datetime | None = None,
    db: DbSession = Depends(get_db),
    user: User = Depends(require_permission("report:view")),
):
    """Download a workbook containing the selected period's finance ledgers."""
    workbook = Workbook()
    sales_sheet = workbook.active
    sales_sheet.title = "Sales"
    sales_sheet.append(["Date", "Medicine", "Quantity", "Unit price (TZS)", "Revenue (TZS)", "Payment method"])
    sales_query = select(MedicineSale, Medicine.name).join(Medicine, Medicine.id == MedicineSale.medicine_id)
    if start:
        sales_query = sales_query.where(MedicineSale.occurred_at >= start)
    if end:
        sales_query = sales_query.where(MedicineSale.occurred_at < end)
    for sale_row, medicine_name in db.execute(sales_query.order_by(MedicineSale.occurred_at)).all():
        sales_sheet.append([sale_row.occurred_at.replace(tzinfo=None), medicine_name, float(sale_row.quantity), float(sale_row.unit_price), float(sale_row.quantity * sale_row.unit_price), sale_row.payment_method])

    daily_sheet = workbook.create_sheet("Daily Sales Summary")
    daily_sheet.append(["Business date", "Cash sales (TZS)", "Lipa Namba sales (TZS)", "Total sales (TZS)", "Notes"])
    daily_query = select(DailySalesSummary)
    if start:
        daily_query = daily_query.where(DailySalesSummary.business_date >= start.date())
    if end:
        daily_query = daily_query.where(DailySalesSummary.business_date < end.date())
    for daily_row in db.execute(daily_query.order_by(DailySalesSummary.business_date)).scalars():
        daily_sheet.append([daily_row.business_date, float(daily_row.cash_sales), float(daily_row.lipa_namba_sales), float(daily_row.total_sales), daily_row.notes])

    expense_sheet = workbook.create_sheet("Expenses")
    expense_sheet.append(["Date", "Category", "Description", "Amount (TZS)", "Payment method"])
    expense_query = select(OperatingExpense)
    if start:
        expense_query = expense_query.where(OperatingExpense.occurred_at >= start)
    if end:
        expense_query = expense_query.where(OperatingExpense.occurred_at < end)
    for expense_row in db.execute(expense_query.order_by(OperatingExpense.occurred_at)).scalars():
        expense_sheet.append([expense_row.occurred_at.replace(tzinfo=None), expense_row.category, expense_row.description, float(expense_row.amount), expense_row.payment_method])

    receipts_sheet = workbook.create_sheet("Stock In")
    receipts_sheet.append(["Date", "Medicine", "Quantity", "Unit cost (TZS)", "Total cost (TZS)", "Supplier", "Reference"])
    receipt_query = select(StockReceipt, Medicine.name).join(Medicine, Medicine.id == StockReceipt.medicine_id)
    if start:
        receipt_query = receipt_query.where(StockReceipt.occurred_at >= start)
    if end:
        receipt_query = receipt_query.where(StockReceipt.occurred_at < end)
    for receipt_row, medicine_name in db.execute(receipt_query.order_by(StockReceipt.occurred_at)).all():
        receipts_sheet.append([receipt_row.occurred_at.replace(tzinfo=None), medicine_name, float(receipt_row.quantity), float(receipt_row.unit_cost), float(receipt_row.quantity * receipt_row.unit_cost), receipt_row.supplier, receipt_row.reference_number])

    cash_sheet = workbook.create_sheet("Cash Reconciliation")
    cash_sheet.append(["Business date", "Opening cash", "Cash sales", "Cash expenses", "Other cash in", "Expected cash", "Actual cash", "Variance", "Notes"])
    cash_query = select(DailyCashReconciliation)
    if start:
        cash_query = cash_query.where(DailyCashReconciliation.business_date >= start.date())
    if end:
        cash_query = cash_query.where(DailyCashReconciliation.business_date < end.date())
    for cash_row in db.execute(cash_query.order_by(DailyCashReconciliation.business_date)).scalars():
        payload = _cash_reconciliation_payload(cash_row)
        cash_sheet.append([cash_row.business_date, float(cash_row.opening_cash), float(cash_row.cash_sales), float(cash_row.cash_expenses), float(cash_row.other_cash_in), float(payload["expected_cash"]), float(cash_row.actual_cash), float(payload["variance"]), cash_row.notes])

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            letter = column[0].column_letter
            width = min(max(max(len(str(cell.value or "")) for cell in column) + 2, 12), 36)
            sheet.column_dimensions[letter].width = width

    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    filename = f"pharmacy-finance-{start.date().isoformat() if start else 'all'}-{end.date().isoformat() if end else 'all'}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
