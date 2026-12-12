"""
Al-Shaqra Motors — Car Dealership Web Portal & DBMS Interface
Flask + MySQL (mysql-connector-python) three-tier architecture.
"""

from __future__ import annotations

import io
import os
import secrets
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageOps, UnidentifiedImageError

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import DealershipDB
from translations import BODY_TYPES_AR, DB_NAMES_AR, TRANSLATIONS

BASE_DIR = Path(__file__).resolve().parent


def get_or_create_secret_key() -> str:
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    key_file = BASE_DIR / ".secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    os.chmod(key_file, 0o600)
    return generated


app = Flask(__name__)
app.secret_key = get_or_create_secret_key()
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB upload ceiling

UPLOAD_CARS_DIR = BASE_DIR / "static" / "img" / "cars" / "uploads"
UPLOAD_CARS_DIR.mkdir(parents=True, exist_ok=True)


def save_uploaded_car_image(file_storage) -> str | None:
    """Validate, EXIF-orient, and optimize an uploaded car photo to 960x600 JPEG."""
    if not file_storage or not file_storage.filename:
        return None
    raw = file_storage.read()
    if not raw:
        return None
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img = ImageOps.fit(img, (960, 600), method=Image.Resampling.LANCZOS, centering=(0.5, 0.55))
            filename = f"car-{secrets.token_hex(8)}.jpg"
            out_path = UPLOAD_CARS_DIR / filename
            img.save(out_path, "JPEG", quality=84, optimize=True, progressive=True)
            return f"uploads/{filename}"
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(TRANSLATIONS[get_lang()]["err_invalid_image"]) from exc


def cleanup_uploaded_image(rel_path: str | None) -> None:
    """Delete only files created inside static/img/cars/uploads/."""
    if not rel_path or not rel_path.startswith("uploads/"):
        return
    target = (BASE_DIR / "static" / "img" / "cars" / rel_path).resolve()
    try:
        if target.parent == UPLOAD_CARS_DIR.resolve() and target.exists():
            target.unlink()
    except OSError:
        pass

db = DealershipDB()


# ── Helpers & Template Context ───────────────────────────────────────────────

def get_lang() -> str:
    lang = session.get("lang", "ar")
    return "en" if lang == "en" else "ar"


def get_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(24)
        session["_csrf_token"] = token
    return token


def verify_csrf() -> None:
    expected = session.get("_csrf_token", "")
    provided = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
    if not expected or not secrets.compare_digest(expected, provided):
        abort(400, description="Invalid security token.")


def format_sar(value: float | int) -> str:
    return f"{int(round(float(value))):,}"


def translate_name(name: str) -> str:
    if get_lang() == "ar":
        return DB_NAMES_AR.get(name, name)
    return name


def translate_body(body_type: str) -> str:
    if get_lang() == "ar":
        return BODY_TYPES_AR.get(body_type, body_type)
    return body_type


@app.context_processor
def inject_globals():
    lang = get_lang()
    t = TRANSLATIONS[lang]
    return {
        "lang": lang,
        "dir": "rtl" if lang == "ar" else "ltr",
        "t": t,
        "csrf_token": get_csrf_token(),
        "format_sar": format_sar,
        "t_name": translate_name,
        "t_body": translate_body,
        "engine_info": db.engine_info(),
        "active_endpoint": request.endpoint or "home",
    }


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def safe_redirect_back(default_endpoint: str = "home"):
    ref = request.referrer or ""
    parsed = urlparse(ref)
    if parsed.path and not parsed.netloc or (parsed.netloc == request.host):
        return redirect(ref)
    return redirect(url_for(default_endpoint))


# ── Language Switch ──────────────────────────────────────────────────────────

@app.get("/lang/<code_>")
def switch_lang(code_: str):
    if code_ in ("en", "ar"):
        session["lang"] = code_
    return safe_redirect_back("home")


# ── Main Views ───────────────────────────────────────────────────────────────

@app.get("/")
def home():
    brand_id = request.args.get("brand_id", type=int)
    status = request.args.get("status", "").strip()
    q = request.args.get("q", "").strip()
    max_price = request.args.get("max_price", type=float)

    brands = db.get_brands()
    has_filters = any([brand_id, status, q, max_price])
    cars = db.get_cars(brand_id=brand_id, status=status or None, q=q or None, max_price=max_price)
    if not has_filters:
        cars = cars[:6]
    available_cars = [c for c in db.get_cars(status="Available")]
    customers = db.get_customers()
    employees = db.get_employees()
    kpis = db.get_kpis()

    return render_template(
        "index.html",
        brands=brands,
        cars=cars,
        available_cars=available_cars,
        customers=customers,
        employees=employees,
        kpis=kpis,
        filters={"brand_id": brand_id, "status": status, "q": q, "max_price": max_price},
    )


@app.get("/inventory")
def inventory():
    brand_id = request.args.get("brand_id", type=int)
    status = request.args.get("status", "").strip()
    q = request.args.get("q", "").strip()
    max_price = request.args.get("max_price", type=float)

    brands = db.get_brands()
    cars = db.get_cars(brand_id=brand_id, status=status or None, q=q or None, max_price=max_price)
    available_cars = [c for c in db.get_cars(status="Available")]
    customers = db.get_customers()
    employees = db.get_employees()
    kpis = db.get_kpis()

    return render_template(
        "inventory.html",
        brands=brands,
        cars=cars,
        available_cars=available_cars,
        customers=customers,
        employees=employees,
        kpis=kpis,
        filters={"brand_id": brand_id, "status": status, "q": q, "max_price": max_price},
    )


@app.get("/sales")
def sales():
    kpis = db.get_kpis()
    sales_list = db.get_sales_summary()
    payments_list = db.get_payments()
    available_cars = db.get_cars(status="Available")
    customers = db.get_customers()
    employees = db.get_employees()
    return render_template(
        "sales.html",
        kpis=kpis,
        sales_list=sales_list,
        payments_list=payments_list,
        available_cars=available_cars,
        customers=customers,
        employees=employees,
    )


@app.get("/people")
def people():
    q = request.args.get("q", "").strip()
    customers = db.get_customers(q=q or None)
    employees = db.get_employees()
    brands = db.get_brands()
    available_cars = db.get_cars(status="Available")
    return render_template(
        "people.html",
        customers=customers,
        employees=employees,
        brands=brands,
        available_cars=available_cars,
        search_q=q,
    )


# ── Transactional Form Actions ───────────────────────────────────────────────

@app.post("/actions/sell")
def action_sell():
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    try:
        car_id = int(request.form["car_id"])
        customer_id = int(request.form["customer_id"])
        emp_id = int(request.form["emp_id"])
        amount = float(request.form["amount"])
        method = request.form.get("method", "Cash").strip()
        db.sell_car(car_id, customer_id, emp_id, amount, method)
        flash(t["flash_sale_ok"], "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("sales"))


@app.post("/actions/sales/<int:sale_id>/void")
def action_void_sale(sale_id: int):
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    try:
        db.void_sale(sale_id)
        flash(t["flash_sale_voided"], "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("sales"))


@app.post("/actions/payments/add")
def action_add_payment():
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    try:
        sale_id = int(request.form["sale_id"])
        amount = float(request.form["amount"])
        method = request.form.get("method", "Cash").strip()
        db.add_payment(sale_id, amount, method)
        flash(t["flash_payment_ok"], "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("sales"))


@app.post("/actions/cars/add")
def action_add_car():
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    saved_image = None
    try:
        brand_id = int(request.form["brand_id"])
        model = request.form.get("model", "")
        year = int(request.form["year"])
        price = float(request.form["price"])
        body_type = request.form.get("body_type", "Sedan")
        exterior_color = request.form.get("exterior_color", "Pearl White")
        engine_spec = request.form.get("engine_spec", "2.5L 4-Cylinder")
        saved_image = save_uploaded_car_image(request.files.get("image_file"))
        db.add_car(brand_id, model, year, price, body_type, exterior_color, engine_spec, image_file=saved_image)
        flash(t["flash_car_ok"], "success")
    except Exception as exc:
        cleanup_uploaded_image(saved_image)
        flash(str(exc), "error")
    return redirect(url_for("inventory"))


@app.post("/actions/cars/<int:car_id>/delete")
def action_delete_car(car_id: int):
    verify_csrf()
    try:
        old_img = db.delete_car(car_id)
        cleanup_uploaded_image(old_img)
        flash("OK" if get_lang() == "en" else "تم حذف السيارة من المخزون.", "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("inventory"))


@app.post("/actions/customers/add")
def action_add_customer():
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    try:
        db.add_customer(
            request.form.get("name", ""),
            request.form.get("phone", ""),
            request.form.get("email", ""),
        )
        flash(t["flash_customer_ok"], "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("people"))


@app.post("/actions/employees/add")
def action_add_employee():
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    try:
        db.add_employee(
            request.form.get("name", ""),
            request.form.get("role", "Salesperson"),
            float(request.form["salary"]),
        )
        flash(t["flash_employee_ok"], "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("people"))


@app.post("/actions/brands/add")
def action_add_brand():
    verify_csrf()
    t = TRANSLATIONS[get_lang()]
    try:
        db.add_brand(request.form.get("name", ""))
        flash(t["flash_brand_ok"], "success")
    except Exception as exc:
        flash(str(exc), "error")
    return redirect(url_for("people"))


# ── JSON API (for instant live queries & external clients) ───────────────────

@app.get("/api/cars")
def api_cars():
    brand_id = request.args.get("brand_id", type=int)
    status = request.args.get("status")
    q = request.args.get("q")
    max_price = request.args.get("max_price", type=float)
    return jsonify(db.get_cars(brand_id=brand_id, status=status, q=q, max_price=max_price))


@app.get("/api/kpis")
def api_kpis():
    return jsonify({"engine": db.engine_info(), "kpis": db.get_kpis()})


if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5050"))
    app.run(host=host, port=port, debug=False)
