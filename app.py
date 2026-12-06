import os
import sqlite3
import secrets
from functools import wraps
from datetime import datetime

from dotenv import load_dotenv

# Load secrets (SECRET_KEY, ADMIN_USERNAME, ADMIN_PASSWORD) from a gitignored
# .env file so they never live in the source code or version control.
load_dotenv()

from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    session, g, abort
)
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "shop.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
MAX_IMAGE_SIZE = (1200, 1600)  # downscale large uploads

CATEGORIES = ["Saaree", "Suits", "Lehenga", "Jewellery"]
# Categories that have subcategories. Categories not listed here (Lehenga,
# Jewellery) have none.
SUBCATEGORIES = {
    "Saaree": ["Daily wear", "Elegant", "Party/festive wear"],
    "Suits": ["Daily wear", "Elegant", "Party/festive wear"],
}
ORDER_STATUSES = ["Pending", "Processing", "Shipped", "Delivered", "Cancelled"]

# Currency and store details shown across the site.
CURRENCY = "₹"
STORE_NAME = "Baisaa.co"
STORE_OFFICE = "Deep Vihar, Delhi"
STORE_PHONE = "9870138628"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-change-me-in-production")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB upload cap
app.config["UPLOAD_DIR"] = UPLOAD_DIR

os.makedirs(UPLOAD_DIR, exist_ok=True)

login_manager = LoginManager(app)
login_manager.login_view = "customer_login"
login_manager.login_message = "Please sign in to continue."
login_manager.login_message_category = "warning"


# --------------------------------------------------------------------------- #
# Database helpers
# --------------------------------------------------------------------------- #
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS admin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS customer (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS product (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL,
            category TEXT NOT NULL,
            subcategory TEXT,
            image TEXT NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            total REAL NOT NULL,
            shipping REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Pending',
            ship_name TEXT NOT NULL,
            ship_phone TEXT NOT NULL,
            ship_address TEXT NOT NULL,
            ship_city TEXT NOT NULL,
            ship_zip TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customer(id)
        );

        CREATE TABLE IF NOT EXISTS order_item (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER,
            product_name TEXT NOT NULL,
            price REAL NOT NULL,
            qty INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        );
        """
    )

    # Migration: add the subcategory column to older databases that predate it.
    cols = [r["name"] for r in db.execute("PRAGMA table_info(product)")]
    if "subcategory" not in cols:
        db.execute("ALTER TABLE product ADD COLUMN subcategory TEXT")
        db.commit()

    # Seed a default admin account if none exists.
    existing = db.execute("SELECT COUNT(*) AS c FROM admin").fetchone()["c"]
    if existing == 0:
        username = os.environ.get("ADMIN_USERNAME", "admin")
        password = os.environ.get("ADMIN_PASSWORD", "admin123")
        db.execute(
            "INSERT INTO admin (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password)),
        )
        db.commit()
        print(f"[init] Created admin account: username='{username}' password='{password}'")
        print("[init] Change this via ADMIN_USERNAME / ADMIN_PASSWORD env vars or the DB.")

    db.commit()
    db.close()


# --------------------------------------------------------------------------- #
# Authentication (admins and customers share one Flask-Login session)
# --------------------------------------------------------------------------- #
class Admin(UserMixin):
    is_admin = True

    def __init__(self, row):
        self.id = row["id"]
        self.username = row["username"]

    def get_id(self):
        return f"admin-{self.id}"


class Customer(UserMixin):
    is_admin = False

    def __init__(self, row):
        self.id = row["id"]
        self.name = row["name"]
        self.email = row["email"]

    def get_id(self):
        return f"user-{self.id}"


@login_manager.user_loader
def load_user(user_id):
    try:
        kind, raw_id = user_id.split("-", 1)
    except (ValueError, AttributeError):
        return None
    db = get_db()
    if kind == "admin":
        row = db.execute("SELECT * FROM admin WHERE id = ?", (raw_id,)).fetchone()
        return Admin(row) if row else None
    if kind == "user":
        row = db.execute("SELECT * FROM customer WHERE id = ?", (raw_id,)).fetchone()
        return Customer(row) if row else None
    return None


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, "is_admin", False):
            flash("Admin sign in required.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def customer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, "is_admin", False):
            flash("Please sign in to your account to continue.", "warning")
            return redirect(url_for("customer_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


# --------------------------------------------------------------------------- #
# Utilities
# --------------------------------------------------------------------------- #
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_image(file_storage):
    """Validate, downscale and persist an uploaded image. Returns the stored filename."""
    if not file_storage or file_storage.filename == "":
        return None
    if not allowed_file(file_storage.filename):
        raise ValueError("Unsupported file type. Use PNG, JPG, WEBP or GIF.")

    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    fname = f"{secrets.token_hex(12)}.{ext}"
    dest = os.path.join(app.config["UPLOAD_DIR"], fname)

    try:
        img = Image.open(file_storage.stream)
        img.verify()  # confirm it is a real image
        file_storage.stream.seek(0)
        img = Image.open(file_storage.stream)
        if ext in ("jpg", "jpeg"):
            img = img.convert("RGB")
        img.thumbnail(MAX_IMAGE_SIZE)
        img.save(dest)
    except Exception as exc:
        raise ValueError(f"Could not process image: {exc}")

    return fname


SHIPPING_FEE = 99.0
FREE_SHIPPING_THRESHOLD = 1999.0


def cart_items():
    """Resolve the session cart into product rows with quantities and totals."""
    cart = session.get("cart", {})
    if not cart:
        return [], 0.0
    ids = tuple(int(pid) for pid in cart.keys())
    placeholders = ",".join("?" for _ in ids)
    rows = get_db().execute(
        f"SELECT * FROM product WHERE id IN ({placeholders})", ids
    ).fetchall()
    items, total = [], 0.0
    for row in rows:
        qty = cart.get(str(row["id"]), 0)
        subtotal = row["price"] * qty
        total += subtotal
        items.append({"product": row, "qty": qty, "subtotal": subtotal})
    return items, total


@app.context_processor
def inject_globals():
    cart = session.get("cart", {})
    return {
        "cart_count": sum(cart.values()) if cart else 0,
        "categories": CATEGORIES,
        "subcategories": SUBCATEGORIES,
        "currency": CURRENCY,
        "store_name": STORE_NAME,
        "store_office": STORE_OFFICE,
        "store_phone": STORE_PHONE,
        "year": datetime.now().year,
    }


# --------------------------------------------------------------------------- #
# Storefront routes
# --------------------------------------------------------------------------- #
@app.route("/")
def index():
    db = get_db()
    category = request.args.get("category")
    subcategory = request.args.get("subcategory")
    query = request.args.get("q", "").strip()

    sql = "SELECT * FROM product WHERE 1=1"
    params = []
    if category and category in CATEGORIES:
        sql += " AND category = ?"
        params.append(category)
        if subcategory and subcategory in SUBCATEGORIES.get(category, []):
            sql += " AND subcategory = ?"
            params.append(subcategory)
    if query:
        sql += " AND (name LIKE ? OR description LIKE ?)"
        params.extend([f"%{query}%", f"%{query}%"])
    sql += " ORDER BY created_at DESC"

    products = db.execute(sql, params).fetchall()
    featured = db.execute(
        "SELECT * FROM product ORDER BY created_at DESC LIMIT 3"
    ).fetchall()
    return render_template(
        "index.html",
        products=products,
        featured=featured,
        active_category=category,
        active_subcategory=subcategory,
        query=query,
    )


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    db = get_db()
    product = db.execute("SELECT * FROM product WHERE id = ?", (product_id,)).fetchone()
    if product is None:
        abort(404)
    related = db.execute(
        "SELECT * FROM product WHERE category = ? AND id != ? ORDER BY created_at DESC LIMIT 4",
        (product["category"], product_id),
    ).fetchall()
    return render_template("product.html", product=product, related=related)


# --------------------------------------------------------------------------- #
# Cart routes (session based)
# --------------------------------------------------------------------------- #
@app.route("/cart")
def cart():
    items, total = cart_items()
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    product = get_db().execute(
        "SELECT * FROM product WHERE id = ?", (product_id,)
    ).fetchone()
    if product is None:
        abort(404)
    qty = max(1, int(request.form.get("qty", 1)))
    cart = session.get("cart", {})
    cart[str(product_id)] = cart.get(str(product_id), 0) + qty
    session["cart"] = cart
    flash(f"Added “{product['name']}” to your bag.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def cart_update(product_id):
    qty = int(request.form.get("qty", 0))
    cart = session.get("cart", {})
    if qty <= 0:
        cart.pop(str(product_id), None)
    else:
        cart[str(product_id)] = qty
    session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/cart/remove/<int:product_id>", methods=["POST"])
def cart_remove(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart
    return redirect(url_for("cart"))


# --------------------------------------------------------------------------- #
# Customer account routes
# --------------------------------------------------------------------------- #
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated and not getattr(current_user, "is_admin", False):
        return redirect(url_for("account"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        errors = []
        if len(name) < 2:
            errors.append("Please enter your name.")
        if "@" not in email or "." not in email:
            errors.append("Please enter a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")

        db = get_db()
        if not errors:
            exists = db.execute(
                "SELECT 1 FROM customer WHERE email = ?", (email,)
            ).fetchone()
            if exists:
                errors.append("An account with that email already exists.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html", name=name, email=email)

        cur = db.execute(
            "INSERT INTO customer (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), datetime.now().isoformat()),
        )
        db.commit()
        row = db.execute("SELECT * FROM customer WHERE id = ?", (cur.lastrowid,)).fetchone()
        login_user(Customer(row))
        flash(f"Welcome to Baisaa.co, {name.split()[0]}!", "success")
        return redirect(request.args.get("next") or url_for("account"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"], endpoint="customer_login")
def customer_login():
    if current_user.is_authenticated and not getattr(current_user, "is_admin", False):
        return redirect(url_for("account"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        row = get_db().execute(
            "SELECT * FROM customer WHERE email = ?", (email,)
        ).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            login_user(Customer(row))
            flash("Signed in successfully.", "success")
            return redirect(request.args.get("next") or url_for("account"))
        flash("Invalid email or password.", "danger")
    return render_template("customer_login.html")


@app.route("/logout")
@login_required
def customer_logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("index"))


@app.route("/account")
@customer_required
def account():
    orders = get_db().execute(
        "SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC",
        (current_user.id,),
    ).fetchall()
    return render_template("account.html", orders=orders)


# --------------------------------------------------------------------------- #
# Checkout & orders
# --------------------------------------------------------------------------- #
@app.route("/checkout", methods=["GET", "POST"])
@customer_required
def checkout():
    items, total = cart_items()
    if not items:
        flash("Your bag is empty.", "warning")
        return redirect(url_for("cart"))

    shipping = 0.0 if total >= FREE_SHIPPING_THRESHOLD else SHIPPING_FEE
    grand_total = total + shipping

    if request.method == "POST":
        db = get_db()
        ship = {
            "name": request.form.get("name", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "city": request.form.get("city", "").strip(),
            "zip": request.form.get("zip", "").strip(),
        }
        errors = [f"{k.title()} is required." for k, v in ship.items() if not v]

        # Re-check stock at the moment of ordering.
        for item in items:
            if item["qty"] > item["product"]["stock"]:
                errors.append(
                    f"Only {item['product']['stock']} of “{item['product']['name']}” left in stock."
                )

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "checkout.html", items=items, total=total,
                shipping=shipping, grand_total=grand_total, form=ship,
            )

        cur = db.execute(
            """INSERT INTO orders
               (customer_id, total, shipping, status, ship_name, ship_phone,
                ship_address, ship_city, ship_zip, created_at)
               VALUES (?, ?, ?, 'Pending', ?, ?, ?, ?, ?, ?)""",
            (current_user.id, grand_total, shipping, ship["name"], ship["phone"],
             ship["address"], ship["city"], ship["zip"], datetime.now().isoformat()),
        )
        order_id = cur.lastrowid
        for item in items:
            p = item["product"]
            db.execute(
                """INSERT INTO order_item (order_id, product_id, product_name, price, qty)
                   VALUES (?, ?, ?, ?, ?)""",
                (order_id, p["id"], p["name"], p["price"], item["qty"]),
            )
            db.execute(
                "UPDATE product SET stock = stock - ? WHERE id = ?",
                (item["qty"], p["id"]),
            )
        db.commit()
        session["cart"] = {}
        flash("Order placed successfully. Thank you!", "success")
        return redirect(url_for("order_confirmation", order_id=order_id))

    # Prefill the shipping name with the customer's account name.
    form = {"name": current_user.name, "phone": "", "address": "", "city": "", "zip": ""}
    return render_template(
        "checkout.html", items=items, total=total,
        shipping=shipping, grand_total=grand_total, form=form,
    )


@app.route("/order/<int:order_id>")
@customer_required
def order_confirmation(order_id):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None or order["customer_id"] != current_user.id:
        abort(404)
    items = db.execute(
        "SELECT * FROM order_item WHERE order_id = ?", (order_id,)
    ).fetchall()
    return render_template("order_detail.html", order=order, items=items)


# --------------------------------------------------------------------------- #
# Admin authentication routes
# --------------------------------------------------------------------------- #
@app.route("/admin/login", methods=["GET", "POST"], endpoint="login")
def login():
    if current_user.is_authenticated and getattr(current_user, "is_admin", False):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = get_db().execute(
            "SELECT * FROM admin WHERE username = ?", (username,)
        ).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            login_user(Admin(row))
            flash("Welcome back, admin.", "success")
            return redirect(request.args.get("next") or url_for("admin_dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/admin/logout")
@admin_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("index"))


# --------------------------------------------------------------------------- #
# Admin management routes (protected)
# --------------------------------------------------------------------------- #
@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    products = db.execute("SELECT * FROM product ORDER BY created_at DESC").fetchall()
    order_count = db.execute("SELECT COUNT(*) AS c FROM orders").fetchone()["c"]
    revenue = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS r FROM orders WHERE status != 'Cancelled'"
    ).fetchone()["r"]
    stats = {
        "count": len(products),
        "value": sum(p["price"] * p["stock"] for p in products),
        "out_of_stock": sum(1 for p in products if p["stock"] == 0),
        "orders": order_count,
        "revenue": revenue,
    }
    return render_template("admin/dashboard.html", products=products, stats=stats)


@app.route("/admin/orders")
@admin_required
def admin_orders():
    orders = get_db().execute(
        """SELECT o.*, c.name AS customer_name, c.email AS customer_email
           FROM orders o JOIN customer c ON o.customer_id = c.id
           ORDER BY o.created_at DESC"""
    ).fetchall()
    return render_template("admin/orders.html", orders=orders, statuses=ORDER_STATUSES)


@app.route("/admin/order/<int:order_id>")
@admin_required
def admin_order_detail(order_id):
    db = get_db()
    order = db.execute(
        """SELECT o.*, c.name AS customer_name, c.email AS customer_email
           FROM orders o JOIN customer c ON o.customer_id = c.id
           WHERE o.id = ?""",
        (order_id,),
    ).fetchone()
    if order is None:
        abort(404)
    items = db.execute(
        "SELECT * FROM order_item WHERE order_id = ?", (order_id,)
    ).fetchall()
    return render_template(
        "admin/order_detail.html", order=order, items=items, statuses=ORDER_STATUSES
    )


@app.route("/admin/order/<int:order_id>/status", methods=["POST"])
@admin_required
def admin_order_status(order_id):
    status = request.form.get("status", "")
    if status not in ORDER_STATUSES:
        flash("Invalid status.", "danger")
        return redirect(url_for("admin_order_detail", order_id=order_id))
    db = get_db()
    db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    db.commit()
    flash(f"Order #{order_id} marked as {status}.", "success")
    return redirect(request.referrer or url_for("admin_order_detail", order_id=order_id))


@app.route("/admin/product/new", methods=["GET", "POST"])
@admin_required
def admin_product_new():
    if request.method == "POST":
        return _save_product(None)
    return render_template("admin/product_form.html", product=None)


@app.route("/admin/product/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_product_edit(product_id):
    product = get_db().execute(
        "SELECT * FROM product WHERE id = ?", (product_id,)
    ).fetchone()
    if product is None:
        abort(404)
    if request.method == "POST":
        return _save_product(product)
    return render_template("admin/product_form.html", product=product)


def _save_product(product):
    """Shared create/update handler. `product` is None when creating."""
    db = get_db()
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "").strip()
    subcategory = request.form.get("subcategory", "").strip()
    price_raw = request.form.get("price", "").strip()
    stock_raw = request.form.get("stock", "0").strip()

    errors = []
    if not name:
        errors.append("Product name is required.")
    if not description:
        errors.append("Description is required.")
    if category not in CATEGORIES:
        errors.append("Please choose a valid category.")

    # Subcategory handling: required for categories that have them, ignored (set
    # to None) for those that don't.
    valid_subs = SUBCATEGORIES.get(category, [])
    if valid_subs:
        if subcategory not in valid_subs:
            errors.append(f"Please choose a subcategory for {category}.")
    else:
        subcategory = None
    try:
        price = round(float(price_raw), 2)
        if price < 0:
            raise ValueError
    except ValueError:
        price = 0.0
        errors.append("Price must be a positive number.")
    try:
        stock = int(stock_raw)
        if stock < 0:
            raise ValueError
    except ValueError:
        stock = 0
        errors.append("Stock must be a non-negative whole number.")

    image_name = product["image"] if product else None
    file = request.files.get("image")
    if file and file.filename:
        try:
            saved = save_image(file)
            if saved:
                # remove old image on replacement
                if product and product["image"]:
                    old = os.path.join(app.config["UPLOAD_DIR"], product["image"])
                    if os.path.exists(old):
                        os.remove(old)
                image_name = saved
        except ValueError as exc:
            errors.append(str(exc))
    elif product is None:
        errors.append("A product image is required.")

    if errors:
        for e in errors:
            flash(e, "danger")
        # re-render form preserving entered values
        preserved = {
            "name": name, "description": description, "category": category,
            "subcategory": subcategory, "price": price_raw, "stock": stock_raw,
            "image": image_name, "id": product["id"] if product else None,
        }
        return render_template("admin/product_form.html", product=preserved)

    if product is None:
        db.execute(
            """INSERT INTO product (name, description, price, category, subcategory, image, stock, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, description, price, category, subcategory, image_name, stock,
             datetime.now().isoformat()),
        )
        flash(f"Product “{name}” published.", "success")
    else:
        db.execute(
            """UPDATE product SET name=?, description=?, price=?, category=?, subcategory=?, image=?, stock=?
               WHERE id=?""",
            (name, description, price, category, subcategory, image_name, stock, product["id"]),
        )
        flash(f"Product “{name}” updated.", "success")
    db.commit()
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/product/<int:product_id>/delete", methods=["POST"])
@admin_required
def admin_product_delete(product_id):
    db = get_db()
    product = db.execute("SELECT * FROM product WHERE id = ?", (product_id,)).fetchone()
    if product is None:
        abort(404)
    if product["image"]:
        path = os.path.join(app.config["UPLOAD_DIR"], product["image"])
        if os.path.exists(path):
            os.remove(path)
    db.execute("DELETE FROM product WHERE id = ?", (product_id,))
    db.commit()
    flash(f"Deleted “{product['name']}”.", "success")
    return redirect(url_for("admin_dashboard"))


# --------------------------------------------------------------------------- #
# Error handling
# --------------------------------------------------------------------------- #
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(413)
def too_large(e):
    flash("That image is too large (max 8 MB).", "danger")
    return redirect(request.referrer or url_for("index")), 413


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    # Debug is ON for local development, OFF if FLASK_DEBUG=0. (On PythonAnywhere
    # this block never runs — the platform imports the `app` object through its
    # own WSGI server, which does not enable the debugger, so production is safe.)
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(debug=debug, port=port)
