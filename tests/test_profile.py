"""
Unit tests for PUT /profile — PDF Scenario 7.
"""


class TestUpdateProfile:
    """PUT /profile"""

    def test_update_profile_success(self, client, auth_headers):
        """
        Update to 'Tomi Araya' at 'Jl. Diponegoro No. 215'.
        Mirrors the exact PDF request/response.
        """
        resp = client.put("/profile", json={
            "first_name": "Tomi",
            "last_name":  "Araya",
            "address":    "Jl. Diponegoro No. 215",
        }, headers=auth_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "SUCCESS"

        result = body["result"]
        assert result["first_name"] == "Tomi"
        assert result["last_name"]  == "Araya"
        assert result["address"]    == "Jl. Diponegoro No. 215"
        assert "user_id"       in result
        assert "updated_date"  in result

        # phone_number and balance must NOT appear (per PDF)
        assert "phone_number" not in result
        assert "balance"      not in result

    def test_update_profile_phone_unchanged(self, client, auth_headers, registered_user):
        """phone_number must stay the same after profile update."""
        client.put("/profile", json={
            "first_name": "Tomi",
            "last_name":  "Araya",
            "address":    "Bali",
        }, headers=auth_headers)

        # Login should still work with the original phone number
        login_resp = client.post("/login", json={
            "phone_number": "0811255501",
            "pin":          "123456",
        })
        assert login_resp.status_code == 200

    def test_update_profile_returns_updated_date(self, client, auth_headers):
        """updated_date must be present in response."""
        resp = client.put("/profile", json={
            "first_name": "X", "last_name": "Y",
        }, headers=auth_headers)
        assert resp.status_code == 200
        assert "updated_date" in resp.json()["result"]

    def test_update_profile_unauthenticated(self, client):
        """No token → {"message": "Unauthenticated"}."""
        resp = client.put("/profile", json={"first_name": "Ghost", "last_name": "User"})
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}

    def test_update_profile_invalid_token(self, client):
        """Invalid JWT → {"message": "Unauthenticated"}."""
        resp = client.put("/profile", json={"first_name": "Ghost", "last_name": "User"},
                          headers={"Authorization": "Bearer invalid.jwt.token"})
        assert resp.status_code == 401
        assert resp.json() == {"message": "Unauthenticated"}
