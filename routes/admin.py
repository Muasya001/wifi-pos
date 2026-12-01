
from datetime import datetime, timedelta

from flask import (
    Blueprint,
    redirect,
    url_for,
    render_template,
    flash,
    abort,
    request
)

from flask_login import login_required, current_user

from extensions import db
from models.user import User
from models.package import Package
from models.purchase import Purchase


admin_bp = Blueprint("admin", __name__)


def admin_only():
    return (
        current_user.is_authenticated
        and current_user.role == "admin"
    )


def calculate_expiry(duration_value, duration_unit):
    unit = duration_unit.strip().lower()

    if unit in ("hour", "hours", "hr", "hrs"):
        return timedelta(hours=duration_value)

    if unit in ("minute", "minutes", "min", "mins"):
        return timedelta(minutes=duration_value)

    if unit in ("day", "days"):
        return timedelta(days=duration_value)

    if unit in ("week", "weeks"):
        return timedelta(weeks=duration_value)

    raise ValueError("Unsupported package duration unit.")


@admin_bp.route("/admin/dashboard")
@login_required
def dashboard():

    if not admin_only():
        return redirect(url_for("customers.dashboard"))

    customers = (
        User.query
        .filter_by(role="customer")
        .order_by(User.id.desc())
        .all()
    )

    packages = (
        Package.query
        .order_by(Package.id.desc())
        .all()
    )

    purchases = (
        Purchase.query
        .order_by(Purchase.id.desc())
        .all()
    )

    total_customers = len(customers)

    active_customers = sum(
        1 for customer in customers
        if customer.is_active
    )

    suspended_customers = total_customers - active_customers

    total_packages = len(packages)

    active_packages = sum(
        1 for package in packages
        if package.is_active
    )

    total_purchases = len(purchases)

    pending_purchases = sum(
        1 for purchase in purchases
        if purchase.status == "pending"
    )

    return render_template(
        "admin/dashboard.html",
        username=current_user.username,
        customers=customers,
        total_customers=total_customers,
        active_customers=active_customers,
        suspended_customers=suspended_customers,
        packages=packages,
        total_packages=total_packages,
        active_packages=active_packages,
        purchases=purchases,
        total_purchases=total_purchases,
        pending_purchases=pending_purchases
    )


@admin_bp.route("/admin/customers")
@login_required
def customers():

    if not admin_only():
        return redirect(url_for("customers.dashboard"))

    return redirect(url_for("admin.dashboard"))


@admin_bp.route(
    "/admin/customer/<int:customer_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_customer(customer_id):

    if not admin_only():
        abort(403)

    customer = db.session.get(User, customer_id)

    if customer is None or customer.role != "customer":
        abort(404)

    customer.is_active = not customer.is_active

    db.session.commit()

    if customer.is_active:
        flash(
            f"Customer {customer.username} has been activated.",
            "success"
        )
    else:
        flash(
            f"Customer {customer.username} has been suspended.",
            "success"
        )

    return redirect(url_for("admin.dashboard"))


@admin_bp.route(
    "/admin/purchase/<int:purchase_id>/confirm-payment",
    methods=["POST"]
)
@login_required
def confirm_payment(purchase_id):

    if not admin_only():
        abort(403)

    purchase = db.session.get(Purchase, purchase_id)

    if purchase is None:
        abort(404)

    if purchase.status == "paid":
        flash(
            "This purchase has already been marked as paid.",
            "warning"
        )
        return redirect(url_for("admin.dashboard"))

    if purchase.status != "pending":
        flash(
            "Only pending purchases can be confirmed.",
            "error"
        )
        return redirect(url_for("admin.dashboard"))

    payment_reference = request.form.get(
        "payment_reference",
        ""
    ).strip()

    if not payment_reference:
        flash(
            "Enter the payment reference before confirming.",
            "error"
        )
        return redirect(url_for("admin.dashboard"))

    try:
        duration = calculate_expiry(
            purchase.duration_value,
            purchase.duration_unit
        )
    except ValueError:
        flash(
            "Unsupported package duration. Check the package settings.",
            "error"
        )
        return redirect(url_for("admin.dashboard"))

    activation_time = datetime.now()
    expiry_time = activation_time + duration

    purchase.payment_reference = payment_reference
    purchase.activated_at = activation_time.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    purchase.expires_at = expiry_time.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    purchase.status = "paid"

    db.session.commit()

    flash(
        f"Purchase #{purchase.id} confirmed. "
        f"Package expires at {purchase.expires_at}.",
        "success"
    )

    return redirect(url_for("admin.dashboard"))
