"""
Database abstraction layer for Al-Shaqra Motors (Car Dealership DBMS).
Primary engine: MySQL via mysql-connector-python (matching Slide 15 of the project).
Fallback engine: Identical local SQLite mirror with PRAGMA foreign_keys = ON,
triggers, views, indexes, and atomic transactions when DB_ENGINE=auto and MySQL
has not been provisioned yet.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError:  # pragma: no cover
    mysql = None
    MySQLError = Exception

BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = BASE_DIR / "instance" / "car_dealership_local.db"

DEFAULT_CAR_MEDIA = {
    ("Toyota", "Camry"):        ("toyota-camry.jpg",       "Sedan",    "Celestial Silver", "8-Speed Auto",  "Hybrid", "2.5L Hybrid · 225 hp", 0),
    ("Hyundai", "Sonata"):      ("hyundai-sonata.jpg",     "Sedan",    "Pearl White",      "8-Speed Auto",  "Petrol", "2.5L GDI · 191 hp",    4200),
    ("Nissan", "Patrol"):       ("nissan-patrol.jpg",      "SUV",      "Pearl White",      "7-Speed Auto",  "Petrol", "5.6L V8 · 400 hp",     0),
    ("Toyota", "Land Cruiser"): ("toyota-landcruiser.jpg", "SUV",      "Precious Silver",  "10-Speed Auto", "Petrol", "3.5L Twin-Turbo V6",   0),
    ("Lexus", "ES 350"):        ("lexus-es350.jpg",        "Luxury",   "Eminent White",    "8-Speed Auto",  "Petrol", "3.5L V6 · 302 hp",     0),
    ("Ford", "Bronco"):         ("ford-bronco.jpg",        "Off-Road", "Eruption Green",   "10-Speed Auto", "Petrol", "2.7L EcoBoost V6",     1850),
    ("GMC", "Yukon Denali"):    ("gmc-yukon.jpg",          "SUV",      "Onyx Black",       "10-Speed Auto", "Petrol", "6.2L V8 · 420 hp",     0),
    ("Hyundai", "Palisade"):    ("hyundai-palisade.jpg",   "SUV",      "Abyss Black",      "8-Speed Auto",  "Petrol", "3.8L V6 · 291 hp",     2100),
    ("Nissan", "Altima"):       ("nissan-altima.jpg",      "Sedan",    "Gun Metallic",     "Xtronic CVT",   "Petrol", "2.5L DOHC · 188 hp",   0),
    ("Lexus", "LX 600"):        ("lexus-lx600.jpg",        "Luxury",   "Manganese Luster", "10-Speed Auto", "Petrol", "3.5L Twin-Turbo V6",   0),
    ("Honda", "Accord"):        ("honda-accord.jpg",       "Sedan",    "Platinum White",   "CVT Auto",      "Petrol", "1.5L Turbo · 192 hp",  0),
}

BRAND_LOGOS = {
    "Toyota":  "toyota.svg",
    "Hyundai": "hyundai.svg",
    "Nissan":  "nissan.svg",
    "Lexus":   "lexus.svg",
    "Ford":    "ford.svg",
    "GMC":     "gmc.svg",
    "Honda":   "honda.svg",
}


def load_env_file() -> None:
    """Load simple KEY=VALUE lines from .env without requiring python-dotenv."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_env_file()


class DealershipDB:
    """Unified parameterized repository supporting MySQL (primary) and SQLite mirror."""

    def __init__(self) -> None:
        self.requested_engine = os.environ.get("DB_ENGINE", "auto").strip().lower()
        self.db_host = os.environ.get("DB_HOST", "localhost")
        self.db_port = int(os.environ.get("DB_PORT", "3306"))
        self.db_user = os.environ.get("DB_USER", "dealership")
        self.db_password = os.environ.get("DB_PASSWORD", "Dealership#2026")
        self.db_name = os.environ.get("DB_NAME", "car_dealership")
        self.engine = self._detect_engine()
        if self.engine == "sqlite":
            self._ensure_sqlite_initialized()

    def _detect_engine(self) -> str:
        if self.requested_engine == "sqlite":
            return "sqlite"
        if mysql is not None:
            try:
                conn = mysql.connector.connect(
                    host=self.db_host,
                    port=self.db_port,
                    user=self.db_user,
                    password=self.db_password,
                    database=self.db_name,
                    connection_timeout=2,
                )
                conn.close()
                return "mysql"
            except Exception:
                if self.requested_engine == "mysql":
                    raise
        return "sqlite"

    def engine_info(self) -> dict:
        if self.engine == "mysql":
            return {
                "engine": "mysql",
                "label": f"MySQL ({self.db_host}:{self.db_port}/{self.db_name})",
                "is_mysql": True,
            }
        return {
            "engine": "sqlite",
            "label": "SQLite Local Mirror (ready for MySQL via sql/car_dealership.sql)",
            "is_mysql": False,
        }

    @contextmanager
    def connection(self):
        if self.engine == "mysql":
            conn = mysql.connector.connect(
                host=self.db_host,
                port=self.db_port,
                user=self.db_user,
                password=self.db_password,
                database=self.db_name,
                autocommit=False,
            )
            try:
                yield conn
            finally:
                conn.close()
        else:
            SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(SQLITE_PATH)
            conn.row_factory = sqlite3.Row
            # SQLite disables foreign keys per connection unless enabled explicitly
            conn.execute("PRAGMA foreign_keys = ON;")
            try:
                yield conn
            finally:
                conn.close()

    def _ph(self, sql: str) -> str:
        """Convert %s placeholders to ? when running against SQLite."""
        return sql.replace("%s", "?") if self.engine == "sqlite" else sql

    def _fetchall(self, conn, sql: str, params: tuple = ()) -> list[dict]:
        sql = self._ph(sql)
        if self.engine == "mysql":
            cur = conn.cursor(dictionary=True)
            cur.execute(sql, params)
            rows = cur.fetchall()
            cur.close()
            return [self._normalize_row(r) for r in rows]
        cur = conn.execute(sql, params)
        return [self._normalize_row(dict(r)) for r in cur.fetchall()]

    def _fetchone(self, conn, sql: str, params: tuple = ()) -> dict | None:
        rows = self._fetchall(conn, sql, params)
        return rows[0] if rows else None

    @staticmethod
    def _normalize_row(row: dict) -> dict:
        out = {}
        for k, v in row.items():
            if isinstance(v, Decimal):
                out[k] = float(v)
            elif isinstance(v, date):
                out[k] = v.isoformat()
            else:
                out[k] = v
        return out

    def _ensure_sqlite_initialized(self) -> None:
        if SQLITE_PATH.exists() and SQLITE_PATH.stat().st_size > 0:
            return
        SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE Brand (
                    brand_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE
                );

                CREATE TABLE Customer (
                    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL UNIQUE,
                    email TEXT
                );

                CREATE TABLE Employee (
                    emp_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('Salesperson', 'Manager')),
                    salary REAL NOT NULL CHECK (salary >= 0)
                );

                CREATE TABLE Car (
                    car_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    brand_id INTEGER NOT NULL REFERENCES Brand(brand_id) ON UPDATE CASCADE ON DELETE RESTRICT,
                    model TEXT NOT NULL,
                    year INTEGER NOT NULL CHECK (year BETWEEN 1990 AND 2030),
                    price REAL NOT NULL CHECK (price > 0),
                    status TEXT NOT NULL DEFAULT 'Available' CHECK (status IN ('Available', 'Reserved', 'Sold'))
                );

                CREATE TABLE CarMedia (
                    car_id INTEGER PRIMARY KEY REFERENCES Car(car_id) ON DELETE CASCADE,
                    image_file TEXT NOT NULL,
                    body_type TEXT NOT NULL DEFAULT 'Sedan',
                    exterior_color TEXT NOT NULL DEFAULT 'Pearl White',
                    transmission TEXT NOT NULL DEFAULT 'Automatic',
                    fuel_type TEXT NOT NULL DEFAULT 'Petrol',
                    engine_spec TEXT NOT NULL DEFAULT '2.5L 4-Cylinder',
                    mileage_km INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE Sale (
                    sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    car_id INTEGER NOT NULL UNIQUE REFERENCES Car(car_id) ON UPDATE CASCADE ON DELETE RESTRICT,
                    customer_id INTEGER NOT NULL REFERENCES Customer(customer_id) ON UPDATE CASCADE ON DELETE RESTRICT,
                    emp_id INTEGER NOT NULL REFERENCES Employee(emp_id) ON UPDATE CASCADE ON DELETE RESTRICT,
                    sale_date TEXT NOT NULL,
                    total REAL NOT NULL CHECK (total > 0)
                );

                CREATE TABLE Payment (
                    payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sale_id INTEGER NOT NULL REFERENCES Sale(sale_id) ON DELETE CASCADE,
                    amount REAL NOT NULL CHECK (amount > 0),
                    pay_date TEXT NOT NULL,
                    method TEXT NOT NULL CHECK (method IN ('Cash', 'Bank Transfer', 'Financing', 'Card'))
                );

                CREATE TRIGGER after_sale_insert
                AFTER INSERT ON Sale
                FOR EACH ROW
                BEGIN
                    UPDATE Car SET status = 'Sold' WHERE car_id = NEW.car_id;
                END;

                CREATE TRIGGER after_sale_delete
                AFTER DELETE ON Sale
                FOR EACH ROW
                BEGIN
                    UPDATE Car SET status = 'Available' WHERE car_id = OLD.car_id;
                END;

                CREATE INDEX idx_car_model ON Car(model);
                CREATE INDEX idx_car_status ON Car(status);
                CREATE INDEX idx_car_status_brand ON Car(status, brand_id);
                CREATE INDEX idx_customer_phone ON Customer(phone);
                CREATE INDEX idx_sale_date ON Sale(sale_date);

                CREATE VIEW available_cars AS
                SELECT c.car_id, b.name AS brand, c.model, c.year, c.price
                FROM Car c
                JOIN Brand b ON c.brand_id = b.brand_id
                WHERE c.status = 'Available';

                CREATE VIEW sales_summary AS
                WITH payment_totals AS (
                    SELECT
                        sale_id,
                        COUNT(*) AS payment_count,
                        COALESCE(SUM(amount), 0) AS paid_amount,
                        MAX(pay_date) AS last_pay_date
                    FROM Payment
                    GROUP BY sale_id
                )
                SELECT
                    s.sale_id,
                    s.sale_date,
                    s.total,
                    c.car_id,
                    b.name AS brand,
                    c.model,
                    c.year,
                    cu.customer_id,
                    cu.name AS customer_name,
                    cu.phone AS customer_phone,
                    e.emp_id,
                    e.name AS employee_name,
                    e.role AS employee_role,
                    COALESCE(pt.payment_count, 0) AS payment_count,
                    COALESCE(pt.paid_amount, 0) AS paid_amount,
                    (s.total - COALESCE(pt.paid_amount, 0)) AS balance_due,
                    pt.last_pay_date
                FROM Sale s
                JOIN Car c ON s.car_id = c.car_id
                JOIN Brand b ON c.brand_id = b.brand_id
                JOIN Customer cu ON s.customer_id = cu.customer_id
                JOIN Employee e ON s.emp_id = e.emp_id
                LEFT JOIN payment_totals pt ON pt.sale_id = s.sale_id;

                INSERT INTO Brand (name) VALUES
                    ('Toyota'), ('Hyundai'), ('Nissan'), ('Lexus'), ('Ford'), ('GMC'), ('Honda');

                INSERT INTO Customer (name, phone, email) VALUES
                    ('Abdullah Alharbi', '0501111111', 'abdullah@example.com'),
                    ('Khalid Alqahtani', '0502222222', 'khalid@example.com'),
                    ('Nasser Alotaibi',  '0553482190', 'nasser.otaibi@example.com'),
                    ('Turki Aldossary',  '0548291034', 'turki.dossary@example.com'),
                    ('Maha Alshehri',    '0561928475', 'maha.shehri@example.com'),
                    ('Saud Almutairi',   '0537741209', 'saud.m@example.com');

                INSERT INTO Employee (name, role, salary) VALUES
                    ('Ahmed Almutairi',  'Salesperson', 7000.00),
                    ('Faisal Alsubaie',  'Manager',     12000.00),
                    ('Fares Alzahrani',  'Salesperson', 7800.00),
                    ('Mohammed Alyousef','Salesperson', 7500.00);

                INSERT INTO Car (brand_id, model, year, price, status) VALUES
                    (1, 'Camry',        2024,  98000.00, 'Available'),
                    (2, 'Sonata',       2023,  85000.00, 'Available'),
                    (3, 'Patrol',       2024, 320000.00, 'Available'),
                    (1, 'Land Cruiser', 2025, 345000.00, 'Available'),
                    (4, 'ES 350',       2025, 224000.00, 'Available'),
                    (5, 'Bronco',       2024, 238000.00, 'Available'),
                    (6, 'Yukon Denali', 2025, 368000.00, 'Available'),
                    (2, 'Palisade',     2024, 179000.00, 'Available'),
                    (3, 'Altima',       2024, 109000.00, 'Available'),
                    (4, 'LX 600',       2025, 515000.00, 'Available'),
                    (7, 'Accord',       2023, 132000.00, 'Available');

                INSERT INTO CarMedia (car_id, image_file, body_type, exterior_color, transmission, fuel_type, engine_spec, mileage_km) VALUES
                    (1,  'toyota-camry.jpg',       'Sedan',    'Celestial Silver', '8-Speed Auto',  'Hybrid', '2.5L Hybrid · 225 hp', 0),
                    (2,  'hyundai-sonata.jpg',     'Sedan',    'Pearl White',      '8-Speed Auto',  'Petrol', '2.5L GDI · 191 hp',    4200),
                    (3,  'nissan-patrol.jpg',      'SUV',      'Pearl White',      '7-Speed Auto',  'Petrol', '5.6L V8 · 400 hp',     0),
                    (4,  'toyota-landcruiser.jpg', 'SUV',      'Precious Silver',  '10-Speed Auto', 'Petrol', '3.5L Twin-Turbo V6',   0),
                    (5,  'lexus-es350.jpg',        'Luxury',   'Eminent White',    '8-Speed Auto',  'Petrol', '3.5L V6 · 302 hp',     0),
                    (6,  'ford-bronco.jpg',        'Off-Road', 'Eruption Green',   '10-Speed Auto', 'Petrol', '2.7L EcoBoost V6',     1850),
                    (7,  'gmc-yukon.jpg',          'SUV',      'Onyx Black',       '10-Speed Auto', 'Petrol', '6.2L V8 · 420 hp',     0),
                    (8,  'hyundai-palisade.jpg',   'SUV',      'Abyss Black',      '8-Speed Auto',  'Petrol', '3.8L V6 · 291 hp',     2100),
                    (9,  'nissan-altima.jpg',      'Sedan',    'Gun Metallic',     'Xtronic CVT',   'Petrol', '2.5L DOHC · 188 hp',   0),
                    (10, 'lexus-lx600.jpg',        'Luxury',   'Manganese Luster', '10-Speed Auto', 'Petrol', '3.5L Twin-Turbo V6',   0),
                    (11, 'honda-accord.jpg',       'Sedan',    'Platinum White',   'CVT Auto',      'Petrol', '1.5L Turbo · 192 hp',  0);
                """
            )
            today = date.today().isoformat()
            # Mirror the same 3 seed transactions + second installment
            conn.execute(
                "INSERT INTO Sale (car_id, customer_id, emp_id, sale_date, total) VALUES (2, 1, 1, ?, 85000.00)",
                (today,),
            )
            conn.execute(
                "INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (1, 85000.00, ?, 'Cash')",
                (today,),
            )
            conn.execute(
                "INSERT INTO Sale (car_id, customer_id, emp_id, sale_date, total) VALUES (8, 3, 3, ?, 179000.00)",
                (today,),
            )
            conn.execute(
                "INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (2, 100000.00, ?, 'Bank Transfer')",
                (today,),
            )
            conn.execute(
                "INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (2, 40000.00, ?, 'Card')",
                (today,),
            )
            conn.execute(
                "INSERT INTO Sale (car_id, customer_id, emp_id, sale_date, total) VALUES (9, 5, 4, ?, 109000.00)",
                (today,),
            )
            conn.execute(
                "INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (3, 109000.00, ?, 'Financing')",
                (today,),
            )
            conn.commit()

    def _decorate_car(self, row: dict) -> dict:
        key = (row.get("brand"), row.get("model"))
        fallback = DEFAULT_CAR_MEDIA.get(
            key,
            ("toyota-camry.jpg", "Sedan", "Pearl White", "Automatic", "Petrol", "2.5L 4-Cylinder", 0),
        )
        row.setdefault("image_file", fallback[0])
        if not row.get("image_file"):
            row["image_file"] = fallback[0]
        row["body_type"] = row.get("body_type") or fallback[1]
        row["exterior_color"] = row.get("exterior_color") or fallback[2]
        row["transmission"] = row.get("transmission") or fallback[3]
        row["fuel_type"] = row.get("fuel_type") or fallback[4]
        row["engine_spec"] = row.get("engine_spec") or fallback[5]
        row["mileage_km"] = int(row.get("mileage_km") or 0)
        row["brand_logo"] = BRAND_LOGOS.get(row.get("brand", ""), "")
        return row

    def _has_carmedia_table(self, conn) -> bool:
        if self.engine == "sqlite":
            return True
        row = self._fetchone(
            conn,
            "SELECT COUNT(*) AS cnt FROM information_schema.tables WHERE table_schema = %s AND table_name = 'CarMedia'",
            (self.db_name,),
        )
        return bool(row and row["cnt"] > 0)

    # ── Read Queries ──────────────────────────────────────────────────────────

    def get_brands(self) -> list[dict]:
        with self.connection() as conn:
            rows = self._fetchall(
                conn,
                """
                SELECT
                    b.brand_id,
                    b.name,
                    COUNT(c.car_id) AS total_cars,
                    SUM(CASE WHEN c.status = 'Available' THEN 1 ELSE 0 END) AS available_cars
                FROM Brand b
                LEFT JOIN Car c ON c.brand_id = b.brand_id
                GROUP BY b.brand_id, b.name
                ORDER BY b.brand_id
                """,
            )
            for r in rows:
                r["available_cars"] = int(r["available_cars"] or 0)
                r["total_cars"] = int(r["total_cars"] or 0)
                r["logo"] = BRAND_LOGOS.get(r["name"], "")
            return rows

    def get_cars(
        self,
        brand_id: int | None = None,
        status: str | None = None,
        q: str | None = None,
        max_price: float | None = None,
    ) -> list[dict]:
        with self.connection() as conn:
            has_media = self._has_carmedia_table(conn)
            select_media = (
                ", m.image_file, m.body_type, m.exterior_color, m.engine_spec, m.mileage_km"
                if has_media
                else ""
            )
            join_media = "LEFT JOIN CarMedia m ON m.car_id = c.car_id" if has_media else ""

            where = ["1 = 1"]
            params: list = []
            if brand_id:
                where.append("c.brand_id = %s")
                params.append(brand_id)
            if status and status in ("Available", "Reserved", "Sold"):
                where.append("c.status = %s")
                params.append(status)
            if q:
                like = f"%{q.strip()}%"
                where.append("(c.model LIKE %s OR b.name LIKE %s OR CAST(c.year AS CHAR) LIKE %s)")
                params.extend([like, like, like])
            if max_price and max_price > 0:
                where.append("c.price <= %s")
                params.append(max_price)

            sql = f"""
                SELECT
                    c.car_id, c.brand_id, b.name AS brand, c.model, c.year, c.price, c.status
                    {select_media}
                FROM Car c
                JOIN Brand b ON c.brand_id = b.brand_id
                {join_media}
                WHERE {' AND '.join(where)}
                ORDER BY
                    CASE c.status WHEN 'Available' THEN 0 WHEN 'Reserved' THEN 1 ELSE 2 END,
                    CASE WHEN b.name = 'Honda' AND c.model = 'Accord' THEN 0 ELSE 1 END,
                    c.year DESC,
                    c.car_id ASC
            """
            rows = self._fetchall(conn, sql, tuple(params))
            return [self._decorate_car(r) for r in rows]

    def get_available_cars_view(self) -> list[dict]:
        """Direct read from the Slide 14 saved VIEW `available_cars`."""
        with self.connection() as conn:
            return self._fetchall(conn, "SELECT car_id, brand, model, year, price FROM available_cars ORDER BY price ASC")

    def get_sales_summary(self) -> list[dict]:
        with self.connection() as conn:
            try:
                return self._fetchall(conn, "SELECT * FROM sales_summary ORDER BY sale_id DESC")
            except Exception:
                # Fallback if someone ran the bare minimal script without sales_summary view
                return self._fetchall(
                    conn,
                    """
                    SELECT
                        s.sale_id, s.sale_date, s.total,
                        c.car_id, b.name AS brand, c.model, c.year,
                        cu.customer_id, cu.name AS customer_name, cu.phone AS customer_phone,
                        e.emp_id, e.name AS employee_name, e.role AS employee_role,
                        COALESCE(pt.payment_count, 0) AS payment_count,
                        COALESCE(pt.paid_amount, 0) AS paid_amount,
                        (s.total - COALESCE(pt.paid_amount, 0)) AS balance_due
                    FROM Sale s
                    JOIN Car c ON s.car_id = c.car_id
                    JOIN Brand b ON c.brand_id = b.brand_id
                    JOIN Customer cu ON s.customer_id = cu.customer_id
                    JOIN Employee e ON s.emp_id = e.emp_id
                    LEFT JOIN (
                        SELECT sale_id, COUNT(*) AS payment_count, SUM(amount) AS paid_amount
                        FROM Payment GROUP BY sale_id
                    ) pt ON pt.sale_id = s.sale_id
                    ORDER BY s.sale_id DESC
                    """,
                )

    def get_payments(self) -> list[dict]:
        with self.connection() as conn:
            return self._fetchall(
                conn,
                """
                SELECT
                    p.payment_id, p.sale_id, p.amount, p.pay_date, p.method,
                    b.name AS brand, c.model, c.year, cu.name AS customer_name
                FROM Payment p
                JOIN Sale s ON p.sale_id = s.sale_id
                JOIN Car c ON s.car_id = c.car_id
                JOIN Brand b ON c.brand_id = b.brand_id
                JOIN Customer cu ON s.customer_id = cu.customer_id
                ORDER BY p.payment_id DESC
                """,
            )

    def get_customers(self, q: str | None = None) -> list[dict]:
        with self.connection() as conn:
            where = ""
            params: tuple = ()
            if q and q.strip():
                like = f"%{q.strip()}%"
                where = "WHERE cu.name LIKE %s OR cu.phone LIKE %s OR cu.email LIKE %s"
                params = (like, like, like)
            return self._fetchall(
                conn,
                f"""
                SELECT
                    cu.customer_id, cu.name, cu.phone, cu.email,
                    COUNT(s.sale_id) AS purchases,
                    COALESCE(SUM(s.total), 0) AS total_spent
                FROM Customer cu
                LEFT JOIN Sale s ON s.customer_id = cu.customer_id
                {where}
                GROUP BY cu.customer_id, cu.name, cu.phone, cu.email
                ORDER BY cu.customer_id ASC
                """,
                params,
            )

    def get_employees(self) -> list[dict]:
        with self.connection() as conn:
            return self._fetchall(
                conn,
                """
                SELECT
                    e.emp_id, e.name, e.role, e.salary,
                    COUNT(s.sale_id) AS closed_sales,
                    COALESCE(SUM(s.total), 0) AS revenue_generated
                FROM Employee e
                LEFT JOIN Sale s ON s.emp_id = e.emp_id
                GROUP BY e.emp_id, e.name, e.role, e.salary
                ORDER BY CASE e.role WHEN 'Manager' THEN 0 ELSE 1 END, e.emp_id ASC
                """,
            )

    def get_kpis(self) -> dict:
        with self.connection() as conn:
            car_stats = self._fetchone(
                conn,
                """
                SELECT
                    COUNT(*) AS total_cars,
                    SUM(CASE WHEN status = 'Available' THEN 1 ELSE 0 END) AS available_cars,
                    SUM(CASE WHEN status = 'Sold' THEN 1 ELSE 0 END) AS sold_cars
                FROM Car
                """,
            ) or {}
            sale_stats = self._fetchone(conn, "SELECT COUNT(*) AS sales_count, COALESCE(SUM(total), 0) AS total_revenue FROM Sale") or {}
            pay_stats = self._fetchone(conn, "SELECT COUNT(*) AS payments_count, COALESCE(SUM(amount), 0) AS total_collected FROM Payment") or {}
            revenue = float(sale_stats.get("total_revenue") or 0)
            collected = float(pay_stats.get("total_collected") or 0)
            return {
                "total_cars": int(car_stats.get("total_cars") or 0),
                "available_cars": int(car_stats.get("available_cars") or 0),
                "sold_cars": int(car_stats.get("sold_cars") or 0),
                "sales_count": int(sale_stats.get("sales_count") or 0),
                "payments_count": int(pay_stats.get("payments_count") or 0),
                "total_revenue": revenue,
                "total_collected": collected,
                "outstanding": max(0.0, revenue - collected),
            }

    def get_table_counts(self) -> list[dict]:
        tables = ["Brand", "Car", "Customer", "Employee", "Sale", "Payment"]
        out = []
        with self.connection() as conn:
            for tbl in tables:
                row = self._fetchone(conn, f"SELECT COUNT(*) AS cnt FROM {tbl}")
                out.append({"table": tbl, "rows": int(row["cnt"] if row else 0)})
        return out

    # ── Write Operations (Parameterized & Transactional) ──────────────────────

    def sell_car(self, car_id: int, customer_id: int, emp_id: int, amount: float, method: str) -> None:
        """Execute atomic sale + payment transaction (calls MySQL stored procedure `sell_car`)."""
        if amount <= 0:
            raise ValueError("Payment amount must be greater than zero.")
        if method not in ("Cash", "Bank Transfer", "Financing", "Card"):
            raise ValueError("Unsupported payment method.")

        with self.connection() as conn:
            if self.engine == "mysql":
                cur = conn.cursor()
                try:
                    cur.callproc("sell_car", (car_id, customer_id, emp_id, amount, method))
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
                finally:
                    cur.close()
            else:
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    car = self._fetchone(conn, "SELECT status, price FROM Car WHERE car_id = %s", (car_id,))
                    if not car:
                        raise ValueError("Vehicle not found.")
                    if car["status"] == "Sold":
                        raise ValueError("Vehicle is already sold.")
                    today = date.today().isoformat()
                    cur = conn.execute(
                        "INSERT INTO Sale (car_id, customer_id, emp_id, sale_date, total) VALUES (?, ?, ?, ?, ?)",
                        (car_id, customer_id, emp_id, today, float(car["price"])),
                    )
                    sale_id = cur.lastrowid
                    conn.execute(
                        "INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (?, ?, ?, ?)",
                        (sale_id, amount, today, method),
                    )
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise

    def void_sale(self, sale_id: int) -> None:
        """Delete a Sale row: ON DELETE CASCADE removes Payments, after_sale_delete restores Car."""
        with self.connection() as conn:
            sql = self._ph("DELETE FROM Sale WHERE sale_id = %s")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (sale_id,))
                deleted = cur.rowcount
                conn.commit()
                cur.close()
            else:
                cur = conn.execute(sql, (sale_id,))
                deleted = cur.rowcount
                conn.commit()
            if deleted == 0:
                raise ValueError("Sale record not found.")

    def add_payment(self, sale_id: int, amount: float, method: str) -> None:
        if amount <= 0:
            raise ValueError("Payment amount must be positive.")
        if method not in ("Cash", "Bank Transfer", "Financing", "Card"):
            raise ValueError("Unsupported payment method.")
        today = date.today().isoformat()
        with self.connection() as conn:
            sql = self._ph("INSERT INTO Payment (sale_id, amount, pay_date, method) VALUES (%s, %s, %s, %s)")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (sale_id, amount, today, method))
                conn.commit()
                cur.close()
            else:
                conn.execute(sql, (sale_id, amount, today, method))
                conn.commit()

    def add_car(
        self,
        brand_id: int,
        model: str,
        year: int,
        price: float,
        body_type: str = "Sedan",
        exterior_color: str = "Pearl White",
        engine_spec: str = "2.5L 4-Cylinder",
        image_file: str | None = None,
    ) -> int:
        model = model.strip()
        if not model:
            raise ValueError("Model name is required.")
        if not (1990 <= year <= 2030):
            raise ValueError("Model year must be between 1990 and 2030.")
        if price <= 0:
            raise ValueError("Price must be greater than zero.")

        with self.connection() as conn:
            sql = self._ph("INSERT INTO Car (brand_id, model, year, price, status) VALUES (%s, %s, %s, %s, 'Available')")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (brand_id, model, year, price))
                new_id = cur.lastrowid
                if self._has_carmedia_table(conn):
                    brand_row = self._fetchone(conn, "SELECT name FROM Brand WHERE brand_id = %s", (brand_id,))
                    img = image_file or self._pick_image_for_brand(brand_row["name"] if brand_row else "")
                    cur.execute(
                        "REPLACE INTO CarMedia (car_id, image_file, body_type, exterior_color, engine_spec) VALUES (%s, %s, %s, %s, %s)",
                        (new_id, img, body_type or "Sedan", exterior_color or "Pearl White", engine_spec or "2.5L 4-Cylinder"),
                    )
                conn.commit()
                cur.close()
            else:
                cur = conn.execute(sql, (brand_id, model, year, price))
                new_id = cur.lastrowid
                brand_row = self._fetchone(conn, "SELECT name FROM Brand WHERE brand_id = %s", (brand_id,))
                img = image_file or self._pick_image_for_brand(brand_row["name"] if brand_row else "")
                conn.execute(
                    "INSERT OR REPLACE INTO CarMedia (car_id, image_file, body_type, exterior_color, engine_spec) VALUES (?, ?, ?, ?, ?)",
                    (new_id, img, body_type or "Sedan", exterior_color or "Pearl White", engine_spec or "2.5L 4-Cylinder"),
                )
                conn.commit()
            return int(new_id)

    @staticmethod
    def _pick_image_for_brand(brand_name: str) -> str:
        by_brand = {
            "Toyota": "toyota-camry.jpg",
            "Hyundai": "hyundai-sonata.jpg",
            "Nissan": "nissan-patrol.jpg",
            "Lexus": "lexus-es350.jpg",
            "Ford": "ford-bronco.jpg",
            "GMC": "gmc-yukon.jpg",
            "Honda": "honda-accord.jpg",
        }
        return by_brand.get(brand_name, "toyota-camry.jpg")

    def delete_car(self, car_id: int) -> str | None:
        with self.connection() as conn:
            old_img = None
            if self._has_carmedia_table(conn):
                row = self._fetchone(conn, "SELECT image_file FROM CarMedia WHERE car_id = %s", (car_id,))
                if row:
                    old_img = row.get("image_file")
            sql = self._ph("DELETE FROM Car WHERE car_id = %s AND status != 'Sold'")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (car_id,))
                deleted = cur.rowcount
                conn.commit()
                cur.close()
            else:
                cur = conn.execute(sql, (car_id,))
                deleted = cur.rowcount
                conn.commit()
            if deleted == 0:
                raise ValueError("Only unsold vehicles can be removed.")
            return old_img

    def add_customer(self, name: str, phone: str, email: str) -> None:
        name = name.strip()
        phone = phone.strip()
        email = email.strip() or None
        if not name or not phone:
            raise ValueError("Customer name and mobile number are required.")
        with self.connection() as conn:
            sql = self._ph("INSERT INTO Customer (name, phone, email) VALUES (%s, %s, %s)")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (name, phone, email))
                conn.commit()
                cur.close()
            else:
                conn.execute(sql, (name, phone, email))
                conn.commit()

    def add_employee(self, name: str, role: str, salary: float) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Employee name is required.")
        if role not in ("Salesperson", "Manager"):
            raise ValueError("Role must be Salesperson or Manager.")
        if salary < 0:
            raise ValueError("Salary must be non-negative.")
        with self.connection() as conn:
            sql = self._ph("INSERT INTO Employee (name, role, salary) VALUES (%s, %s, %s)")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (name, role, salary))
                conn.commit()
                cur.close()
            else:
                conn.execute(sql, (name, role, salary))
                conn.commit()

    def add_brand(self, name: str) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Brand name is required.")
        with self.connection() as conn:
            sql = self._ph("INSERT INTO Brand (name) VALUES (%s)")
            if self.engine == "mysql":
                cur = conn.cursor()
                cur.execute(sql, (name,))
                conn.commit()
                cur.close()
            else:
                conn.execute(sql, (name,))
                conn.commit()
