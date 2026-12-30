# Sistem Peminjaman Barang & Inventaris Laboratorium (REST API)

REST API berbasis **Django** dan **Django Ninja** untuk mengelola inventaris barang dan transaksi peminjaman laboratorium secara digital (**Mata Kuliah Pemrograman Sisi Server — UDINUS PSDKU Kediri**).

Proyek ini berjalan dalam mode **Backend Mandiri** dengan dokumentasi interaktif **OpenAPI / Swagger** (`/api/docs`) serta koleksi pengujian **Postman**.

---

## Fitur Utama

* **Autentikasi JWT Bearer Token:** Register, Login, dan Profil pengguna (`/api/auth/*`).
* **Role-Based Access Control (RBAC):**
  * `admin`: Kelola kategori, kelola inventaris barang, lihat seluruh peminjaman, serta `approve`, `reject`, dan `return` peminjaman.
  * `user`: Lihat daftar & filter inventaris, ajukan peminjaman, dan pantau riwayat peminjaman pribadi.
* **Validasi Bisnis & Transaksi Atomik:**
  * Validasi input Pydantic (stok positif, `quantity >= 1`, `return_date >= borrow_date`).
  * Penolakan peminjaman jika melebihi stok atau kondisi barang `rusak_berat`.
  * Pengurangan dan pengembalian stok otomatis menggunakan `transaction.atomic()` + `select_for_update()`.
  * Proteksi relasi (`PROTECT`) agar kategori/barang dengan riwayat aktif tidak terhapus tidak sengaja.
* **Fitur Nilai Tambah (Redis & Celery):**
  * **Redis Caching:** Endpoint `GET /api/items` menggunakan *versioned cache* di Redis (terlihat via header `X-Cache: HIT/MISS`) dengan invalidasi otomatis saat CRUD `Item`/`Category` maupun `approve`/`return` `Loan`.
  * **Celery Worker:** Pengiriman notifikasi/log email asinkron melalui broker Redis saat peminjaman di-`approve` atau di-`reject`.
* **Containerization & Persistensi:** Docker + Docker Compose (`db`, `redis`, `web`, `celery`) dengan PostgreSQL *named volume* dan `gunicorn` + `whitenoise`.

---

## Kebutuhan Sistem

* **Docker** & **Docker Compose** (disarankan untuk lokal maupun VPS)
* Atau untuk pengujian unit lokal tanpa Docker: **Python 3.12+**

---

## Cara Menjalankan dengan Docker Compose

1. Salin file environment contoh dan sesuaikan nilainya (terutama `SECRET_KEY`, `DB_PASSWORD`, `JWT_SECRET_KEY`, dan `ALLOWED_HOSTS`):
   ```bash
   cp .env.example .env
   ```
2. Build dan jalankan container `db` (PostgreSQL) serta `web` (Django Ninja + Gunicorn):
   ```bash
   docker compose up --build -d
   ```
3. Cek status container dan log:
   ```bash
   docker compose ps
   docker compose logs -f web
   ```
4. Jalankan *seed data* awal (container `web` sudah menjalankan `migrate` dan `collectstatic` otomatis saat start):
   ```bash
   docker compose exec web python manage.py seed_data
   ```

> **Catatan:** Pada sebagian lingkungan Windows lama, perintah dapat menggunakan `docker-compose` (dengan tanda hubung).

---

## Akses API & Akun Demo

* **Swagger UI (OpenAPI):** `http://localhost:8001/api/docs` *(sesuaikan dengan `WEB_PORT` di `.env`, default `8000` untuk VPS)*
* **Health Check:** `http://localhost:8001/api/health`
* **Django Admin:** `http://localhost:8001/admin/`
* **PostgreSQL dari Host (DBeaver/pgAdmin):** `127.0.0.1:5433` *(sesuai `DB_HOST_PORT` di `.env`, default `5432` jika port tidak bentrok)*
* **Alamat VPS (isi setelah deploy):** `http://<IP_PUBLIK_ATAU_DOMAIN_VPS>:8000/api/docs`

### Akun Demo (dari `seed_data`)
| Role | Username | Password | Keterangan |
| :--- | :--- | :--- | :--- |
| `admin` | `admin_lab` | `admin123` | Admin / Laboran (juga superuser Django Admin) |
| `user` | `mahasiswa1` | `user123` | Peminjam / Mahasiswa 1 |
| `user` | `mahasiswa2` | `user123` | Peminjam / Mahasiswa 2 (untuk uji akses `403` antar-user) |

---

## Daftar Endpoint Utama

* **Auth:** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
* **Categories:** `GET /api/categories`, `POST /api/categories`, `PUT /api/categories/{id}`, `DELETE /api/categories/{id}`
* **Items:** `GET /api/items` (`?search=`, `?category_id=`, `?condition=`), `GET /api/items/{id}`, `POST /api/items`, `PUT /api/items/{id}`, `DELETE /api/items/{id}`
* **Loans:** `GET /api/loans` (`?status=`), `GET /api/loans/{id}`, `POST /api/loans`, `PATCH /api/loans/{id}/approve`, `PATCH /api/loans/{id}/reject`, `PATCH /api/loans/{id}/return`

---

## Pengujian (Automated Test & Postman)

### 1. Pengujian Otomatis Django
```bash
# Menggunakan SQLite in-memory untuk pengujian cepat lokal
USE_SQLITE=true python manage.py test -v 2
```
Atau di dalam container Docker:
```bash
docker compose exec web python manage.py test -v 2
```

### 2. Pengujian dengan Postman
1. Import `postman_collection.json` dan `postman_environment.json` ke Postman.
2. Pilih environment **PSS Lab Inventory Environment** dan ubah `base_url` (default `http://localhost:8000`, atau arahkan ke URL VPS saat demo).
3. Jalankan request **Login Admin** atau **Login User Mahasiswa** — token akan otomatis tersimpan ke variabel `{{token}}`.
4. Jalankan seluruh endpoint CRUD serta folder **5. Skenario Negatif** (`401`, `403`, `400`, `422`).

---

## Panduan Singkat Deployment VPS & Uji Persistensi

1. Di VPS, pastikan `DEBUG=False`, ganti seluruh secret pada `.env`, dan tambahkan IP/domain VPS ke `ALLOWED_HOSTS`.
2. Jalankan:
   ```bash
   docker compose up --build -d
   docker compose exec web python manage.py seed_data
   ```
3. Uji persistensi data Docker:
   ```bash
   docker compose down
   docker compose up -d
   ```
   Data di PostgreSQL tetap tersimpan karena menggunakan *named volume* `postgres_data`.
