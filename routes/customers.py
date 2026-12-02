
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    session,
    abort
)

from models.package import Package
from models.purchase import Purchase
from models.router import Router


customers_bp = Blueprint("customers", __name__)


def parse_datetime(value):
    """Convert stored datetime strings into datetime objects."""
    if not value:
        return None

    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def get_current_router():
    """
    Get the router selected through its unique portal token.

    The router ID is stored in the signed Flask session after
    the customer visits a valid router portal URL.
    """
    router_id = session.get("router_id")

    if not router_id:
        abort(404)

    try:
        router_id = int(router_id)
    except (ValueError, TypeError):
        abort(404)

    router = Router.query.filter_by(
        id=router_id,
        is_active=True
    ).first()

    if router is None:
        abort(404)

    return router


@customers_bp.route("/portal/<string:portal_token>")
def portal(portal_token):
    """
    Router-specific customer portal.

    Customers enter through a unique URL containing the
    router's private portal token.
    """

    router = Router.query.filter_by(
        portal_token=portal_token,
        is_active=True
    ).first()

    if router is None:
        abort(404)

    # Store the selected router in the customer's session.
    session["router_id"] = router.id

    return dashboard()


@customers_bp.route("/customer/dashboard")
def dashboard():

    router = get_current_router()

    # Only show active packages belonging to this router.
    packages = (
        Package.query
        .filter_by(
            is_active=True,
            router_id=router.id
        )
        .order_by(Package.id.desc())
        .all()
    )

    guest_id = session.get("guest_id")

    purchases = []

    if guest_id:
        purchases = (
            Purchase.query
            .filter_by(
                guest_id=guest_id,
                router_id=router.id
            )
            .order_by(Purchase.id.desc())
            .all()
        )

    now = datetime.now()

    active_purchases = []
    pending_purchases = []
    expired_purchases = []

    for purchase in purchases:

        expiry = parse_datetime(purchase.expires_at)

        purchase.remaining_seconds = 0
        purchase.display_status = purchase.status

        if purchase.status == "pending":

            pending_purchases.append(purchase)

        elif purchase.status == "paid":

            if expiry and expiry > now:

                purchase.remaining_seconds = int(
                    (expiry - now).total_seconds()
                )

                purchase.display_status = "active"
                active_purchases.append(purchase)

            elif expiry and expiry <= now:

                purchase.display_status = "expired"
                expired_purchases.append(purchase)

            else:
                # Paid purchase without an expiry date.
                # Do not invent an expiry time.
                purchase.display_status = "paid"
                active_purchases.append(purchase)

        elif purchase.status == "expired":

            purchase.display_status = "expired"
            expired_purchases.append(purchase)

        else:

            purchase.display_status = purchase.status

    return render_template(
        "customer/dashboard.html",
        username="Guest",
        router=router,
        packages=packages,
        purchases=purchases,
        active_purchases=active_purchases,
        pending_purchases=pending_purchases,
        expired_purchases=expired_purchases,
        customer_care="0797350291"
    )


@customers_bp.route(
    "/customer/purchase/<int:purchase_id>/receipt"
)
def purchase_receipt(purchase_id):

    # Require a valid router portal session.
    router = get_current_router()

    guest_id = session.get("guest_id")

    if not guest_id:
        abort(404)

    # Only allow this guest to view their own purchase
    # associated with the currently selected router.
    purchase = (
        Purchase.query
        .filter_by(
            id=purchase_id,
            guest_id=guest_id,
            router_id=router.id
        )
        .first()
    )

    if purchase is None:
        abort(404)

    return render_template(
        "customer/purchase_receipt.html",
        purchase=purchase,
        router=router,
        customer_name="Guest",
        customer_care="0797350291"
    )
