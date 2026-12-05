# LUMA — Clothing Shop

An attractive clothing e-commerce site built with Flask, with a password-protected
admin dashboard for managing products (photos, descriptions, prices, stock).

## Features

**Storefront**
- Modern, responsive design (hero, product grid, category filters, search)
- Product detail pages with related items
- Session-based shopping bag (add / update / remove, free-shipping threshold)

**Customer accounts**
- Register and sign in (`/register`, `/login`) with hashed passwords
- Checkout with shipping details — places a real order, decrements stock,
  re-checks availability, and clears the bag
- Account page (`/account`) with order history and order confirmations

**Admin** (`/admin`, login required)
- Secure login with hashed passwords (Flask-Login)
- Upload products with image, name, description, price, category, stock
- Edit and delete products; live inventory + revenue stats
- View all customer orders, see details, and update order status
  (Pending → Processing → Shipped → Delivered / Cancelled)
- Images are validated, auto-downscaled, and stored under `static/uploads/`

## Setup

```bash
# 1. Create the virtual environment and install dependencies
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# 2. (Optional) Load 12 demo products with placeholder images
./venv/bin/python seed.py

# 3. Run
./venv/bin/python app.py
```

Then open http://127.0.0.1:5000

> **macOS note:** port 5000 is often taken by AirPlay Receiver. If you see
> "Address already in use", run on another port: `PORT=5001 ./venv/bin/python app.py`
> (then use http://127.0.0.1:5001).

### Customer flow
Register at `/register`, browse the store, add items to the bag, and check out
at `/checkout`. Orders then appear under `/account` (and in the admin **Orders** tab).

## Admin access

The first run creates a default admin account:

- **Username:** `admin`
- **Password:** `admin123`

Sign in at http://127.0.0.1:5000/admin/login

**Change these credentials** before deploying. Set them before the first run via
environment variables:

```bash
export ADMIN_USERNAME="yourname"
export ADMIN_PASSWORD="a-strong-password"
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
```

(If the database already exists, delete `shop.db` first, or update the `admin`
row directly, so new credentials take effect.)

## Project structure

```
site-shop/
├── app.py                 # Flask app: routes, auth, DB, image handling
├── seed.py                # Optional demo-data generator
├── requirements.txt
├── shop.db                # SQLite DB (created on first run)
├── static/
│   ├── css/style.css      # All styling
│   └── uploads/           # Product images
└── templates/
    ├── base.html, index.html, product.html, cart.html, login.html, 404.html
    └── admin/             # base_admin.html, dashboard.html, product_form.html
```

## Notes for production

This runs on Flask's development server. Before going live:
- Set a real `SECRET_KEY` and strong admin credentials (env vars above)
- Serve behind a production WSGI server (gunicorn/uWSGI) and HTTPS
- The checkout button is a demo placeholder — wire in a real payment provider
  (e.g. Stripe) when ready.
