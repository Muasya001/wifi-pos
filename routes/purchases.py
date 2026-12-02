
import secrets

from flask import (
    Blueprint,
    redirect,
    url_for,
    flash,
    session,
    abort
)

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


@purchases_bp.route(
    "/customer/package/<int:package_id>/purchase",
    methods=["POST"]
)
def purchase_package(package_id):

    # Identify the router from the validated customer session.
    router = get_current_router()

    # Find the package and confirm it belongs to this router.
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

        return redirect(
            url_for("customers.dashboard")
        )

    guest_id = get_guest_id()

    # Create a pending purchase associated with this router.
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
        f"{package.name} selected successfully. Awaiting payment.",
        "success"
    )

    return redirect(
        url_for("customers.dashboard")
    )
