
from collections import defaultdict

from flask import Blueprint, render_template, request, abort
from flask_login import login_required, current_user

from extensions import db
from models.user import User
from models.purchase import Purchase
from models.router import Router


customer_management_bp = Blueprint(
    "customer_management",
    __name__
)


def staff_view_allowed():
    return (
        current_user.is_authenticated
        and current_user.role in [
            "admin",
            "manager",
            "attendant"
        ]
    )


@customer_management_bp.route("/admin/customer-management")
@login_required
def management():

    if not staff_view_allowed():
        abort(403)

    search = request.args.get("q", "").strip()
    router_id = request.args.get("router_id", type=int)

    selected_router = None

    if router_id is not None:
        selected_router = db.session.get(
            Router,
            router_id
        )

        if selected_router is None:
            abort(404)

    routers = (
        Router.query
        .order_by(Router.name.asc())
        .all()
    )

    purchase_query = Purchase.query

    if router_id is not None:
        purchase_query = purchase_query.filter_by(
            router_id=router_id
        )

    purchases = (
        purchase_query
        .order_by(Purchase.id.desc())
        .all()
    )

    purchases_by_user = defaultdict(list)
    guest_groups = defaultdict(list)

    for purchase in purchases:

        if purchase.user_id:
            purchases_by_user[
                purchase.user_id
            ].append(purchase)

        elif purchase.guest_id:
            guest_groups[
                (purchase.guest_id, purchase.router_id)
            ].append(purchase)

    customer_query = User.query.filter_by(
        role="customer"
    )

    if router_id is not None:
        customer_query = customer_query.filter(
            User.id.in_(purchases_by_user.keys())
        )

    registered_customers = (
        customer_query
        .order_by(User.id.desc())
        .all()
    )

    customer_rows = []

    for customer in registered_customers:

        customer_purchases = purchases_by_user.get(
            customer.id,
            []
        )

        if search:

            search_text = search.lower()

            searchable = (
                str(customer.id)
                + " "
                + customer.username
            ).lower()

            if search_text not in searchable:
                continue

        paid_purchases = [
            purchase
            for purchase in customer_purchases
            if purchase.status == "paid"
        ]

        customer_rows.append({
            "customer": customer,
            "purchase_count": len(customer_purchases),
            "paid_count": len(paid_purchases),
            "spending": sum(
                float(purchase.amount or 0)
                for purchase in paid_purchases
            ),
            "last_purchase": (
                customer_purchases[0].created_at
                if customer_purchases
                else None
            )
        })

    guest_rows = []

    for (
        guest_id,
        guest_router_id
    ), guest_purchases in guest_groups.items():

        router = db.session.get(
            Router,
            guest_router_id
        )

        if search:

            search_text = search.lower()

            searchable = (
                str(guest_id)
                + " "
                + str(guest_router_id)
                + " "
                + (router.name if router else "")
            ).lower()

            if search_text not in searchable:
                continue

        paid_purchases = [
            purchase
            for purchase in guest_purchases
            if purchase.status == "paid"
        ]

        guest_rows.append({
            "guest_id": guest_id,
            "router": router,
            "purchase_count": len(guest_purchases),
            "paid_count": len(paid_purchases),
            "spending": sum(
                float(purchase.amount or 0)
                for purchase in paid_purchases
            ),
            "last_purchase": guest_purchases[0].created_at
        })

    guest_rows.sort(
        key=lambda item: item["last_purchase"] or "",
        reverse=True
    )

    total_registered = len(registered_customers)

    active_registered = sum(
        1
        for customer in registered_customers
        if customer.is_active
    )

    suspended_registered = (
        total_registered - active_registered
    )

    total_guests = len(guest_groups)

    total_paid_revenue = sum(
        float(purchase.amount or 0)
        for purchase in purchases
        if purchase.status == "paid"
    )

    return render_template(
        "admin/customer_management.html",
        username=current_user.username,
        routers=routers,
        selected_router=selected_router,
        selected_router_id=router_id,
        search=search,
        customer_rows=customer_rows,
        guest_rows=guest_rows,
        total_registered=total_registered,
        active_registered=active_registered,
        suspended_registered=suspended_registered,
        total_guests=total_guests,
        total_paid_revenue=total_paid_revenue
    )


@customer_management_bp.route(
    "/admin/customer-management/<int:customer_id>"
)
@login_required
def customer_details(customer_id):

    if not staff_view_allowed():
        abort(403)

    customer = db.session.get(
        User,
        customer_id
    )

    if customer is None or customer.role != "customer":
        abort(404)

    purchases = (
        Purchase.query
        .filter_by(user_id=customer.id)
        .order_by(Purchase.id.desc())
        .all()
    )

    paid_purchases = [
        purchase
        for purchase in purchases
        if purchase.status == "paid"
    ]

    total_spending = sum(
        float(purchase.amount or 0)
        for purchase in paid_purchases
    )

    status_counts = {}

    for purchase in purchases:

        status = purchase.status or "Unknown"

        status_counts[status] = (
            status_counts.get(status, 0) + 1
        )

    return render_template(
        "admin/customer_details.html",
        username=current_user.username,
        customer=customer,
        purchases=purchases,
        total_purchases=len(purchases),
        paid_purchases=len(paid_purchases),
        total_spending=total_spending,
        status_counts=status_counts
    )
