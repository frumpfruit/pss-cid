from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.inventory.models import Category, Item
from apps.loans.models import Loan

User = get_user_model()


class Command(BaseCommand):
    help = "Seed initial demo users, categories, inventory items, and sample loans (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        admin_user, admin_created = User.objects.get_or_create(
            username="admin_lab",
            defaults={
                "email": "admin.lab@dinus.ac.id",
                "first_name": "Admin",
                "last_name": "Laboratorium",
                "role": User.Role.ADMIN,
                "nim_nip": "198501012010121001",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if admin_created:
            admin_user.set_password("admin123")
            admin_user.save()

        user1, user1_created = User.objects.get_or_create(
            username="mahasiswa1",
            defaults={
                "email": "mahasiswa1@mhs.dinus.ac.id",
                "first_name": "Budi",
                "last_name": "Santoso",
                "role": User.Role.USER,
                "nim_nip": "A11.2023.00001",
            },
        )
        if user1_created:
            user1.set_password("user123")
            user1.save()

        user2, user2_created = User.objects.get_or_create(
            username="mahasiswa2",
            defaults={
                "email": "mahasiswa2@mhs.dinus.ac.id",
                "first_name": "Siti",
                "last_name": "Aminah",
                "role": User.Role.USER,
                "nim_nip": "A11.2023.00002",
            },
        )
        if user2_created:
            user2.set_password("user123")
            user2.save()

        categories_data = [
            {
                "name": "Elektronik",
                "description": "Peralatan dan komponen elektronika laboratorium.",
            },
            {
                "name": "Alat Ukur",
                "description": "Instrumen pengukuran listrik, sinyal, dan dimensi.",
            },
            {
                "name": "Komputer & Jaringan",
                "description": "Perangkat komputasi, router, switch, dan kabel jaringan.",
            },
            {
                "name": "Sensor & Mikrokontroler",
                "description": "Board mikrokontroler dan modul sensor IoT.",
            },
        ]
        categories = {}
        for cat_data in categories_data:
            category, _ = Category.objects.get_or_create(
                name=cat_data["name"],
                defaults={"description": cat_data["description"]},
            )
            categories[category.name] = category

        items_data = [
            {
                "item_code": "LAB-EL-001",
                "name": "Solder Station Digital Hakko",
                "category": categories["Elektronik"],
                "stock": 5,
                "condition": Item.Condition.BAIK,
            },
            {
                "item_code": "LAB-EL-002",
                "name": "Power Supply DC 30V 5A",
                "category": categories["Elektronik"],
                "stock": 4,
                "condition": Item.Condition.BAIK,
            },
            {
                "item_code": "LAB-UK-001",
                "name": "Oscilloscope Digital 100MHz",
                "category": categories["Alat Ukur"],
                "stock": 3,
                "condition": Item.Condition.BAIK,
            },
            {
                "item_code": "LAB-UK-002",
                "name": "Multimeter Digital Fluke",
                "category": categories["Alat Ukur"],
                "stock": 8,
                "condition": Item.Condition.RUSAK_RINGAN,
            },
            {
                "item_code": "LAB-KJ-001",
                "name": "MikroTik RouterBOARD RB951Ui",
                "category": categories["Komputer & Jaringan"],
                "stock": 6,
                "condition": Item.Condition.BAIK,
            },
            {
                "item_code": "LAB-KJ-002",
                "name": "Switch Managed 24-Port",
                "category": categories["Komputer & Jaringan"],
                "stock": 2,
                "condition": Item.Condition.RUSAK_BERAT,
            },
            {
                "item_code": "LAB-IOT-001",
                "name": "ESP32 DevKit V1 + Kit Sensor",
                "category": categories["Sensor & Mikrokontroler"],
                "stock": 12,
                "condition": Item.Condition.BAIK,
            },
        ]
        items = {}
        for item_data in items_data:
            item, _ = Item.objects.get_or_create(
                item_code=item_data["item_code"],
                defaults={
                    "name": item_data["name"],
                    "category": item_data["category"],
                    "stock": item_data["stock"],
                    "condition": item_data["condition"],
                },
            )
            items[item.item_code] = item

        if not Loan.objects.exists():
            today = date.today()
            Loan.objects.bulk_create(
                [
                    Loan(
                        user=user1,
                        item=items["LAB-EL-001"],
                        quantity=1,
                        borrow_date=today,
                        return_date=today + timedelta(days=3),
                        status=Loan.Status.PENDING,
                        notes="Praktikum Elektronika Dasar",
                    ),
                    Loan(
                        user=user1,
                        item=items["LAB-IOT-001"],
                        quantity=2,
                        borrow_date=today - timedelta(days=1),
                        return_date=today + timedelta(days=5),
                        status=Loan.Status.APPROVED,
                        notes="Proyek IoT Monitoring Suhu",
                    ),
                    Loan(
                        user=user2,
                        item=items["LAB-UK-001"],
                        quantity=1,
                        borrow_date=today - timedelta(days=7),
                        return_date=today - timedelta(days=2),
                        actual_return_date=today - timedelta(days=2),
                        status=Loan.Status.RETURNED,
                        notes="Pengujian sinyal PWM",
                    ),
                ]
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Seed data selesai: "
                f"users={User.objects.count()}, "
                f"categories={Category.objects.count()}, "
                f"items={Item.objects.count()}, "
                f"loans={Loan.objects.count()}"
            )
        )
