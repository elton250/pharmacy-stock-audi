"""Finance workflows: receipts, sales, expenses and daily sales reporting."""
from decimal import Decimal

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
