
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)

from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash

from extensions import db
from models.user import User


staff_management_bp = Blueprint(
    "staff_management",
    __name__
)


def admin_only():
    return (
        current_user.is_authenticated
        and current_user.role == "admin"
    )


@staff_management_bp.route("/admin/staff")
@login_required
def management():

    if not admin_only():
        abort(403)

    staff_members = (
        User.query
        .filter(User.role.in_(["manager", "attendant"]))
        .order_by(User.id.desc())
        .all()
    )

    total_staff = len(staff_members)

    active_staff = sum(
        1 for staff in staff_members
        if staff.is_active
    )

    suspended_staff = total_staff - active_staff

    managers = sum(
        1 for staff in staff_members
        if staff.role == "manager"
    )

    attendants = sum(
        1 for staff in staff_members
        if staff.role == "attendant"
    )

    return render_template(
        "admin/staff_management.html",
        username=current_user.username,
        staff_members=staff_members,
        total_staff=total_staff,
        active_staff=active_staff,
        suspended_staff=suspended_staff,
        managers=managers,
        attendants=attendants
    )


@staff_management_bp.route(
    "/admin/staff/create",
    methods=["POST"]
)
@login_required
def create_staff():

    if not admin_only():
        abort(403)

    username = request.form.get(
        "username", ""
    ).strip()

    password = request.form.get(
        "password", ""
    )

    role = request.form.get(
        "role", ""
    ).strip().lower()

    if len(username) < 3:
        flash(
            "Username must have at least 3 characters.",
            "error"
        )
        return redirect(url_for("staff_management.management"))

    if len(password) < 8:
        flash(
            "Password must have at least 8 characters.",
            "error"
        )
        return redirect(url_for("staff_management.management"))

    if role not in ["manager", "attendant"]:
        flash(
            "Please select a valid staff role.",
            "error"
        )
        return redirect(url_for("staff_management.management"))

    existing_user = User.query.filter_by(
        username=username
    ).first()

    if existing_user:
        flash(
            "That username is already in use.",
            "error"
        )
        return redirect(url_for("staff_management.management"))

    staff = User(
        username=username,
        password_hash=generate_password_hash(password),
        role=role,
        is_active=True
    )

    db.session.add(staff)
    db.session.commit()

    flash(
        f"{role.capitalize()} account created successfully.",
        "success"
    )

    return redirect(url_for("staff_management.management"))


@staff_management_bp.route(
    "/admin/staff/<int:staff_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_staff(staff_id):

    if not admin_only():
        abort(403)

    staff = db.session.get(User, staff_id)

    if staff is None:
        abort(404)

    if staff.role not in ["manager", "attendant"]:
        abort(403)

    if staff.id == current_user.id:
        flash(
            "You cannot change your own account status here.",
            "error"
        )
        return redirect(url_for("staff_management.management"))

    staff.is_active = not staff.is_active

    db.session.commit()

    status = (
        "activated"
        if staff.is_active
        else "suspended"
    )

    flash(
        f"Staff account {status} successfully.",
        "success"
    )

    return redirect(url_for("staff_management.management"))


@staff_management_bp.route(
    "/admin/staff/<int:staff_id>/change-role",
    methods=["POST"]
)
@login_required
def change_staff_role(staff_id):

    if not admin_only():
        abort(403)

    staff = db.session.get(User, staff_id)

    if staff is None:
        abort(404)

    if staff.role not in ["manager", "attendant"]:
        abort(403)

    new_role = request.form.get(
        "role", ""
    ).strip().lower()

    if new_role not in ["manager", "attendant"]:
        flash(
            "Please select a valid staff role.",
            "error"
        )
        return redirect(url_for("staff_management.management"))

    staff.role = new_role

    db.session.commit()

    flash(
        f"Staff role changed to {new_role.capitalize()}.",
        "success"
    )

    return redirect(url_for("staff_management.management"))
