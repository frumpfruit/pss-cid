from datetime import datetime, timedelta, timezone
import json

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase

User = get_user_model()


class AuthAPITests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="mhs_test",
            email="mhs_test@dinus.ac.id",
            password="password123",
            role=User.Role.USER,
            nim_nip="A11.2023.10001",
        )

    def test_register_success_and_role_forced_to_user(self):
        resp = self.client.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "username": "baru_mhs",
                    "email": "baru@dinus.ac.id",
                    "password": "secret123",
                    "first_name": "Baru",
                    "last_name": "User",
                    "nim_nip": "A11.2023.10002",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["username"], "baru_mhs")
        self.assertEqual(data["role"], "user")
        created = User.objects.get(username="baru_mhs")
        self.assertTrue(created.check_password("secret123"))

    def test_register_duplicate_username_or_email_rejected(self):
        resp = self.client.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "username": "mhs_test",
                    "email": "other@dinus.ac.id",
                    "password": "secret123",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("detail", resp.json())

        resp_email = self.client.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "username": "other_user",
                    "email": "mhs_test@dinus.ac.id",
                    "password": "secret123",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(resp_email.status_code, 400)

    def test_login_and_me_success(self):
        login_resp = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": "mhs_test", "password": "password123"}),
            content_type="application/json",
        )
        self.assertEqual(login_resp.status_code, 200)
        token = login_resp.json()["access_token"]

        me_resp = self.client.get(
            "/api/auth/me",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.json()["username"], "mhs_test")

    def test_login_wrong_password_returns_401(self):
        resp = self.client.post(
            "/api/auth/login",
            data=json.dumps({"username": "mhs_test", "password": "wrong"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_me_without_or_invalid_or_expired_token_returns_401(self):
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(
            self.client.get("/api/auth/me", HTTP_AUTHORIZATION="Bearer invalid.jwt.token").status_code,
            401,
        )

        expired_token = jwt.encode(
            {
                "user_id": self.user.id,
                "username": self.user.username,
                "role": self.user.role,
                "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
            },
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        self.assertEqual(
            self.client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {expired_token}").status_code,
            401,
        )

    def test_openapi_swagger_and_health_endpoints(self):
        health_resp = self.client.get("/api/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.json()["status"], "ok")

        openapi_resp = self.client.get("/api/openapi.json")
        self.assertEqual(openapi_resp.status_code, 200)
        paths = openapi_resp.json().get("paths", {})
        self.assertIn("/api/auth/login", paths)
        self.assertIn("/api/items", paths)
        self.assertIn("/api/loans", paths)

        docs_resp = self.client.get("/api/docs")
        self.assertEqual(docs_resp.status_code, 200)

