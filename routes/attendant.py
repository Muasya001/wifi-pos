
from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user


attendant_bp = Blueprint("attendant", __name__)


def attendant_only():
    return (
        current_user.is_authenticated
        and current_user.role == "attendant"
        and current_user.is_active
    )


@attendant_bp.route("/attendant/dashboard")
@login_required
def dashboard():
    if not attendant_only():
        abort(403)

    return render_template("attendant/dashboard.html")
