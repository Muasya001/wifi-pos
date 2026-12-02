
from flask import (
    Blueprint,
    render_template,
    request,
    session,
    abort
)

from flask_login import login_required, current_user
from sqlalchemy import or_

from extensions import db
from models.purchase import Purchase, generate_voucher_code
from models.router import Router


vouchers_bp = Blueprint("vouchers", __name__)


def admin_only():
    return (
        current_user.is_authenticated
        and current_user.role == "admin"
    )


@vouchers_bp.route("/admin/vouchers")
@login_required
def management():

    if not admin_only():
        abort(403)

    # Issue codes for older purchases already marked as paid.
    old_paid_purchases = Purchase.query.filter_by(
        status="paid",
        voucher_code=None
    ).all()

    for purchase in old_paid_purchases:
        purchase.voucher_code = generate_voucher_code()

    if old_paid_purchases:
        db.session.commit()

    search = request.args.get("q", "").strip()
    router_id = request.args.get("router_id", type=int)

    query = Purchase.query.filter(
        Purchase.voucher_code.isnot(None)
    )

    if search:
        term = f"%{search}%"

        query = query.filter(
            or_(
                Purchase.voucher_code.ilike(term),
                Purchase.package_name.ilike(term),
                Purchase.payment_reference.ilike(term),
                Purchase.guest_id.ilike(term)
            )
        )

    if router_id:
        query = query.filter(
            Purchase.router_id == router_id
        )

    vouchers = (
        query
        .order_by(Purchase.id.desc())
        .all()
    )

    routers = Router.query.order_by(
        Router.name.asc()
    ).all()

    total_vouchers = Purchase.query.filter(
        Purchase.voucher_code.isnot(None)
    ).count()

    active_vouchers = Purchase.query.filter(
        Purchase.voucher_code.isnot(None),
        Purchase.status == "paid"
    ).count()

    expired_vouchers = Purchase.query.filter(
        Purchase.voucher_code.isnot(None),
        Purchase.status == "expired"
    ).count()

    return render_template(
        "admin/vouchers.html",
        username=current_user.username,
        vouchers=vouchers,
        routers=routers,
        search=search,
        selected_router_id=router_id,
        total_vouchers=total_vouchers,
        active_vouchers=active_vouchers,
        expired_vouchers=expired_vouchers
    )


@vouchers_bp.route("/customer/voucher/<int:purchase_id>")
def customer_voucher(purchase_id):

    guest_id = session.get("guest_id")
    router_id = session.get("router_id")

    if not guest_id or not router_id:
        abort(404)

    purchase = Purchase.query.filter_by(
        id=purchase_id,
        guest_id=guest_id,
        router_id=router_id,
        status="paid"
    ).first()

    if purchase is None or not purchase.voucher_code:
        abort(404)

    return render_template(
        "customer/voucher.html",
        purchase=purchase,
        router=purchase.router
    )
