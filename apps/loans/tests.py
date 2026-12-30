from datetime import date, timedelta
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from apps.inventory.models import Category, Item
from apps.loans.models import Loan
from apps.users.auth import create_access_token

User = get_user_model()


class LoanAPITests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user(
            username="admin_loan",
            email="admin_loan@dinus.ac.id",
            password="password123",
            role=User.Role.ADMIN,
        )
        self.user1 = User.objects.create_user(
            username="mhs1",
            email="mhs1@dinus.ac.id",
            password="password123",
            role=User.Role.USER,
        )
        self.user2 = User.objects.create_user(
            username="mhs2",
            email="mhs2@dinus.ac.id",
            password="password123",
            role=User.Role.USER,
        )
        self.admin_headers = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.admin)}"}
        self.user1_headers = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.user1)}"}
        self.user2_headers = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.user2)}"}

        self.cat = Category.objects.create(name="Mikrokontroler")
        self.item = Item.objects.create(
            category=self.cat,
            name="ESP32 Kit",
            item_code="LAB-ESP-01",
            stock=5,
            condition=Item.Condition.BAIK,
        )
        self.broken_item = Item.objects.create(
            category=self.cat,
            name="Switch Rusak",
            item_code="LAB-SW-99",
            stock=2,
            condition=Item.Condition.RUSAK_BERAT,
        )

    def test_loan_lifecycle_approve_and_return_updates_stock(self):
        today = date.today()
        resp_create = self.client.post(
            "/api/loans",
            data=json.dumps(
                {
                    "item_id": self.item.id,
                    "quantity": 2,
                    "borrow_date": today.isoformat(),
                    "return_date": (today + timedelta(days=3)).isoformat(),
                    "notes": "Praktikum IoT",
                }
            ),
            content_type="application/json",
            **self.user1_headers,
        )
        self.assertEqual(resp_create.status_code, 201)
        loan_id = resp_create.json()["id"]
        self.assertEqual(resp_create.json()["status"], "pending")

        # Other user cannot inspect loan_id (403)
        self.assertEqual(
            self.client.get(f"/api/loans/{loan_id}", **self.user2_headers).status_code,
            403,
        )

        # User cannot approve loan (403)
        self.assertEqual(
            self.client.patch(f"/api/loans/{loan_id}/approve", **self.user1_headers).status_code,
            403,
        )

        # Admin approves loan -> stock decreases from 5 to 3 & invalidates items cache
        self.client.get("/api/items", **self.user1_headers)  # warm cache
        with self.captureOnCommitCallbacks(execute=True):
            resp_approve = self.client.patch(f"/api/loans/{loan_id}/approve", **self.admin_headers)
        self.assertEqual(resp_approve.status_code, 200)
        self.assertEqual(resp_approve.json()["status"], "approved")
        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 3)

        resp_items_after_approve = self.client.get("/api/items", **self.user1_headers)
        self.assertEqual(resp_items_after_approve["X-Cache"], "MISS")
        approved_item_stock = next(
            row["stock"] for row in resp_items_after_approve.json() if row["id"] == self.item.id
        )
        self.assertEqual(approved_item_stock, 3)

        # Admin returns loan -> stock increases back from 3 to 5 & invalidates items cache
        with self.captureOnCommitCallbacks(execute=True):
            resp_return = self.client.patch(f"/api/loans/{loan_id}/return", **self.admin_headers)
        self.assertEqual(resp_return.status_code, 200)
        self.assertEqual(resp_return.json()["status"], "returned")
        self.assertIsNotNone(resp_return.json()["actual_return_date"])
        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 5)

        resp_items_after_return = self.client.get("/api/items", **self.user1_headers)
        self.assertEqual(resp_items_after_return["X-Cache"], "MISS")

        # Cannot delete item that has loan history (400)
        self.assertEqual(
            self.client.delete(f"/api/items/{self.item.id}", **self.admin_headers).status_code,
            400,
        )

    def test_loan_reject_and_validation_errors(self):
        today = date.today()
        # Quantity exceeds stock -> 400
        resp_over = self.client.post(
            "/api/loans",
            data=json.dumps(
                {
                    "item_id": self.item.id,
                    "quantity": 99,
                    "borrow_date": today.isoformat(),
                    "return_date": (today + timedelta(days=2)).isoformat(),
                }
            ),
            content_type="application/json",
            **self.user1_headers,
        )
        self.assertEqual(resp_over.status_code, 400)

        # Return date earlier than borrow date -> 422
        resp_dates = self.client.post(
            "/api/loans",
            data=json.dumps(
                {
                    "item_id": self.item.id,
                    "quantity": 1,
                    "borrow_date": today.isoformat(),
                    "return_date": (today - timedelta(days=1)).isoformat(),
                }
            ),
            content_type="application/json",
            **self.user1_headers,
        )
        self.assertEqual(resp_dates.status_code, 422)
        self.assertIn("detail", resp_dates.json())

        # Heavily damaged item cannot be borrowed -> 400
        resp_broken = self.client.post(
            "/api/loans",
            data=json.dumps(
                {
                    "item_id": self.broken_item.id,
                    "quantity": 1,
                    "borrow_date": today.isoformat(),
                    "return_date": (today + timedelta(days=1)).isoformat(),
                }
            ),
            content_type="application/json",
            **self.user1_headers,
        )
        self.assertEqual(resp_broken.status_code, 400)

        # Create valid loan then reject
        loan = Loan.objects.create(
            user=self.user1,
            item=self.item,
            quantity=1,
            borrow_date=today,
            return_date=today + timedelta(days=1),
        )
        resp_reject = self.client.patch(f"/api/loans/{loan.id}/reject", **self.admin_headers)
        self.assertEqual(resp_reject.status_code, 200)
        self.assertEqual(resp_reject.json()["status"], "rejected")

        # User list only shows own loans
        Loan.objects.create(
            user=self.user2,
            item=self.item,
            quantity=1,
            borrow_date=today,
            return_date=today + timedelta(days=1),
        )
        self.assertEqual(len(self.client.get("/api/loans", **self.user1_headers).json()), 1)
        self.assertEqual(len(self.client.get("/api/loans", **self.admin_headers).json()), 2)
