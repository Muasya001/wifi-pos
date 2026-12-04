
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
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


staff_settings_bp = Blueprint("staff_settings", __name__)


def staff_settings_allowed():
    return (
        current_user.is_authenticated
        and current_user.is_active
        and current_user.role in ("admin", "manager", "attendant")
    )


@staff_settings_bp.route("/staff/settings")
@login_required
def settings():
    if not staff_settings_allowed():
        abort(403)

    return render_template("staff/settings.html")


@staff_settings_bp.route("/staff/settings/password", methods=["POST"])
@login_required
def change_password():
    if not staff_settings_allowed():
        abort(403)

    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not check_password_hash(
        current_user.password_hash,
        current_password
    ):
        flash("Your current password is incorrect.", "error")
        return redirect(url_for("staff_settings.settings"))

    if len(new_password) < 8:
        flash(
            "Your new password must contain at least 8 characters.",
            "error"
        )
        return redirect(url_for("staff_settings.settings"))

    if new_password != confirm_password:
        flash("The new passwords do not match.", "error")
        return redirect(url_for("staff_settings.settings"))

    if check_password_hash(
        current_user.password_hash,
        new_password
    ):
        flash(
            "Your new password must be different from your current password.",
            "error"
        )
        return redirect(url_for("staff_settings.settings"))

    current_user.password_hash = generate_password_hash(new_password)
    db.session.commit()

    flash("Your password has been changed successfully.", "success")

    return redirect(url_for("staff_settings.settings"))
