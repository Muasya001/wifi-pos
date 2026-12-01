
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


packages_bp = Blueprint("packages", __name__)


def admin_only():
    if not current_user.is_authenticated or current_user.role != "admin":
        abort(403)


@packages_bp.route("/admin/packages", methods=["POST"])
@login_required
def create_package():

    admin_only()

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    price = request.form.get("price", "").strip()
    duration_value = request.form.get("duration_value", "").strip()
    duration_unit = request.form.get("duration_unit", "").strip()

    if not name or not price or not duration_value:
        flash("Please complete all required package fields.", "error")
        return redirect(url_for("admin.dashboard"))

    try:
        price = float(price)
        duration_value = int(duration_value)
    except ValueError:
        flash("Enter a valid price and duration.", "error")
        return redirect(url_for("admin.dashboard"))

    if price <= 0 or duration_value <= 0:
        flash("Price and duration must be greater than zero.", "error")
        return redirect(url_for("admin.dashboard"))

    if duration_unit not in ["minutes", "hours", "days"]:
        flash("Select a valid duration unit.", "error")
        return redirect(url_for("admin.dashboard"))

    package = Package(
        name=name,
        description=description,
        price=price,
        duration_value=duration_value,
        duration_unit=duration_unit,
        is_active=True
    )

    db.session.add(package)
    db.session.commit()

    flash(f"Package '{name}' created successfully.", "success")

    return redirect(url_for("admin.dashboard"))


@packages_bp.route("/admin/packages/<int:package_id>/toggle", methods=["POST"])
@login_required
def toggle_package(package_id):

    admin_only()

    package = db.session.get(Package, package_id)

    if package is None:
        abort(404)

    package.is_active = not package.is_active

    db.session.commit()

    status = "activated" if package.is_active else "deactivated"

    flash(f"Package '{package.name}' has been {status}.", "success")

    return redirect(url_for("admin.dashboard"))
