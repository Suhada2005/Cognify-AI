import os
import sys
import uuid
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

# Add project root and backend to path
project_root = r"c:\Users\suhad\OneDrive\Desktop\cognify_ai"
backend_dir = r"c:\Users\suhad\OneDrive\Desktop\cognify_ai\backend"
for p in [project_root, backend_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

from backend.app.main import app


class TestAuthenticationAndOwnership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.test_email = f"student_{os.getpid()}@university.edu"
        cls.test_password = "SecurePassword123"
        cls.test_name = "Alex Test Student"

    def test_01_register_user_success(self):
        """Verify user registration returns 201 with JWT access & refresh tokens."""
        res = self.client.post(
            "/api/auth/register",
            json={
                "email": self.test_email,
                "password": self.test_password,
                "full_name": self.test_name,
                "institution": "MIT CS",
                "major": "Computer Science",
            },
        )
        self.assertEqual(res.status_code, 201, f"Expected 201 Created: {res.text}")
        data = res.json()
        self.assertIn("access_token", data)
        self.assertIn("refresh_token", data)
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["user"]["email"], self.test_email)
        self.assertEqual(data["user"]["full_name"], self.test_name)

    def test_02_register_duplicate_email_rejected(self):
        """Verify registering with duplicate email returns 409 Conflict."""
        res = self.client.post(
            "/api/auth/register",
            json={
                "email": self.test_email,
                "password": "AnotherPassword456",
                "full_name": "Duplicate Student",
            },
        )
        self.assertEqual(res.status_code, 409, f"Expected 409 Conflict: {res.text}")
        self.assertIn("already exists", res.json()["detail"].lower())

    def test_03_register_validation_rules(self):
        """Verify password strength and email regex rejection (422)."""
        # Weak password (no digits)
        res1 = self.client.post(
            "/api/auth/register",
            json={
                "email": "valid_email@test.edu",
                "password": "nodigitspassword",
                "full_name": "Weak Pass User",
            },
        )
        self.assertEqual(res1.status_code, 422)

        # Short password (< 8 chars)
        res2 = self.client.post(
            "/api/auth/register",
            json={
                "email": "valid_email@test.edu",
                "password": "Pass1",
                "full_name": "Short Pass User",
            },
        )
        self.assertEqual(res2.status_code, 422)

        # Invalid email format
        res3 = self.client.post(
            "/api/auth/register",
            json={
                "email": "not-an-email",
                "password": "ValidPassword123",
                "full_name": "Bad Email User",
            },
        )
        self.assertEqual(res3.status_code, 422)

    def test_04_login_success(self):
        """Verify login with valid credentials returns access and refresh tokens."""
        res = self.client.post(
            "/api/auth/login",
            json={"email": self.test_email, "password": self.test_password},
        )
        self.assertEqual(res.status_code, 200, f"Expected 200 OK: {res.text}")
        data = res.json()
        self.assertIn("access_token", data)
        self.assertIn("refresh_token", data)
        self.assertEqual(data["user"]["email"], self.test_email)

    def test_05_login_invalid_password_rejected(self):
        """Verify login with incorrect password returns 401 Unauthorized."""
        res = self.client.post(
            "/api/auth/login",
            json={"email": self.test_email, "password": "WrongPassword999"},
        )
        self.assertEqual(res.status_code, 401)
        self.assertIn("invalid email or password", res.json()["detail"].lower())

    def test_06_get_current_user_profile(self):
        """Verify GET /api/auth/me requires valid Bearer token."""
        # Unauthenticated request
        res_unauth = self.client.get("/api/auth/me")
        self.assertEqual(res_unauth.status_code, 401)

        # Authenticated request
        login_res = self.client.post(
            "/api/auth/login",
            json={"email": self.test_email, "password": self.test_password},
        )
        token = login_res.json()["access_token"]

        res_auth = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(res_auth.status_code, 200)
        user_info = res_auth.json()
        self.assertEqual(user_info["email"], self.test_email)
        self.assertEqual(user_info["full_name"], self.test_name)

    def test_07_refresh_token_rotation_and_revocation(self):
        """Verify refresh token rotation and reuse prevention."""
        # 1. Login to obtain tokens
        login_res = self.client.post(
            "/api/auth/login",
            json={"email": self.test_email, "password": self.test_password},
        )
        old_refresh_token = login_res.json()["refresh_token"]

        # 2. Rotate refresh token
        ref_res = self.client.post(
            "/api/auth/refresh",
            json={"refresh_token": old_refresh_token},
        )
        self.assertEqual(ref_res.status_code, 200)
        new_refresh_token = ref_res.json()["refresh_token"]
        self.assertNotEqual(old_refresh_token, new_refresh_token)

        # 3. Attempt to reuse revoked old refresh token -> must fail with 401
        reuse_res = self.client.post(
            "/api/auth/refresh",
            json={"refresh_token": old_refresh_token},
        )
        self.assertEqual(reuse_res.status_code, 401)

    def test_08_google_oauth_verification(self):
        """Verify Google OAuth token verification and user creation/linking."""
        import uuid
        unique_suffix = f"{os.getpid()}_{uuid.uuid4().hex[:8]}"
        mock_id_info = {
            "sub": f"google-user-id-{unique_suffix}",
            "email": f"google_{unique_suffix}@gmail.com",
            "name": "Google Student",
            "picture": "https://lh3.googleusercontent.com/photo.jpg",
        }
        with patch("backend.app.services.auth_service.google_id_token.verify_oauth2_token", return_value=mock_id_info):
            res = self.client.post(
                "/api/auth/google",
                json={"id_token": "mock-google-id-token-xyz"},
            )
            self.assertEqual(res.status_code, 200, f"Expected 200 OK: {res.text}")
            data = res.json()
            self.assertEqual(data["user"]["email"], mock_id_info["email"])
            self.assertEqual(data["user"]["full_name"], "Google Student")
            self.assertIn("access_token", data)

    def test_09_user_document_isolation_and_guest_mode(self):
        """Verify document isolation between users and preservation of guest mode."""
        # 1. Register User A and User B
        user_a_email = f"user_a_{os.getpid()}@university.edu"
        user_b_email = f"user_b_{os.getpid()}@university.edu"

        res_a = self.client.post(
            "/api/auth/register",
            json={"email": user_a_email, "password": "UserPass123", "full_name": "User A"},
        )
        token_a = res_a.json()["access_token"]

        res_b = self.client.post(
            "/api/auth/register",
            json={"email": user_b_email, "password": "UserPass123", "full_name": "User B"},
        )
        token_b = res_b.json()["access_token"]

        # 2. User A uploads a private PDF
        import fitz
        doc = fitz.open()
        p = doc.new_page()
        p.insert_text((50, 72), "User A Confidential Research Material", fontsize=12)
        pdf_bytes = doc.write()
        doc.close()

        upload_res = self.client.post(
            "/api/documents",
            files={"file": ("confidential_a.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(upload_res.status_code, 201)
        doc_a_id = upload_res.json()["id"]

        # 3. User A can access their own document
        get_res_a = self.client.get(
            f"/api/documents/{doc_a_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(get_res_a.status_code, 200)

        # 4. User B attempts to access User A's document -> must be rejected with 403 Forbidden!
        get_res_b = self.client.get(
            f"/api/documents/{doc_a_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        self.assertEqual(get_res_b.status_code, 403, f"Cross-tenant access must return 403: {get_res_b.text}")
        self.assertIn("permission", get_res_b.json()["detail"].lower())

        # 5. Guest user without token uploads document -> must succeed (201) preserving guest mode
        guest_upload = self.client.post(
            "/api/documents",
            files={"file": ("guest_demo.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(guest_upload.status_code, 201, "Guest upload must continue to work without auth token")
        guest_doc_id = guest_upload.json()["id"]

        # Guest document can be retrieved by anyone
        guest_get = self.client.get(f"/api/documents/{guest_doc_id}")
        self.assertEqual(guest_get.status_code, 200, "Guest document must be accessible")

    def test_10_google_oauth_config_and_invalid_token_rejection(self):
        # 1. Public config endpoint must never expose client secret
        cfg_res = self.client.get("/api/auth/google/config")
        self.assertEqual(cfg_res.status_code, 200)
        cfg_data = cfg_res.json()
        self.assertIn("enabled", cfg_data)
        self.assertIn("client_id", cfg_data)
        self.assertNotIn("client_secret", cfg_data)

        # 2. Empty credential rejected with 400
        empty_res = self.client.post("/api/auth/google", json={"id_token": "   "})
        self.assertEqual(empty_res.status_code, 400)

        # 3. Unmocked forged/malformed Google ID token rejected with 401
        bad_res = self.client.post("/api/auth/google", json={"id_token": "forged.invalid.jwt.token"})
        self.assertEqual(bad_res.status_code, 401)

    @patch("backend.app.services.auth_service.google_id_token.verify_oauth2_token")
    def test_11_google_oauth_links_existing_email_account(self, mock_verify):
        unique_suffix = f"{os.getpid()}_{uuid.uuid4().hex[:8]}"
        shared_email = f"linked_{unique_suffix}@university.edu"

        # 1. Register normally with email & password
        reg_res = self.client.post(
            "/api/auth/register",
            json={
                "email": shared_email,
                "password": "StrongPassword123!",
                "full_name": "Linked Student",
            },
        )
        self.assertEqual(reg_res.status_code, 201)
        original_user_id = reg_res.json()["user"]["id"]

        # 2. Sign in with Google OAuth using the SAME email -> must link to original_user_id
        mock_verify.return_value = {
            "sub": f"google-link-{unique_suffix}",
            "email": shared_email,
            "email_verified": True,
            "name": "Linked Student",
            "picture": "https://example.com/avatar.png",
        }
        g_res = self.client.post("/api/auth/google", json={"id_token": "mock.valid.google.jwt"})
        self.assertEqual(g_res.status_code, 200, g_res.text)
        g_data = g_res.json()
        self.assertEqual(g_data["user"]["id"], original_user_id)
        self.assertIn("access_token", g_data)
        self.assertIn("refresh_token", g_data)


if __name__ == "__main__":
    unittest.main()

