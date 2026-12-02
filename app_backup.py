
import sqlite3
import secrets
import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, request, redirect, session,
    render_template_string, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-secret-before-production"
)

DATABASE = "wifi_pos.db"

PACKAGES = {
    "1 Hour": {"price": 10, "minutes": 60},
    "3 Hours": {"price": 20, "minutes": 180},
    "24 Hours": {"price": 50, "minutes": 1440},
    "7 Days": {"price": 200, "minutes": 10080},
}


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_db()

    # User accounts
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            created_at TEXT NOT NULL
        )
    """)

    # Sales table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voucher TEXT UNIQUE NOT NULL,
            package TEXT NOT NULL,
            price INTEGER NOT NULL,
            duration INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            payment_reference TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Add user_id to an older sales database if needed
    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(sales)"
        ).fetchall()
    ]

    if "user_id" not in columns:
        conn.execute("""
            ALTER TABLE sales
            ADD COLUMN user_id INTEGER
        """)

    # Create the first administrator account
    admin_exists = conn.execute("""
        SELECT id FROM users
        WHERE username = 'admin'
    """).fetchone()

    if not admin_exists:
        admin_password = os.environ.get(
            "ADMIN_PASSWORD",
            "admin123"
        )

        conn.execute("""
            INSERT INTO users (
                username, password_hash, role, created_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            "admin",
            generate_password_hash(admin_password),
            "admin",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    conn.commit()
    conn.close()


# ----------------------------
# ACCESS CONTROL
# ----------------------------

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")

        if session.get("role") != "admin":
            abort(403)

        return function(*args, **kwargs)
    return wrapper


def customer_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")

        if session.get("role") != "customer":
            abort(403)

        return function(*args, **kwargs)
    return wrapper


# ----------------------------
# HOME
# ----------------------------

@app.route("/")
def home():
    if "user_id" not in session:
        return redirect("/login")

    if session.get("role") == "admin":
        return redirect("/admin")

    return redirect("/customer")


# ----------------------------
# REGISTER CUSTOMER
# ----------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    error = ""

    if request.method == "POST":
        username = request.form.get(
            "username", ""
        ).strip().lower()

        password = request.form.get("password", "")

        if len(username) < 3:
            error = "Username must be at least 3 characters."

        elif len(password) < 8:
            error = "Password must be at least 8 characters."

        else:
            conn = get_db()

            try:
                conn.execute("""
                    INSERT INTO users (
                        username,
                        password_hash,
                        role,
                        created_at
                    )
                    VALUES (?, ?, 'customer', ?)
                """, (
                    username,
                    generate_password_hash(password),
                    datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                ))

                conn.commit()
                conn.close()

                return redirect("/login")

            except sqlite3.IntegrityError:
                conn.close()
                error = "Username already exists."

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Create Account</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial;
                background: linear-gradient(135deg, #0f172a, #312e81);
                min-height: 100vh;
                display: flex;
                justify-content: center;
                align-items: center;
                margin: 0;
            }
            .card {
                background: white;
                padding: 35px;
                border-radius: 18px;
                width: 340px;
                max-width: 90%;
            }
            input, button {
                width: 100%;
                padding: 13px;
                margin: 10px 0;
                box-sizing: border-box;
                border-radius: 8px;
            }
            input {
                border: 1px solid #cbd5e1;
            }
            button {
                background: #4f46e5;
                color: white;
                border: none;
                cursor: pointer;
            }
            .error { color: red; }
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Create Customer Account</h2>
            <p>Register to access WiFi packages.</p>

            <form method="POST">
                <input name="username"
                       placeholder="Choose username"
                       required minlength="3">

                <input type="password"
                       name="password"
                       placeholder="Choose password"
                       required minlength="8">

                <button type="submit">Create Account</button>
            </form>

            <p class="error">{{ error }}</p>

            <a href="/login">Already have an account? Login</a>
        </div>
    </body>
    </html>
    """, error=error)


# ----------------------------
# LOGIN
# ----------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        username = request.form.get(
            "username", ""
        ).strip().lower()

        password = request.form.get("password", "")

        conn = get_db()

        user = conn.execute("""
            SELECT * FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        conn.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            session.clear()

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect("/admin")

            return redirect("/customer")

        error = "Incorrect username or password."

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>WiFi POS Login</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial;
                background: linear-gradient(135deg, #0f172a, #312e81);
                min-height: 100vh;
                display: flex;
                justify-content: center;
                align-items: center;
                margin: 0;
            }
            .card {
                background: white;
                padding: 35px;
                border-radius: 18px;
                width: 340px;
                max-width: 90%;
            }
            input, button {
                width: 100%;
                padding: 13px;
                margin: 10px 0;
                box-sizing: border-box;
                border-radius: 8px;
            }
            input {
                border: 1px solid #cbd5e1;
            }
            button {
                background: #4f46e5;
                color: white;
                border: none;
                cursor: pointer;
            }
            .error { color: red; }
        </style>
    </head>
    <body>
        <div class="card">
            <h2>WiFi Hotspot</h2>
            <p>Login to your account</p>

            <form method="POST">
                <input name="username"
                       placeholder="Username"
                       required>

                <input type="password"
                       name="password"
                       placeholder="Password"
                       required>

                <button type="submit">Login</button>
            </form>

            <p class="error">{{ error }}</p>

            <a href="/register">Create a customer account</a>
        </div>
    </body>
    </html>
    """, error=error)


# ----------------------------
# ADMIN DASHBOARD
# ----------------------------

@app.route("/admin")
@admin_required
def admin_dashboard():
    conn = get_db()

    customers = conn.execute("""
        SELECT COUNT(*) FROM users
        WHERE role = 'customer'
    """).fetchone()[0]

    revenue = conn.execute("""
        SELECT COALESCE(SUM(price), 0)
        FROM sales
        WHERE status = 'PAID'
    """).fetchone()[0]

    sales = conn.execute("""
        SELECT sales.*, users.username
        FROM sales
        LEFT JOIN users ON sales.user_id = users.id
        ORDER BY sales.id DESC
        LIMIT 100
    """).fetchall()

    conn.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Admin Panel</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial;
                background: linear-gradient(135deg, #0f172a, #312e81);
                margin: 0;
                padding: 25px;
            }
            .container {
                max-width: 1100px;
                margin: auto;
            }
            h1 { color: white; }
            .card {
                background: white;
                padding: 22px;
                border-radius: 14px;
                margin: 20px 0;
            }
            .stats {
                display: flex;
                gap: 15px;
                flex-wrap: wrap;
            }
            .stat {
                flex: 1;
                min-width: 150px;
                background: white;
                padding: 20px;
                border-radius: 12px;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                min-width: 700px;
            }
            th, td {
                padding: 12px;
                border-bottom: 1px solid #ddd;
                text-align: left;
            }
            th {
                background: #312e81;
                color: white;
            }
            button {
                padding: 9px;
                background: #4f46e5;
                color: white;
                border: none;
                border-radius: 6px;
                cursor: pointer;
            }
            a { color: #4f46e5; }
            .table-wrap { overflow-x: auto; }
        </style>
    </head>
    <body>
    <div class="container">

        <h1>Administrator Panel</h1>
        <p style="color:white">
            Welcome, {{ session.username }}
            | <a href="/logout">Logout</a>
        </p>

        <div class="stats">
            <div class="stat">
                <h3>Customers</h3>
                <strong>{{ customers }}</strong>
            </div>
            <div class="stat">
                <h3>Revenue</h3>
                <strong>KES {{ revenue }}</strong>
            </div>
        </div>

        <div class="card">
            <h2>Sales Management</h2>

            <div class="table-wrap">
            <table>
                <tr>
                    <th>ID</th>
                    <th>Customer</th>
                    <th>Voucher</th>
                    <th>Package</th>
                    <th>Amount</th>
                    <th>Status</th>
                    <th>Action</th>
                </tr>

                {% for sale in sales %}
                <tr>
                    <td>{{ sale.id }}</td>
                    <td>{{ sale.username or 'POS Sale' }}</td>
                    <td>{{ sale.voucher }}</td>
                    <td>{{ sale.package }}</td>
                    <td>KES {{ sale.price }}</td>
                    <td>{{ sale.status }}</td>
                    <td>
                        {% if sale.status == 'PENDING' %}
                        <form method="POST"
                              action="/admin/confirm/{{ sale.id }}">
                            <button type="submit">
                                Confirm Payment
                            </button>
                        </form>
                        {% else %}
                        Paid
                        {% endif %}
                    </td>
                </tr>
                {% endfor %}
            </table>
            </div>
        </div>

    </div>
    </body>
    </html>
    """, customers=customers, revenue=revenue, sales=sales)


# ----------------------------
# CUSTOMER DASHBOARD
# ----------------------------

@app.route("/customer")
@customer_required
def customer_dashboard():
    conn = get_db()

    purchases = conn.execute("""
        SELECT * FROM sales
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Customer Portal</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial;
                background: linear-gradient(135deg, #0f172a, #312e81);
                margin: 0;
                padding: 25px;
            }
            .container {
                max-width: 900px;
                margin: auto;
            }
            h1 { color: white; }
            .card {
                background: white;
                padding: 22px;
                border-radius: 14px;
                margin: 20px 0;
            }
            .packages {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
                gap: 15px;
            }
            .package {
                border: 1px solid #ddd;
                padding: 15px;
                border-radius: 12px;
            }
            button {
                width: 100%;
                padding: 12px;
                background: #4f46e5;
                color: white;
                border: none;
                border-radius: 8px;
                cursor: pointer;
            }
            table {
                width: 100%;
                border-collapse: collapse;
            }
            th, td {
                padding: 12px;
                border-bottom: 1px solid #ddd;
                text-align: left;
            }
            th {
                background: #312e81;
                color: white;
            }
        </style>
    </head>
    <body>
    <div class="container">

        <h1>Customer Portal</h1>
        <p style="color:white">
            Welcome, {{ session.username }}
            | <a href="/logout">Logout</a>
        </p>

        <div class="card">
            <h2>Available WiFi Packages</h2>

            <div class="packages">
            {% for name, details in packages.items() %}
                <div class="package">
                    <h3>{{ name }}</h3>
                    <p>KES {{ details.price }}</p>

                    <form method="POST"
                          action="/customer/buy">
                        <input type="hidden"
                               name="package"
                               value="{{ name }}">
                        <button type="submit">
                            Purchase
                        </button>
                    </form>
                </div>
            {% endfor %}
            </div>

            <p>
                Purchases are pending until payment is confirmed.
            </p>
        </div>

        <div class="card">
            <h2>My Purchases</h2>

            <table>
                <tr>
                    <th>Package</th>
                    <th>Amount</th>
                    <th>Voucher</th>
                    <th>Status</th>
                </tr>

                {% for purchase in purchases %}
                <tr>
                    <td>{{ purchase.package }}</td>
                    <td>KES {{ purchase.price }}</td>
                    <td>{{ purchase.voucher }}</td>
                    <td>{{ purchase.status }}</td>
                </tr>
                {% endfor %}
            </table>
        </div>

    </div>
    </body>
    </html>
    """, packages=PACKAGES, purchases=purchases)


# ----------------------------
# CUSTOMER PURCHASE
# ----------------------------

@app.route("/customer/buy", methods=["POST"])
@customer_required
def customer_buy():
    package = request.form.get("package")

    if package not in PACKAGES:
        return "Invalid package", 400

    details = PACKAGES[package]

    conn = get_db()

    conn.execute("""
        INSERT INTO sales (
            voucher,
            package,
            price,
            duration,
            payment_method,
            payment_reference,
            status,
            created_at,
            user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        secrets.token_hex(4).upper(),
        package,
        details["price"],
        details["minutes"],
        "M-Pesa",
        "",
        "PENDING",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        session["user_id"]
    ))

    conn.commit()
    conn.close()

    return redirect("/customer")


# ----------------------------
# ADMIN CONFIRM PAYMENT
# ----------------------------

@app.route("/admin/confirm/<int:sale_id>", methods=["POST"])
@admin_required
def confirm_payment(sale_id):
    conn = get_db()

    conn.execute("""
        UPDATE sales
        SET status = 'PAID'
        WHERE id = ?
          AND status = 'PENDING'
    """, (sale_id,))

    conn.commit()
    conn.close()

    return redirect("/admin")


# ----------------------------
# LOGOUT
# ----------------------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ----------------------------
# ERROR PAGE
# ----------------------------

@app.errorhandler(403)
def forbidden(error):
    return """
    <h1>Access Denied</h1>
    <p>You do not have permission to access this page.</p>
    <a href="/">Return Home</a>
    """, 403


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
