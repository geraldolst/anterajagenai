"""
Unit tests for POST /topup, POST /pay, POST /transfer, GET /transactions.
Test flow and data match the PDF assessment scenarios exactly.
"""
import threading
import time
from tests.conftest import run_worker_once


class TestTopUp:
    """POST /topup — PDF Scenario 3"""

    def test_topup_success(self, client, auth_headers):
        """Top up Rp 500,000 — exact PDF scenario."""
        resp = client.post("/topup", json={"amount": 500000}, headers=auth_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "SUCCESS"

        result = body["result"]
        assert "top_up_id"     in result
        assert result["amount_top_up"]  == 500000
        assert result["balance_before"] == 0
        assert result["balance_after"]  == 500000
        assert "created_date"  in result

    def test_topup_unauthenticated_no_token(self, client):
        """No Authorization header → {"message": "Unauthenticated"}."""
        resp = client.post("/topup", json={"amount": 100000})
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}

    def test_topup_unauthenticated_invalid_token(self, client):
        """Invalid JWT → {"message": "Unauthenticated"}."""
        resp = client.post("/topup", json={"amount": 100000},
                           headers={"Authorization": "Bearer bad.token"})
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}

    def test_topup_balance_accumulates(self, client, auth_headers):
        """Two consecutive top-ups accumulate balance correctly."""
        client.post("/topup", json={"amount": 200000}, headers=auth_headers)
        resp = client.post("/topup", json={"amount": 300000}, headers=auth_headers)
        r = resp.json()["result"]
        assert r["balance_before"] == 200000
        assert r["balance_after"]  == 500000


class TestPayment:
    """POST /pay — PDF Scenario 4"""

    def test_payment_success(self, client, topped_up_headers):
        """Pay Rp 100,000 for 'Pulsa Telkomsel 100k' — exact PDF scenario."""
        resp = client.post("/pay", json={
            "amount":  100000,
            "remarks": "Pulsa Telkomsel 100k",
        }, headers=topped_up_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "SUCCESS"

        result = body["result"]
        assert "payment_id"     in result
        assert result["amount"]          == 100000
        assert result["remarks"]         == "Pulsa Telkomsel 100k"
        assert result["balance_before"]  == 500000
        assert result["balance_after"]   == 400000
        assert "created_date"   in result

    def test_payment_insufficient_balance(self, client, auth_headers):
        """Balance 0, pay Rp 100,000 → {"message": "Balance is not enough"}."""
        resp = client.post("/pay", json={"amount": 100000, "remarks": "Test"},
                           headers=auth_headers)
        assert resp.status_code == 400
        assert resp.json() == {"message": "Balance is not enough"}

    def test_payment_unauthenticated(self, client):
        """No token → {"message": "Unauthenticated"}."""
        resp = client.post("/pay", json={"amount": 10000, "remarks": "Test"})
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}

    def test_payment_exact_balance(self, client, topped_up_headers):
        """Paying exactly the full balance leaves balance_after = 0."""
        resp = client.post("/pay", json={"amount": 500000, "remarks": "Habis"},
                           headers=topped_up_headers)
        assert resp.status_code == 200
        assert resp.json()["result"]["balance_after"] == 0


class TestTransfer:
    """POST /transfer — PDF Scenario 5 (background worker)"""

    def _submit_transfer_with_worker(self, client, headers, target_id, amount, remarks):
        """
        Submit the transfer request in a background thread while this thread
        runs the worker once after a short delay, simulating background execution.
        """
        result_box = {}

        def call_api():
            r = client.post("/transfer", json={
                "target_user": target_id,
                "amount":      amount,
                "remarks":     remarks,
            }, headers=headers)
            result_box["resp"] = r

        t = threading.Thread(target=call_api)
        t.start()
        time.sleep(0.4)     # give the endpoint time to INSERT the task
        run_worker_once()   # process all PENDING tasks synchronously
        t.join(timeout=15)
        return result_box.get("resp")

    def test_transfer_success(self, client, topped_up_headers, registered_user, second_user):
        """
        Transfer Rp 30,000 with remarks 'Hadiah Ultah' after paying 100k.
        Mirrors the PDF flow: topup 500k → pay 100k (balance 400k) → transfer 30k.
        """
        # Pay 100k first to reach PDF state (balance 400k)
        client.post("/pay", json={"amount": 100000, "remarks": "Pulsa"},
                    headers=topped_up_headers)

        resp = self._submit_transfer_with_worker(
            client, topped_up_headers,
            second_user["user_id"], 30000, "Hadiah Ultah"
        )
        assert resp is not None
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "SUCCESS"

        result = body["result"]
        assert "transfer_id"    in result
        assert result["amount"]          == 30000
        assert result["remarks"]         == "Hadiah Ultah"
        assert result["balance_before"]  == 400000
        assert result["balance_after"]   == 370000
        assert "created_date"   in result

    def test_transfer_insufficient_balance(self, client, auth_headers, second_user):
        """Balance 0, transfer Rp 30,000 → fast-path 400 (no worker needed)."""
        resp = client.post("/transfer", json={
            "target_user": second_user["user_id"],
            "amount":      30000,
            "remarks":     "Test",
        }, headers=auth_headers)
        assert resp.status_code == 400
        assert resp.json() == {"message": "Balance is not enough"}

    def test_transfer_unauthenticated(self, client, second_user):
        """No token → {"message": "Unauthenticated"}."""
        resp = client.post("/transfer", json={
            "target_user": second_user["user_id"],
            "amount": 1000, "remarks": "X",
        })
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}

    def test_transfer_target_not_found(self, client, topped_up_headers):
        """Unknown target UUID → 404."""
        resp = client.post("/transfer", json={
            "target_user": "00000000-0000-0000-0000-000000000000",
            "amount": 1000, "remarks": "Ghost",
        }, headers=topped_up_headers)
        assert resp.status_code == 404

    def test_transfer_to_self(self, client, topped_up_headers, registered_user):
        """Cannot transfer to own user_id → 400."""
        resp = client.post("/transfer", json={
            "target_user": registered_user["user_id"],
            "amount": 1000, "remarks": "Loop",
        }, headers=topped_up_headers)
        assert resp.status_code == 400


class TestTransactions:
    """GET /transactions — PDF Scenario 6"""

    def test_transactions_empty(self, client, auth_headers):
        """Freshly registered user has no transactions."""
        resp = client.get("/transactions", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json() == {"status": "SUCCESS", "result": []}

    def test_transactions_after_topup(self, client, auth_headers):
        """After topup: one CREDIT entry with top_up_id key."""
        client.post("/topup", json={"amount": 500000}, headers=auth_headers)
        resp = client.get("/transactions", headers=auth_headers)
        result = resp.json()["result"]
        assert len(result) == 1
        txn = result[0]
        assert "top_up_id"          in txn
        assert txn["transaction_type"] == "CREDIT"
        assert txn["amount"]           == 500000
        assert txn["balance_before"]   == 0
        assert txn["balance_after"]    == 500000
        assert txn["status"]           == "SUCCESS"
        assert "user_id"            in txn

    def test_transactions_after_payment(self, client, topped_up_headers):
        """After topup + payment: two entries, payment is DEBIT with payment_id."""
        client.post("/pay", json={"amount": 100000, "remarks": "Pulsa Telkomsel 100k"},
                    headers=topped_up_headers)
        result = client.get("/transactions", headers=topped_up_headers).json()["result"]
        # 2 transactions: most recent (payment) first
        assert len(result) == 2
        payment_txn = result[0]
        assert "payment_id"           in payment_txn
        assert payment_txn["transaction_type"] == "DEBIT"
        assert payment_txn["amount"]           == 100000
        assert payment_txn["balance_before"]   == 500000
        assert payment_txn["balance_after"]    == 400000
        assert payment_txn["remarks"]          == "Pulsa Telkomsel 100k"

    def test_transactions_response_structure(self, client, auth_headers):
        """Each transaction item must have all required fields from PDF."""
        client.post("/topup", json={"amount": 10000}, headers=auth_headers)
        item = client.get("/transactions", headers=auth_headers).json()["result"][0]
        required = ["top_up_id", "status", "user_id", "transaction_type",
                    "amount", "remarks", "balance_before", "balance_after", "created_date"]
        for field in required:
            assert field in item, f"Missing field: {field}"

    def test_transactions_unauthenticated(self, client):
        """No token → {"message": "Unauthenticated"}."""
        resp = client.get("/transactions")
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}
