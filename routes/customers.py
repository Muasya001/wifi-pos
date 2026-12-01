
from flask import Blueprint, render_template, session

from models.package import Package
from models.purchase import Purchase

customers_bp = Blueprint("customers", __name__)


@customers_bp.route("/customer/dashboard")
def dashboard():

    packages = (
        Package.query
        .filter_by(is_active=True)
        .order_by(Package.id.desc())
        .all()
    )

    guest_id = session.get("guest_id")

    purchases = []

    if guest_id:
        purchases = (
            Purchase.query
            .filter_by(guest_id=guest_id)
            .order_by(Purchase.id.desc())
            .all()
        )

    return render_template(
        "customer/dashboard.html",
        username="Guest",
        packages=packages,
        purchases=purchases,
        customer_care="0797350291"
    )
