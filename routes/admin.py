
import csv
import io
import re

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
from sqlalchemy import or_, cast, String, func

from extensions import db
from models.user import User
from models.package import Package
from models.purchase import Purchase
from models.router import Router


admin_bp = Blueprint("admin", __name__)


# --------------------------------------------------
# ROLE PERMISSIONS
# --------------------------------------------------

def has_role(*roles):
    return (
        current_user.is_authenticated
        and current_user.is_active
        and current_user.role in roles
    )


def admin_only():
    return has_role("admin")


def manager_or_admin():
    return has_role("admin", "manager")


def staff_view_allowed():
    return has_role("admin", "manager", "attendant")


# --------------------------------------------------
# GENERAL HELPERS
# --------------------------------------------------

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


def parse_purchase_date(value):
    if not value:
        return None

    try:
        return datetime.strptime(
            value,
            "%Y-%m-%d %H:%M:%S"
        )
    except (ValueError, TypeError):
        return None


def find_duplicate_payment_reference(
    reference,
    exclude_purchase_id=None
):
    if not reference:
        return None

    query = Purchase.query.filter(
        func.upper(func.trim(Purchase.payment_reference))
        == reference
    )

    if exclude_purchase_id is not None:
        query = query.filter(
            Purchase.id != exclude_purchase_id
        )

    return query.first()


def get_purchase_query(search="", status="", router_id=None):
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

    if router_id is not None:
        purchase_query = purchase_query.filter(
            Purchase.router_id == router_id
        )

    return purchase_query, status


def get_router_statistics(router):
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


def build_dashboard_charts(purchases, routers):
    today = datetime.now().date()
    revenue_labels = []
    revenue_values = []

    for days_ago in range(6, -1, -1):
        target_date = today - timedelta(days=days_ago)

        revenue_labels.append(
            target_date.strftime("%d %b")
        )

        daily_revenue = 0

        for purchase in purchases:
            if purchase.status != "paid":
                continue

            purchase_date = parse_purchase_date(
                purchase.created_at
            )

            if (
                purchase_date
                and purchase_date.date() == target_date
            ):
                daily_revenue += float(purchase.amount or 0)

        revenue_values.append(round(daily_revenue, 2))

    status_labels = [
        "Paid",
        "Pending",
        "Failed",
        "Expired"
    ]

    status_values = [
        sum(1 for p in purchases if p.status == "paid"),
        sum(1 for p in purchases if p.status == "pending"),
        sum(1 for p in purchases if p.status == "failed"),
        sum(1 for p in purchases if p.status == "expired")
    ]

    router_labels = []
    router_revenues = []

    for router in routers:
        router_purchases = Purchase.query.filter_by(
            router_id=router.id
        ).all()

        revenue = sum(
            float(p.amount or 0)
            for p in router_purchases
            if p.status == "paid"
        )

        router_labels.append(router.name)
        router_revenues.append(round(revenue, 2))

    return {
        "revenue_labels": revenue_labels,
        "revenue_values": revenue_values,
        "status_labels": status_labels,
        "status_values": status_values,
        "router_labels": router_labels,
        "router_revenues": router_revenues
    }


# --------------------------------------------------
# ADMIN DASHBOARD - ADMIN ONLY
# --------------------------------------------------

@admin_bp.route("/admin/dashboard")
@login_required
def dashboard():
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

    customer_query = User.query.filter_by(
        role="customer"
    )

    if selected_router:
        customer_query = customer_query.filter(
            User.id.in_(
                db.session.query(Purchase.user_id)
                .filter(
                    Purchase.router_id == selected_router.id,
                    Purchase.user_id.isnot(None)
                )
                .distinct()
            )
        )

    customers = (
        customer_query
        .order_by(User.id.desc())
        .all()
    )

    purchase_query = Purchase.query

    if selected_router:
        purchase_query = purchase_query.filter_by(
            router_id=selected_router.id
        )

    purchases = (
        purchase_query
        .order_by(Purchase.id.desc())
        .all()
    )

    package_query = Package.query

    if selected_router:
        package_query = package_query.filter_by(
            router_id=selected_router.id
        )

    packages = (
        package_query
        .order_by(Package.id.desc())
        .all()
    )

    customer_keys = set()

    for purchase in purchases:
        if purchase.user_id:
            customer_keys.add(f"user:{purchase.user_id}")
        elif purchase.guest_id:
            customer_keys.add(f"guest:{purchase.guest_id}")

    if not selected_router:
        for customer in customers:
            customer_keys.add(f"user:{customer.id}")

    guest_customer_count = len({
        purchase.guest_id
        for purchase in purchases
        if purchase.guest_id and not purchase.user_id
    })

    total_customers = len(customer_keys)

    active_customers = sum(
        1 for customer in customers
        if customer.is_active
    )

    suspended_customers = len(customers) - active_customers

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

    paid_purchases = sum(
        1 for purchase in purchases
        if purchase.status == "paid"
    )

    failed_purchases = sum(
        1 for purchase in purchases
        if purchase.status == "failed"
    )

    expired_purchases = sum(
        1 for purchase in purchases
        if purchase.status == "expired"
    )

    total_revenue = sum(
        float(purchase.amount or 0)
        for purchase in purchases
        if purchase.status == "paid"
    )

    charts = build_dashboard_charts(purchases, routers)

    recent_purchases = purchases[:10]

    return render_template(
        "admin/dashboard.html",
        username=current_user.username,
        customers=customers,
        total_customers=total_customers,
        active_customers=active_customers,
        suspended_customers=suspended_customers,
        guest_customer_count=guest_customer_count,
        packages=packages,
        total_packages=total_packages,
        active_packages=active_packages,
        purchases=recent_purchases,
        total_purchases=total_purchases,
        pending_purchases=pending_purchases,
        paid_purchases=paid_purchases,
        failed_purchases=failed_purchases,
        expired_purchases=expired_purchases,
        total_revenue=total_revenue,
        routers=routers,
        selected_router=selected_router,
        selected_router_id=selected_router_id,
        charts=charts
    )


# --------------------------------------------------
# ROUTER ANALYTICS - ADMIN AND MANAGER
# --------------------------------------------------

@admin_bp.route("/admin/router-analytics")
@login_required
def router_analytics():
    if not manager_or_admin():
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


# --------------------------------------------------
# CUSTOMER LIST
# --------------------------------------------------

@admin_bp.route("/admin/customers")
@login_required
def customers():
    if not staff_view_allowed():
        abort(403)

    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    return redirect(
        url_for("customer_management.management")
    )


# --------------------------------------------------
# PURCHASE MANAGEMENT - ALL STAFF CAN VIEW
# --------------------------------------------------

@admin_bp.route("/admin/purchases")
@login_required
def purchase_management():
    if not staff_view_allowed():
        abort(403)

    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().lower()
    router_id = request.args.get("router_id", type=int)

    selected_router = None

    if router_id is not None:
        selected_router = db.session.get(Router, router_id)

        if selected_router is None:
            abort(404)

    purchase_query, status = get_purchase_query(
        search,
        status,
        router_id
    )

    purchase_rows = (
        purchase_query
        .order_by(Purchase.id.desc())
        .all()
    )

    routers = (
        Router.query
        .order_by(Router.name.asc())
        .all()
    )

    count_query = Purchase.query

    if router_id is not None:
        count_query = count_query.filter_by(
            router_id=router_id
        )

    return render_template(
        "admin/purchases.html",
        username=current_user.username,
        purchase_rows=purchase_rows,
        search=search,
        selected_status=status,
        routers=routers,
        selected_router=selected_router,
        selected_router_id=router_id,
        total_purchases=count_query.count(),
        pending_purchases=count_query.filter_by(
            status="pending"
        ).count(),
        paid_purchases=count_query.filter_by(
            status="paid"
        ).count(),
        failed_purchases=count_query.filter_by(
            status="failed"
        ).count(),
        expired_purchases=count_query.filter_by(
            status="expired"
        ).count()
    )


# --------------------------------------------------
# PURCHASE DETAILS - ALL STAFF CAN VIEW
# --------------------------------------------------

@admin_bp.route("/admin/purchase/<int:purchase_id>")
@login_required
def purchase_detail(purchase_id):
    if not staff_view_allowed():
        abort(403)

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


# --------------------------------------------------
# RECEIPTS - ADMIN ONLY
# --------------------------------------------------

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


# --------------------------------------------------
# EXPORT PURCHASES - ADMIN AND MANAGER
# --------------------------------------------------

@admin_bp.route("/admin/purchases/export")
@login_required
def export_purchases():
    if not manager_or_admin():
        abort(403)

    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().lower()
    router_id = request.args.get("router_id", type=int)

    purchase_query, status = get_purchase_query(
        search,
        status,
        router_id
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


# --------------------------------------------------
# SUSPEND / ACTIVATE CUSTOMERS - ADMIN AND MANAGER
# --------------------------------------------------

@admin_bp.route(
    "/admin/customer/<int:customer_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_customer(customer_id):
    if not manager_or_admin():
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

    return redirect(
        request.referrer
        or url_for("customer_management.management")
    )


# --------------------------------------------------
# CONFIRM PAYMENT - ADMIN ONLY
# --------------------------------------------------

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
            request.referrer
            or url_for("admin.purchase_management")
        )

    if purchase.status != "pending":
        flash(
            "Only pending purchases can be confirmed.",
            "error"
        )
        return redirect(
            request.referrer
            or url_for("admin.purchase_management")
        )

    payment_reference = (
        purchase.payment_reference
        or request.form.get(
            "payment_reference",
            ""
        ).strip().upper()
    )

    payment_reference = payment_reference.strip().upper()

    if not payment_reference:
        flash(
            "No M-Pesa transaction code has been submitted. "
            "Enter a code only after independently verifying payment.",
            "error"
        )
        return redirect(
            request.referrer
            or url_for("admin.purchase_management")
        )

    if not re.fullmatch(r"[A-Z0-9]{5,30}", payment_reference):
        flash(
            "The M-Pesa transaction code is not in a valid format.",
            "error"
        )
        return redirect(
            request.referrer
            or url_for("admin.purchase_management")
        )

    duplicate = find_duplicate_payment_reference(
        payment_reference,
        exclude_purchase_id=purchase.id
    )

    if duplicate:
        flash(
            "Payment cannot be confirmed. This M-Pesa transaction code "
            f"is already associated with purchase #{duplicate.id}. "
            "Please investigate before activating this package.",
            "error"
        )
        return redirect(
            request.referrer
            or url_for("admin.purchase_management")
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
            request.referrer
            or url_for("admin.purchase_management")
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
        request.referrer
        or url_for("admin.purchase_management")
    )


# --------------------------------------------------
# REJECT PAYMENT - ADMIN ONLY
# --------------------------------------------------

@admin_bp.route(
    "/admin/purchase/<int:purchase_id>/reject-payment",
    methods=["POST"]
)
@login_required
def reject_payment(purchase_id):
    if not admin_only():
        abort(403)

    purchase = db.session.get(Purchase, purchase_id)

    if purchase is None:
        abort(404)

    if purchase.status != "pending":
        flash(
            "Only pending purchases can be rejected.",
            "error"
        )
        return redirect(
            request.referrer
            or url_for("admin.purchase_management")
        )

    purchase.status = "failed"
    purchase.activated_at = None
    purchase.expires_at = None

    db.session.commit()

    flash(
        f"Purchase #{purchase.id} has been rejected. "
        "The package was not activated.",
        "warning"
    )

    return redirect(
        request.referrer
        or url_for("admin.purchase_management")
    )
