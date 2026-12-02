
import csv
import io
from datetime import datetime, timedelta

from flask import (
    Blueprint,
    redirect,
    url_for,
    render_template,
    flash,
    abort,
    request,
    make_response
)

from flask_login import login_required, current_user
from sqlalchemy import or_, cast, String

from extensions import db
from models.user import User
from models.package import Package
from models.purchase import Purchase
from models.router import Router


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


def get_purchase_query(search="", status=""):
    purchase_query = (
        db.session.query(Purchase, User.username)
        .outerjoin(User, Purchase.user_id == User.id)
    )

    if search:
        search_term = f"%{search}%"

        purchase_query = purchase_query.filter(
            or_(
                cast(Purchase.id, String).ilike(search_term),
                cast(Purchase.user_id, String).ilike(search_term),
                Purchase.package_name.ilike(search_term),
                Purchase.payment_reference.ilike(search_term),
                Purchase.guest_id.ilike(search_term),
                User.username.ilike(search_term)
            )
        )

    allowed_statuses = (
        "pending",
        "paid",
        "failed",
        "expired"
    )

    if status in allowed_statuses:
        purchase_query = purchase_query.filter(
            Purchase.status == status
        )
    else:
        status = ""

    return purchase_query, status


def get_router_statistics(router):
    """
    Calculate statistics for one router.

    Customers are identified by distinct registered user IDs
    or guest session IDs associated with its purchases.
    """

    purchases = Purchase.query.filter_by(
        router_id=router.id
    ).all()

    customer_keys = set()

    for purchase in purchases:
        if purchase.user_id:
            customer_keys.add(f"user:{purchase.user_id}")

        elif purchase.guest_id:
            customer_keys.add(f"guest:{purchase.guest_id}")

    paid_purchases = [
        purchase for purchase in purchases
        if purchase.status == "paid"
    ]

    pending_purchases = [
        purchase for purchase in purchases
        if purchase.status == "pending"
    ]

    revenue = sum(
        float(purchase.amount or 0)
        for purchase in paid_purchases
    )

    packages = Package.query.filter_by(
        router_id=router.id
    ).all()

    return {
        "router": router,
        "total_customers": len(customer_keys),
        "total_purchases": len(purchases),
        "paid_purchases": len(paid_purchases),
        "pending_purchases": len(pending_purchases),
        "revenue": revenue,
        "total_packages": len(packages),
        "active_packages": sum(
            1 for package in packages
            if package.is_active
        )
    }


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

    routers = (
        Router.query
        .filter_by(is_active=True)
        .order_by(Router.name.asc())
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
        pending_purchases=pending_purchases,
        routers=routers
    )


@admin_bp.route("/admin/router-analytics")
@login_required
def router_analytics():
    if not admin_only():
        abort(403)

    routers = (
        Router.query
        .order_by(Router.name.asc())
        .all()
    )

    selected_router_id = request.args.get(
        "router_id",
        type=int
    )

    selected_router = None

    if selected_router_id is not None:
        selected_router = db.session.get(
            Router,
            selected_router_id
        )

        if selected_router is None:
            abort(404)

        purchases = (
            Purchase.query
            .filter_by(router_id=selected_router.id)
            .order_by(Purchase.id.desc())
            .all()
        )

        packages = (
            Package.query
            .filter_by(router_id=selected_router.id)
            .order_by(Package.id.desc())
            .all()
        )

        statistics = get_router_statistics(selected_router)

    else:
        purchases = (
            Purchase.query
            .order_by(Purchase.id.desc())
            .all()
        )

        packages = (
            Package.query
            .order_by(Package.id.desc())
            .all()
        )

        statistics = None

    # Overall business figures include purchases and packages
    # that have not yet been assigned to a router.
    all_purchases = Purchase.query.all()

    all_paid_purchases = [
        purchase for purchase in all_purchases
        if purchase.status == "paid"
    ]

    all_pending_purchases = [
        purchase for purchase in all_purchases
        if purchase.status == "pending"
    ]

    overall_revenue = sum(
        float(purchase.amount or 0)
        for purchase in all_paid_purchases
    )

    overall_customer_keys = set()

    for purchase in all_purchases:
        if purchase.user_id:
            overall_customer_keys.add(
                f"user:{purchase.user_id}"
            )
        elif purchase.guest_id:
            overall_customer_keys.add(
                f"guest:{purchase.guest_id}"
            )

    router_statistics = [
        get_router_statistics(router)
        for router in routers
    ]

    purchase_rows = (
        db.session.query(Purchase, User.username)
        .outerjoin(User, Purchase.user_id == User.id)
    )

    if selected_router:
        purchase_rows = purchase_rows.filter(
            Purchase.router_id == selected_router.id
        )

    purchase_rows = (
        purchase_rows
        .order_by(Purchase.id.desc())
        .limit(100)
        .all()
    )

    return render_template(
        "admin/router_analytics.html",
        username=current_user.username,
        routers=routers,
        selected_router=selected_router,
        selected_router_id=selected_router_id,
        statistics=statistics,
        router_statistics=router_statistics,
        overall_revenue=overall_revenue,
        overall_customers=len(overall_customer_keys),
        overall_purchases=len(all_purchases),
        overall_paid=len(all_paid_purchases),
        overall_pending=len(all_pending_purchases),
        purchases=purchases,
        packages=packages,
        purchase_rows=purchase_rows
    )


@admin_bp.route("/admin/customers")
@login_required
def customers():
    if not admin_only():
        return redirect(url_for("customers.dashboard"))

    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/admin/purchases")
@login_required
def purchase_management():
    if not admin_only():
        return redirect(url_for("customers.dashboard"))

    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().lower()

    purchase_query, status = get_purchase_query(
        search,
        status
    )

    purchase_rows = (
        purchase_query
        .order_by(Purchase.id.desc())
        .all()
    )

    return render_template(
        "admin/purchases.html",
        username=current_user.username,
        purchase_rows=purchase_rows,
        search=search,
        selected_status=status,
        total_purchases=Purchase.query.count(),
        pending_purchases=Purchase.query.filter_by(
            status="pending"
        ).count(),
        paid_purchases=Purchase.query.filter_by(
            status="paid"
        ).count(),
        failed_purchases=Purchase.query.filter_by(
            status="failed"
        ).count(),
        expired_purchases=Purchase.query.filter_by(
            status="expired"
        ).count()
    )


@admin_bp.route("/admin/purchase/<int:purchase_id>")
@login_required
def purchase_detail(purchase_id):
    if not admin_only():
        return redirect(url_for("customers.dashboard"))

    purchase = db.session.get(Purchase, purchase_id)

    if purchase is None:
        abort(404)

    customer = None

    if purchase.user_id:
        customer = db.session.get(User, purchase.user_id)

    return render_template(
        "admin/purchase_detail.html",
        username=current_user.username,
        purchase=purchase,
        customer=customer
    )


@admin_bp.route("/admin/purchase/<int:purchase_id>/receipt")
@login_required
def purchase_receipt(purchase_id):
    if not admin_only():
        abort(403)

    purchase = db.session.get(Purchase, purchase_id)

    if purchase is None:
        abort(404)

    customer = None

    if purchase.user_id:
        customer = db.session.get(User, purchase.user_id)

    customer_name = (
        customer.username
        if customer
        else "Guest Customer"
    )

    return render_template(
        "admin/purchase_receipt.html",
        purchase=purchase,
        customer=customer,
        customer_name=customer_name,
        username=current_user.username
    )


@admin_bp.route("/admin/purchases/export")
@login_required
def export_purchases():
    if not admin_only():
        abort(403)

    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().lower()

    purchase_query, status = get_purchase_query(
        search,
        status
    )

    purchase_rows = (
        purchase_query
        .order_by(Purchase.id.desc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Purchase ID",
        "Customer Username",
        "Customer ID",
        "Guest ID",
        "Package",
        "Router",
        "Amount",
        "Duration",
        "Status",
        "Payment Reference",
        "Purchase Date",
        "Activation Date",
        "Expiry Date"
    ])

    for purchase, username in purchase_rows:
        duration = (
            f"{purchase.duration_value} "
            f"{purchase.duration_unit}"
        )

        writer.writerow([
            purchase.id,
            username or "Guest",
            purchase.user_id or "",
            purchase.guest_id or "",
            purchase.package_name,
            purchase.router.name if purchase.router else "",
            purchase.amount,
            duration,
            purchase.status,
            purchase.payment_reference or "",
            purchase.created_at or "",
            purchase.activated_at or "",
            purchase.expires_at or ""
        ])

    response = make_response(output.getvalue())

    response.headers["Content-Disposition"] = (
        "attachment; filename=wifi_purchases.csv"
    )

    response.headers["Content-Type"] = (
        "text/csv; charset=utf-8"
    )

    return response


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
        return redirect(
            request.referrer or url_for("admin.purchase_management")
        )

    if purchase.status != "pending":
        flash(
            "Only pending purchases can be confirmed.",
            "error"
        )
        return redirect(
            request.referrer or url_for("admin.purchase_management")
        )

    payment_reference = request.form.get(
        "payment_reference",
        ""
    ).strip()

    if not payment_reference:
        flash(
            "Enter the payment reference before confirming.",
            "error"
        )
        return redirect(
            request.referrer or url_for("admin.purchase_management")
        )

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
        return redirect(
            request.referrer or url_for("admin.purchase_management")
        )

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

    return redirect(
        request.referrer or url_for("admin.purchase_management")
    )
