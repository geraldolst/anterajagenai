"""
Unit tests for POST /register and POST /login.
Test data matches the PDF assessment scenarios exactly.
"""


class TestRegister:
    """POST /register — PDF Scenario 1"""

    def test_register_success(self, client):
        """Register Guntur Saputro — exact PDF request/response."""
        resp = client.post("/register", json={
            "first_name":   "Guntur",
            "last_name":    "Saputro",
            "phone_number": "0811255501",
            "address":      "Jl. Kebon Sirih No. 1",
            "pin":          "123456",
        })
        assert resp.status_code == 201
        body = resp.json()
        assert body["status"] == "SUCCESS"

        result = body["result"]
        assert "user_id"      in result
        assert result["first_name"]   == "Guntur"
        assert result["last_name"]    == "Saputro"
        assert result["phone_number"] == "0811255501"
        assert result["address"]      == "Jl. Kebon Sirih No. 1"
        assert "created_date" in result
        # balance must NOT appear in register response (per PDF)
        assert "balance" not in result

    def test_register_duplicate_phone_number(self, client, registered_user):
        """Registering the same phone_number returns FAILED message."""
        resp = client.post("/register", json={
            "first_name":   "Other",
            "last_name":    "User",
            "phone_number": "0811255501",   # duplicate
            "address":      "Jakarta",
            "pin":          "999999",
        })
        assert resp.status_code == 400
        # Response must be {"message": "..."} — NOT {"detail": {...}}
        assert resp.json() == {"message": "Phone Number already registered"}

    def test_register_without_address(self, client):
        """address is optional."""
        resp = client.post("/register", json={
            "first_name":   "Ana",
            "last_name":    "Wijaya",
            "phone_number": "08333333333",
            "pin":          "111111",
        })
        assert resp.status_code == 201
        assert resp.json()["result"]["address"] is None

    def test_register_user_id_is_uuid(self, client):
        """user_id must be a valid UUID string."""
        import uuid
        resp = client.post("/register", json={
            "first_name": "Test", "last_name": "User",
            "phone_number": "08000000001", "pin": "000000",
        })
        assert resp.status_code == 201
        uid = resp.json()["result"]["user_id"]
        uuid.UUID(uid)   # raises ValueError if not a valid UUID


class TestLogin:
    """POST /login — PDF Scenario 2"""

    def test_login_success(self, client, registered_user):
        """Valid credentials return access_token and refresh_token."""
        resp = client.post("/login", json={
            "phone_number": "0811255501",
            "pin":          "123456",
        })
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "SUCCESS"
        result = body["result"]
        assert "access_token"  in result
        assert "refresh_token" in result
        assert len(result["access_token"]) > 10

    def test_login_wrong_pin(self, client, registered_user):
        """Wrong PIN returns exact FAILED message from PDF."""
        resp = client.post("/login", json={
            "phone_number": "0811255501",
            "pin":          "000000",
        })
        assert resp.status_code == 401
        assert resp.json() == {"message": "Phone number and pin doesn't match"}

    def test_login_wrong_phone(self, client, registered_user):
        """Unregistered phone also returns 401."""
        resp = client.post("/login", json={
            "phone_number": "08999999999",
            "pin":          "123456",
        })
        assert resp.status_code == 401
        assert resp.json() == {"message": "Phone number and pin doesn't match"}
