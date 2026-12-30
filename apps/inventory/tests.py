import json

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase

from apps.inventory.models import Category, Item
from apps.users.auth import create_access_token

User = get_user_model()


class InventoryAPITests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user(
            username="admin_inv",
            email="admin_inv@dinus.ac.id",
            password="password123",
            role=User.Role.ADMIN,
        )
        self.user = User.objects.create_user(
            username="user_inv",
            email="user_inv@dinus.ac.id",
            password="password123",
            role=User.Role.USER,
        )
        self.admin_headers = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.admin)}"}
        self.user_headers = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.user)}"}

        self.cat = Category.objects.create(name="Elektronik", description="Alat elektronik")
        self.item = Item.objects.create(
            category=self.cat,
            name="Oscilloscope",
            item_code="LAB-OSC-01",
            stock=3,
            condition=Item.Condition.BAIK,
        )

    def test_category_crud_and_rbac(self):
        # User cannot create category (403)
        resp_forbidden = self.client.post(
            "/api/categories",
            data=json.dumps({"name": "Baru", "description": "Test"}),
            content_type="application/json",
            **self.user_headers,
        )
        self.assertEqual(resp_forbidden.status_code, 403)

        # Admin creates, updates, deletes empty category
        resp_create = self.client.post(
            "/api/categories",
            data=json.dumps({"name": "Alat Ukur", "description": "Pengukuran"}),
            content_type="application/json",
            **self.admin_headers,
        )
        self.assertEqual(resp_create.status_code, 201)
        new_id = resp_create.json()["id"]

        resp_update = self.client.put(
            f"/api/categories/{new_id}",
            data=json.dumps({"name": "Alat Ukur Presisi", "description": "Updated"}),
            content_type="application/json",
            **self.admin_headers,
        )
        self.assertEqual(resp_update.status_code, 200)
        self.assertEqual(resp_update.json()["name"], "Alat Ukur Presisi")

        # Cannot delete category that still has items
        resp_protected = self.client.delete(
            f"/api/categories/{self.cat.id}",
            **self.admin_headers,
        )
        self.assertEqual(resp_protected.status_code, 400)

        # Can delete unused category
        resp_del = self.client.delete(f"/api/categories/{new_id}", **self.admin_headers)
        self.assertEqual(resp_del.status_code, 200)

    def test_items_filter_and_crud(self):
        Item.objects.create(
            category=self.cat,
            name="Multimeter Fluke",
            item_code="LAB-MUL-02",
            stock=5,
            condition=Item.Condition.RUSAK_RINGAN,
        )

        # Search filter
        resp_search = self.client.get("/api/items?search=fluke", **self.user_headers)
        self.assertEqual(resp_search.status_code, 200)
        self.assertEqual(len(resp_search.json()), 1)
        self.assertEqual(resp_search.json()[0]["item_code"], "LAB-MUL-02")

        # Condition filter
        resp_cond = self.client.get("/api/items?condition=baik", **self.user_headers)
        self.assertEqual(resp_cond.status_code, 200)
        self.assertEqual(len(resp_cond.json()), 1)

        # User cannot create item (403)
        resp_user_create = self.client.post(
            "/api/items",
            data=json.dumps(
                {
                    "category_id": self.cat.id,
                    "name": "Power Supply",
                    "item_code": "LAB-PS-01",
                    "stock": 2,
                    "condition": "baik",
                }
            ),
            content_type="application/json",
            **self.user_headers,
        )
        self.assertEqual(resp_user_create.status_code, 403)

        # Admin rejects negative stock (422)
        resp_neg = self.client.post(
            "/api/items",
            data=json.dumps(
                {
                    "category_id": self.cat.id,
                    "name": "Power Supply",
                    "item_code": "LAB-PS-01",
                    "stock": -1,
                    "condition": "baik",
                }
            ),
            content_type="application/json",
            **self.admin_headers,
        )
        self.assertEqual(resp_neg.status_code, 422)

        # Admin creates & deletes item
        resp_create = self.client.post(
            "/api/items",
            data=json.dumps(
                {
                    "category_id": self.cat.id,
                    "name": "Power Supply",
                    "item_code": "LAB-PS-01",
                    "stock": 2,
                    "condition": "baik",
                }
            ),
            content_type="application/json",
            **self.admin_headers,
        )
        self.assertEqual(resp_create.status_code, 201)
        created_id = resp_create.json()["id"]

        resp_del = self.client.delete(f"/api/items/{created_id}", **self.admin_headers)
        self.assertEqual(resp_del.status_code, 200)

    def test_items_cache_hit_and_invalidation(self):
        from django.core.cache import cache

        cache.clear()
        resp_miss = self.client.get("/api/items?condition=baik", **self.user_headers)
        self.assertEqual(resp_miss.status_code, 200)
        self.assertEqual(resp_miss["X-Cache"], "MISS")

        resp_hit = self.client.get("/api/items?condition=baik", **self.user_headers)
        self.assertEqual(resp_hit.status_code, 200)
        self.assertEqual(resp_hit["X-Cache"], "HIT")

        # Updating category invalidates items cache
        resp_cat = self.client.put(
            f"/api/categories/{self.cat.id}",
            data=json.dumps({"name": "Elektronik Updated", "description": "Updated"}),
            content_type="application/json",
            **self.admin_headers,
        )
        self.assertEqual(resp_cat.status_code, 200)

        resp_after = self.client.get("/api/items?condition=baik", **self.user_headers)
        self.assertEqual(resp_after.status_code, 200)
        self.assertEqual(resp_after["X-Cache"], "MISS")
        self.assertEqual(resp_after.json()[0]["category_name"], "Elektronik Updated")

    def test_seed_data_command_is_idempotent(self):
        call_command("seed_data")
        counts_first = (User.objects.count(), Category.objects.count(), Item.objects.count())
        call_command("seed_data")
        counts_second = (User.objects.count(), Category.objects.count(), Item.objects.count())
        self.assertEqual(counts_first, counts_second)
