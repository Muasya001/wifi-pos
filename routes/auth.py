
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import (
    login_user,
    logout_user,
    current_user
)

from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

from extensions import db
from models.user import User


auth_bp = Blueprint("auth", __name__)


def redirect_by_role():

    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    elif current_user.role == "manager":
        return redirect(url_for("manager.dashboard"))

    elif current_user.role == "attendant":
        return redirect(url_for("attendant.dashboard"))

    elif current_user.role == "customer":
        return redirect(url_for("customers.dashboard"))

    logout_user()

    flash(
        "Your account has an unrecognized role. Contact the administrator.",
        "error"
    )

    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect_by_role()

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        user = User.query.filter_by(
            username=username
        ).first()

        if user and check_password_hash(
            user.password_hash,
            password
        ):

            if not user.is_active:
                flash(
                    "Your account has been suspended. Contact the administrator.",
                    "error"
                )

                return render_template("auth/login.html")

            login_user(user)

            return redirect_by_role()

        flash(
            "Invalid username or password.",
            "error"
        )

    return render_template("auth/login.html")


@auth_bp.route("/logout")
def logout():

    logout_user()

    flash(
        "You have been logged out.",
        "success"
    )

    return redirect(url_for("auth.login"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect_by_role()

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        if len(username) < 3:

            flash(
                "Username must have at least 3 characters.",
                "error"
            )

        elif len(password) < 8:

            flash(
                "Password must have at least 8 characters.",
                "error"
            )

        elif User.query.filter_by(
            username=username
        ).first():

            flash(
                "That username is already taken.",
                "error"
            )

        else:

            user = User(
                username=username,
                password_hash=generate_password_hash(password),
                role="customer",
                is_active=True
            )

            db.session.add(user)
            db.session.commit()

            flash(
                "Account created successfully. You can now log in.",
                "success"
            )

            return redirect(url_for("auth.login"))

    return render_template("auth/register.html")
