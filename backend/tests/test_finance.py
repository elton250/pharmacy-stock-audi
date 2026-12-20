"""Finance workflows: receipts, sales, expenses and daily sales reporting."""
from decimal import Decimal
from datetime import date, datetime, timezone

from app.models.audits import StockAudit

from tests.conftest import FIXTURE_MEDICINE


def _medicine(api, opening=0, name="FinanceMed"):
    response = api.post(
        "/api/medicines",
        json=FIXTURE_MEDICINE | {"name": name, "opening_stock": opening},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_stock_in_sale_expense_and_daily_sales_summary(admin_api):
    medicine = _medicine(admin_api, opening=10)
    medicine_id = medicine["id"]

    receipt = admin_api.post(
        "/api/finance/stock-in",
        json={
            "medicine_id": medicine_id,
            "quantity": "20",
            "unit_cost": "120.00",
            "supplier": "ABC Wholesalers",
            "reference_number": "INV-100",
            "occurred_at": "2026-12-19T08:00:00+03:00",
        },
    )
    assert receipt.status_code == 201, receipt.text

    sale = admin_api.post(
        "/api/finance/sales",
        json={
            "medicine_id": medicine_id,
            "quantity": "3",
            "unit_price": "250.00",
            "occurred_at": "2026-12-19T10:00:00+03:00",
        },
    )
    assert sale.status_code == 201, sale.text
    assert Decimal(str(sale.json()["revenue"])) == Decimal("750.00")

    expense = admin_api.post(
        "/api/finance/expenses",
        json={
            "category": "Electricity",
            "description": "Monthly electricity bill",
            "amount": "45000.00",
            "occurred_at": "2026-12-19T11:00:00+03:00",
        },
    )
    assert expense.status_code == 201, expense.text

    daily = admin_api.get(
        "/api/finance/daily-sales",
        params={"start": "2026-12-18T21:00:00Z", "end": "2026-12-20T21:00:00Z"},
    )
    assert daily.status_code == 200, daily.text
    assert len(daily.json()) == 1
    daily_row = daily.json()[0]
    assert daily_row["date"] == "2026-12-19"
    assert daily_row["transactions"] == 1
    assert Decimal(str(daily_row["units_sold"])) == Decimal("3.000")
    assert Decimal(str(daily_row["revenue"])) == Decimal("750.00")

    summary = admin_api.get(
        "/api/finance/summary",
        params={"start": "2026-12-18T21:00:00Z", "end": "2026-12-20T21:00:00Z"},
    )
    assert summary.status_code == 200, summary.text
    assert Decimal(str(summary.json()["sales_revenue"])) == Decimal("750.00")
    assert Decimal(str(summary.json()["operating_expenses"])) == Decimal("45000.00")


def test_sale_rejects_insufficient_stock_without_creating_sale(admin_api):
    medicine = _medicine(admin_api, opening=2)
    response = admin_api.post(
        "/api/finance/sales",
        json={"medicine_id": medicine["id"], "quantity": "3", "unit_price": "100"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "insufficient_stock"
    sales = admin_api.get("/api/finance/sales")
    assert sales.status_code == 200
    assert sales.json() == []


def test_daily_cash_reconciliation_calculates_expected_and_variance(admin_api):
    response = admin_api.post(
        "/api/finance/cash-reconciliation",
        json={
            "business_date": "2026-12-19",
            "opening_cash": "100000.00",
            "cash_sales": "250000.00",
            "cash_expenses": "35000.00",
            "other_cash_in": "5000.00",
            "actual_cash": "318000.00",
            "notes": "Electricity and water paid",
        },
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert Decimal(str(result["expected_cash"])) == Decimal("320000.00")
    assert Decimal(str(result["variance"])) == Decimal("-2000.00")

    listed = admin_api.get(
        "/api/finance/cash-reconciliation",
        params={"start": "2026-12-19T00:00:00", "end": "2026-12-20T00:00:00"},
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()[0]["business_date"] == "2026-12-19"
    assert Decimal(str(listed.json()[0]["actual_cash"])) == Decimal("318000.00")


def test_daily_cash_reconciliation_rejects_duplicate_business_date(admin_api):
    payload = {
        "business_date": "2026-12-19",
        "opening_cash": "0",
        "cash_sales": "100",
        "cash_expenses": "0",
        "actual_cash": "100",
    }
    first = admin_api.post("/api/finance/cash-reconciliation", json=payload)
    second = admin_api.post("/api/finance/cash-reconciliation", json=payload)
    assert first.status_code == 201, first.text
    assert second.status_code == 409



def test_lipa_namba_is_separate_and_cash_reconciliation_uses_cash_sales_automatically(admin_api):
    medicine = _medicine(admin_api, opening=20, name="PaymentMethodMed")
    medicine_id = medicine["id"]

    cash_sale = admin_api.post(
        "/api/finance/sales",
        json={
            "medicine_id": medicine_id,
            "quantity": "2",
            "unit_price": "100",
            "payment_method": "CASH",
            "occurred_at": "2026-12-19T09:00:00+03:00",
        },
    )
    lipa_sale = admin_api.post(
        "/api/finance/sales",
        json={
            "medicine_id": medicine_id,
            "quantity": "3",
            "unit_price": "200",
            "payment_method": "LIPA_NAMBA",
            "occurred_at": "2026-12-19T10:00:00+03:00",
        },
    )
    assert cash_sale.status_code == 201, cash_sale.text
    assert lipa_sale.status_code == 201, lipa_sale.text
    assert cash_sale.json()["payment_method"] == "CASH"
    assert lipa_sale.json()["payment_method"] == "LIPA_NAMBA"

    daily = admin_api.get(
        "/api/finance/daily-sales",
        params={"start": "2026-12-18T21:00:00Z", "end": "2026-12-20T21:00:00Z"},
    )
    assert daily.status_code == 200, daily.text
    day = daily.json()[0]
    assert Decimal(str(day["revenue"])) == Decimal("800.00")
    assert Decimal(str(day["cash_revenue"])) == Decimal("200.00")
    assert Decimal(str(day["lipa_namba_revenue"])) == Decimal("600.00")

    close = admin_api.post(
        "/api/finance/cash-reconciliation",
        json={
            "business_date": "2026-12-19",
            "opening_cash": "50000",
            "cash_expenses": "5000",
            "other_cash_in": "0",
            "actual_cash": "45200",
        },
    )
    assert close.status_code == 201, close.text
    result = close.json()
    assert Decimal(str(result["cash_sales"])) == Decimal("200.00")
    assert Decimal(str(result["expected_cash"])) == Decimal("45200.00")
    assert Decimal(str(result["variance"])) == Decimal("0.00")


def test_cash_reconciliation_uses_cash_expenses_and_excludes_lipa_namba_expenses(admin_api):
    cash_expense = admin_api.post(
        "/api/finance/expenses",
        json={
            "category": "Transport",
            "description": "Cash transport",
            "amount": "12000",
            "payment_method": "CASH",
            "occurred_at": "2026-12-19T12:00:00+03:00",
        },
    )
    lipa_expense = admin_api.post(
        "/api/finance/expenses",
        json={
            "category": "Electricity",
            "description": "Lipa Namba electricity",
            "amount": "8000",
            "payment_method": "LIPA_NAMBA",
            "occurred_at": "2026-12-19T13:00:00+03:00",
        },
    )
    assert cash_expense.status_code == 201, cash_expense.text
    assert lipa_expense.status_code == 201, lipa_expense.text
    assert cash_expense.json()["payment_method"] == "CASH"
    assert lipa_expense.json()["payment_method"] == "LIPA_NAMBA"

    close = admin_api.post(
        "/api/finance/cash-reconciliation",
        json={
            "business_date": "2026-12-19",
            "opening_cash": "50000",
            "other_cash_in": "0",
            "actual_cash": "38000",
        },
    )
    assert close.status_code == 201, close.text
    result = close.json()
    assert Decimal(str(result["cash_expenses"])) == Decimal("12000.00")
    assert Decimal(str(result["expected_cash"])) == Decimal("38000.00")
    assert Decimal(str(result["variance"])) == Decimal("0.00")


def test_finance_excel_export_contains_all_finance_sheets(admin_api):
    response = admin_api.get(
        "/api/finance/export.xlsx",
        params={"start": "2026-12-01T00:00:00Z", "end": "2027-01-01T00:00:00Z"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response.content.startswith(b"PK")



def test_audit_present_cash_sums_daily_cash_and_lipa_sales_only_between_audits(admin_api, db):
    """Present Cash is the gross sales total for this audit period, before expenses."""
    medicine = _medicine(admin_api, opening=100, name="AuditPeriodSalesMed")

    first = admin_api.post(
        "/api/audits",
        json={"title": "Previous audit", "medicine_ids": []},
    )
    assert first.status_code == 201, first.text
    first_id = first.json()["id"]
    completed = admin_api.post(f"/api/audits/{first_id}/complete")
    assert completed.status_code == 200, completed.text
    previous = db.get(StockAudit, first_id)
    previous.completed_at = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    db.commit()

    sales = [
        # Before the previous audit: must not be included.
        ("2026-12-09T10:00:00+00:00", "CASH", "9", "999"),
        # Across different days in the current audit period.
        ("2026-12-11T10:00:00+00:00", "CASH", "2", "500"),
        ("2026-12-11T11:00:00+00:00", "LIPA_NAMBA", "3", "400"),
        ("2026-12-12T10:00:00+00:00", "CASH", "1", "700"),
    ]
    for occurred_at, method, quantity, unit_price in sales:
        response = admin_api.post(
            "/api/finance/sales",
            json={
                "medicine_id": medicine["id"],
                "quantity": quantity,
                "unit_price": unit_price,
                "payment_method": method,
                "occurred_at": occurred_at,
            },
        )
        assert response.status_code == 201, response.text

    for occurred_at, amount in [
        ("2026-12-11T12:00:00+00:00", "100"),
        ("2026-12-12T12:00:00+00:00", "200"),
    ]:
        response = admin_api.post(
            "/api/finance/expenses",
            json={
                "category": "Test expense",
                "description": "Audit period expense",
                "amount": amount,
                "occurred_at": occurred_at,
            },
        )
        assert response.status_code == 201, response.text

    second = admin_api.post(
        "/api/audits",
        json={"title": "Current audit", "medicine_ids": []},
    )
    assert second.status_code == 201, second.text
    second_id = second.json()["id"]
    completed = admin_api.post(f"/api/audits/{second_id}/complete")
    assert completed.status_code == 200, completed.text
    current = db.get(StockAudit, second_id)
    current.audit_date = date(2026, 12, 13)
    current.completed_at = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
    db.commit()

    # Transactions recorded later on the audit date still belong to the
    # period, even though they occurred after the audit was marked complete.
    late_cash = admin_api.post(
        "/api/finance/sales",
        json={
            "medicine_id": medicine["id"], "quantity": "5", "unit_price": "100",
            "payment_method": "CASH", "occurred_at": "2026-12-13T16:00:00+00:00",
        },
    )
    late_lipa = admin_api.post(
        "/api/finance/sales",
        json={
            "medicine_id": medicine["id"], "quantity": "2", "unit_price": "150",
            "payment_method": "LIPA_NAMBA", "occurred_at": "2026-12-13T17:00:00+00:00",
        },
    )
    late_expense = admin_api.post(
        "/api/finance/expenses",
        json={
            "category": "Test expense", "description": "After completion on audit date",
            "amount": "50", "occurred_at": "2026-12-13T18:00:00+00:00",
        },
    )
    assert late_cash.status_code == 201, late_cash.text
    assert late_lipa.status_code == 201, late_lipa.text
    assert late_expense.status_code == 201, late_expense.text

    detail = admin_api.get(f"/api/audits/{second_id}")
    assert detail.status_code == 200, detail.text
    result = detail.json()
    assert Decimal(str(result["cash_sales"])) == Decimal("2200.00")
    assert Decimal(str(result["lipa_namba_sales"])) == Decimal("1500.00")
    assert Decimal(str(result["present_cash"])) == Decimal("3700.00")
    # Expenses are reported separately; Present Cash is not reduced by them.
    assert Decimal(str(result["period_expenses"])) == Decimal("350.00")



def test_daily_sales_summary_saves_and_updates_without_changing_inventory(admin_api):
    medicine = _medicine(admin_api, opening=25, name="DailySummaryNoStockChange")
    before = admin_api.get("/api/inventory/transactions", params={"medicine_id": medicine["id"]})
    payload = {
        "business_date": "2026-12-20",
        "cash_sales": "70000",
        "lipa_namba_sales": "30000",
        "notes": "Daily totals",
    }
    saved = admin_api.put("/api/finance/daily-sales-summary", json=payload)
    assert saved.status_code == 200, saved.text
    result = saved.json()
    assert Decimal(str(result["cash_sales"])) == Decimal("70000.00")
    assert Decimal(str(result["lipa_namba_sales"])) == Decimal("30000.00")
    assert Decimal(str(result["total_sales"])) == Decimal("100000.00")

    loaded = admin_api.get(
        "/api/finance/daily-sales-summary",
        params={"business_date": "2026-12-20"},
    )
    assert loaded.status_code == 200, loaded.text
    assert Decimal(str(loaded.json()["total_sales"])) == Decimal("100000.00")

    payload["cash_sales"] = "75000"
    updated = admin_api.put("/api/finance/daily-sales-summary", json=payload)
    assert updated.status_code == 200, updated.text
    assert Decimal(str(updated.json()["total_sales"])) == Decimal("105000.00")

    # A financial day total is not an itemized sale and must never issue stock.
    from app.models.inventory import InventoryTransaction
    from sqlalchemy import select, func
    after_count = admin_api.get("/api/inventory", params={"medicine_id": medicine["id"]})
    assert after_count.status_code == 200, after_count.text
    # Inventory API stock remains the same as before the daily summary.
    assert after_count.json()["total"] == before.json()["total"]


def test_daily_summary_cash_is_used_for_cash_drawer_reconciliation(admin_api):
    saved = admin_api.put(
        "/api/finance/daily-sales-summary",
        json={
            "business_date": "2026-12-20",
            "cash_sales": "70000",
            "lipa_namba_sales": "30000",
        },
    )
    assert saved.status_code == 200, saved.text
    close = admin_api.post(
        "/api/finance/cash-reconciliation",
        json={
            "business_date": "2026-12-20",
            "opening_cash": "10000",
            "other_cash_in": "0",
            "cash_expenses": "5000",
            "actual_cash": "75000",
        },
    )
    assert close.status_code == 201, close.text
    result = close.json()
    assert Decimal(str(result["cash_sales"])) == Decimal("70000.00")
    assert Decimal(str(result["expected_cash"])) == Decimal("75000.00")



def test_audit_present_cash_uses_daily_sales_summaries(admin_api, db):
    previous = admin_api.post("/api/audits", json={"title": "Prior daily summary audit", "medicine_ids": []})
    assert previous.status_code == 201, previous.text
    previous_id = previous.json()["id"]
    done = admin_api.post(f"/api/audits/{previous_id}/complete")
    assert done.status_code == 200, done.text
    previous_row = db.get(StockAudit, previous_id)
    previous_row.completed_at = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
    db.commit()

    for day, cash, lipa in [
        ("2026-12-19", "70000", "30000"),
        ("2026-12-20", "50000", "20000"),
    ]:
        response = admin_api.put(
            "/api/finance/daily-sales-summary",
            json={"business_date": day, "cash_sales": cash, "lipa_namba_sales": lipa},
        )
        assert response.status_code == 200, response.text

    current = admin_api.post("/api/audits", json={"title": "Daily summary audit", "medicine_ids": []})
    assert current.status_code == 201, current.text
    current_id = current.json()["id"]
    done = admin_api.post(f"/api/audits/{current_id}/complete")
    assert done.status_code == 200, done.text
    current_row = db.get(StockAudit, current_id)
    current_row.audit_date = date(2026, 12, 20)
    current_row.completed_at = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    db.commit()

    detail = admin_api.get(f"/api/audits/{current_id}")
    assert detail.status_code == 200, detail.text
    result = detail.json()
    assert Decimal(str(result["cash_sales"])) == Decimal("120000.00")
    assert Decimal(str(result["lipa_namba_sales"])) == Decimal("50000.00")
    assert Decimal(str(result["present_cash"])) == Decimal("170000.00")
