
import secrets
import re

from flask import (
    Blueprint,
    redirect,
    url_for,
    flash,
    session,
    abort,
    request
)

from sqlalchemy import func

from extensions import db
from models.package import Package
from models.purchase import Purchase
from models.router import Router


purchases_bp = Blueprint("purchases", __name__)


def get_guest_id():
    if "guest_id" not in session:
        session["guest_id"] = secrets.token_urlsafe(32)

    return session["guest_id"]


def get_current_router():
    """
    Validate the router selected through the customer portal.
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


def find_duplicate_payment_reference(reference, exclude_purchase_id=None):
    """
    Find whether another purchase already uses this M-Pesa code.

    Comparison ignores letter case and surrounding whitespace.
    Checks all routers and all purchase statuses.
    """
    if not reference:
        return None

    query = Purchase.query.filter(
        func.upper(func.trim(Purchase.payment_reference)) == reference
    )

    if exclude_purchase_id is not None:
        query = query.filter(
            Purchase.id != exclude_purchase_id
        )

    return query.first()


@purchases_bp.route(
    "/customer/package/<int:package_id>/purchase",
    methods=["POST"]
)
def purchase_package(package_id):

    router = get_current_router()

    package = Package.query.filter_by(
        id=package_id,
        router_id=router.id,
        is_active=True
    ).first()

    if package is None:
        flash(
            "This WiFi package is unavailable for this router.",
            "error"
        )

        return redirect(url_for("customers.dashboard"))

    guest_id = get_guest_id()

    purchase = Purchase(
        user_id=None,
        guest_id=guest_id,
        package_id=package.id,
        router_id=router.id,
        package_name=package.name,
        amount=package.price,
        duration_value=package.duration_value,
        duration_unit=package.duration_unit,
        status="pending"
    )

    db.session.add(purchase)
    db.session.commit()

    flash(
        f"{package.name} selected successfully. "
        "Please make payment and submit your M-Pesa transaction code.",
        "success"
    )

    return redirect(url_for("customers.dashboard"))


@purchases_bp.route(
    "/customer/purchase/<int:purchase_id>/submit-reference",
    methods=["POST"]
)
def submit_payment_reference(purchase_id):

    router = get_current_router()
    guest_id = session.get("guest_id")

    if not guest_id:
        abort(404)

    purchase = Purchase.query.filter_by(
        id=purchase_id,
        guest_id=guest_id,
        router_id=router.id
    ).first()

    if purchase is None:
        abort(404)

    if purchase.status != "pending":
        flash(
            "This purchase is no longer awaiting payment.",
            "error"
        )
        return redirect(url_for("customers.dashboard"))

    payment_reference = request.form.get(
        "payment_reference",
        ""
    ).strip().upper()

    if not payment_reference:
        flash(
            "Please enter your M-Pesa transaction code.",
            "error"
        )
        return redirect(url_for("customers.dashboard"))

    if not re.fullmatch(r"[A-Z0-9]{5,30}", payment_reference):
        flash(
            "Enter a valid transaction code using letters and numbers.",
            "error"
        )
        return redirect(url_for("customers.dashboard"))

    # Check whether another purchase already uses this code.
    duplicate = find_duplicate_payment_reference(
        payment_reference,
        exclude_purchase_id=purchase.id
    )

    if duplicate:
        flash(
            "This M-Pesa transaction code has already been submitted "
            "for another purchase. Please check your code or contact "
            "customer care.",
            "error"
        )
        return redirect(url_for("customers.dashboard"))

    purchase.payment_reference = payment_reference

    db.session.commit()

    flash(
        "Your M-Pesa transaction code has been submitted. "
        "Your payment is awaiting verification.",
        "success"
    )

    return redirect(url_for("customers.dashboard"))
