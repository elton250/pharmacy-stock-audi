"""Monthly audit cutoff behavior and audit-linked static count rules."""
import uuid
from decimal import Decimal

from tests.test_variance import _bootstrap, _count_and_complete
from tests.conftest import login

def test_monthly_audit_excludes_stock_received_after_cutoff(api):
    """Post-start receipts remain live stock but do not change this audit's snapshot."""
    shortage, _, _ = _bootstrap(api)
    api.post("/api/auth/logout")
    login(api, "pharma1", "pharmapass123")
    audit_resp = api.post(
        "/api/audits",
        json={"title": "Monthly stock audit", "medicine_ids": [shortage["id"]]},
    )
    assert audit_resp.status_code == 201, audit_resp.text
    audit = audit_resp.json()
    assert Decimal(audit["items"][0]["expected_stock"]) == Decimal("120")

    # A delivery arrives after the audit cutoff. It must be included in live
    # stock, but excluded from the physical variance for this audit.
    receipt = api.post(
        "/api/inventory/transactions",
        json={"medicine_id": shortage["id"], "transaction_type": "RECEIVED", "quantity": 50},
    )
    assert receipt.status_code == 201, receipt.text

    api.post("/api/auth/logout")
    login(api, "counter1", "counterpass123")
    _count_and_complete(api, shortage, 165, audit_id=audit["id"])

    api.post("/api/auth/logout")
    login(api, "pharma1", "pharmapass123")
    detail = api.get(f"/api/audits/{audit['id']}")
    assert detail.status_code == 200, detail.text
    item = detail.json()["items"][0]
    assert Decimal(item["expected_stock"]) == Decimal("120")
    assert Decimal(item["physical_stock"]) == Decimal("115")
    assert Decimal(item["variance"]) == Decimal("-5")
    assert Decimal(item["new_items"]) == Decimal("50")


def test_audit_linked_count_rejects_new_items_mode(api):
    """Monthly audit counts are CURRENT-only; receipts must use Stock In."""
    shortage, _, _ = _bootstrap(api)
    api.post("/api/auth/logout")
    login(api, "pharma1", "pharmapass123")
    audit = api.post(
        "/api/audits",
        json={"title": "Monthly stock audit", "medicine_ids": [shortage["id"]]},
    ).json()

    api.post("/api/auth/logout")
    login(api, "counter1", "counterpass123")
    session = api.post(
        "/api/counting/sessions",
        json={"medicine_id": shortage["id"], "stock_audit_id": audit["id"]},
    ).json()
    response = api.post(
        f"/api/counting/sessions/{session['id']}/counts",
        json={
            "idempotency_key": str(uuid.uuid4()),
            "count_mode": "NEW",
            "lines": [{"quantity": 10}],
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "audit_current_only"
