
from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user


manager_bp = Blueprint("manager", __name__)


def manager_only():
    return (
        current_user.is_authenticated
        and current_user.role == "manager"
        and current_user.is_active
    )


@manager_bp.route("/manager/dashboard")
@login_required
def dashboard():
    if not manager_only():
        abort(403)

    return render_template("manager/dashboard.html")
