
from flask import (
    Blueprint,
    request,
    redirect,
    url_for,
    flash,
    abort
)

from flask_login import login_required, current_user

from extensions import db
from models.package import Package
from models.router import Router


packages_bp = Blueprint("packages", __name__)


def package_management_allowed():
    return (
        current_user.is_authenticated
        and current_user.role in ["admin", "manager"]
    )


def dashboard_redirect():
    if current_user.role == "manager":
        return redirect(url_for("manager.dashboard"))

    return redirect(url_for("admin.dashboard"))


@packages_bp.route("/admin/packages", methods=["POST"])
@login_required
def create_package():

    if not package_management_allowed():
        abort(403)

    name = request.form.get(
        "name", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    price = request.form.get(
        "price", ""
    ).strip()

    duration_value = request.form.get(
        "duration_value", ""
    ).strip()

    duration_unit = request.form.get(
        "duration_unit", ""
    ).strip()

    router_id = request.form.get(
        "router_id", ""
    ).strip()

    if not name or not price or not duration_value or not router_id:
        flash(
            "Complete all required fields and select a router.",
            "error"
        )
        return dashboard_redirect()

    try:
        price = float(price)
        duration_value = int(duration_value)
        router_id = int(router_id)

    except ValueError:
        flash(
            "Enter valid package details and select a valid router.",
            "error"
        )
        return dashboard_redirect()

    if price <= 0 or duration_value <= 0:
        flash(
            "Price and duration must be greater than zero.",
            "error"
        )
        return dashboard_redirect()

    if duration_unit not in ["minutes", "hours", "days"]:
        flash(
            "Select a valid duration unit.",
            "error"
        )
        return dashboard_redirect()

    router = db.session.get(
        Router,
        router_id
    )

    if router is None or not router.is_active:
        flash(
            "The selected router does not exist or is inactive.",
            "error"
        )
        return dashboard_redirect()

    package = Package(
        name=name,
        description=description,
        price=price,
        duration_value=duration_value,
        duration_unit=duration_unit,
        router_id=router.id,
        is_active=True
    )

    db.session.add(package)
    db.session.commit()

    flash(
        f"Package '{name}' created successfully for {router.name}.",
        "success"
    )

    return dashboard_redirect()


@packages_bp.route(
    "/admin/packages/<int:package_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_package(package_id):

    if not package_management_allowed():
        abort(403)

    package = db.session.get(
        Package,
        package_id
    )

    if package is None:
        abort(404)

    package.is_active = not package.is_active

    db.session.commit()

    status = (
        "activated"
        if package.is_active
        else "deactivated"
    )

    flash(
        f"Package '{package.name}' has been {status}.",
        "success"
    )

    return dashboard_redirect()
