
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    request,
    flash,
    abort
)

from flask_login import login_required, current_user
from sqlalchemy import func

from extensions import db
from models.router import Router


routers_bp = Blueprint("routers", __name__)


def admin_only():
    return (
        current_user.is_authenticated
        and current_user.role == "admin"
    )


def get_routers():
    return (
        Router.query
        .order_by(Router.id.desc())
        .all()
    )


def render_router_page(edit_router=None):
    return render_template(
        "admin/routers.html",
        username=current_user.username,
        routers=get_routers(),
        edit_router=edit_router,
        total_routers=Router.query.count(),
        active_routers=Router.query.filter_by(
            is_active=True
        ).count(),
        inactive_routers=Router.query.filter_by(
            is_active=False
        ).count()
    )


@routers_bp.route(
    "/admin/routers",
    methods=["GET", "POST"]
)
@login_required
def management():

    if not admin_only():
        abort(403)

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        location = request.form.get(
            "location", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        if not name:
            flash(
                "Enter a router name.",
                "error"
            )
            return redirect(
                url_for("routers.management")
            )

        existing_router = Router.query.filter(
            func.lower(Router.name) == name.lower()
        ).first()

        if existing_router:
            flash(
                "A router with that name already exists.",
                "error"
            )
            return redirect(
                url_for("routers.management")
            )

        router = Router(
            name=name,
            location=location or None,
            description=description or None,
            is_active=True
        )

        db.session.add(router)
        db.session.commit()

        flash(
            f"{router.name} has been added successfully.",
            "success"
        )

        return redirect(
            url_for("routers.management")
        )

    return render_router_page()


@routers_bp.route(
    "/admin/router/<int:router_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_router(router_id):

    if not admin_only():
        abort(403)

    router = db.session.get(
        Router,
        router_id
    )

    if router is None:
        abort(404)

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        location = request.form.get(
            "location", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        if not name:
            flash(
                "Router name cannot be empty.",
                "error"
            )
            return redirect(
                url_for(
                    "routers.edit_router",
                    router_id=router.id
                )
            )

        duplicate = Router.query.filter(
            func.lower(Router.name) == name.lower(),
            Router.id != router.id
        ).first()

        if duplicate:
            flash(
                "Another router already uses that name.",
                "error"
            )
            return redirect(
                url_for(
                    "routers.edit_router",
                    router_id=router.id
                )
            )

        router.name = name
        router.location = location or None
        router.description = description or None

        db.session.commit()

        flash(
            "Router details updated successfully.",
            "success"
        )

        return redirect(
            url_for("routers.management")
        )

    return render_router_page(
        edit_router=router
    )


@routers_bp.route(
    "/admin/router/<int:router_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_router(router_id):

    if not admin_only():
        abort(403)

    router = db.session.get(
        Router,
        router_id
    )

    if router is None:
        abort(404)

    router.is_active = not router.is_active

    db.session.commit()

    if router.is_active:
        flash(
            f"{router.name} has been activated.",
            "success"
        )
    else:
        flash(
            f"{router.name} has been deactivated.",
            "warning"
        )

    return redirect(
        url_for("routers.management")
    )
