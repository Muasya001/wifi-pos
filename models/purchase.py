
import secrets
from datetime import datetime

from sqlalchemy import event

from extensions import db


def generate_voucher_code():
    """Generate a readable, random WiFi voucher code."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "".join(secrets.choice(alphabet) for _ in range(10))
    return f"WIFI-{code}"


class Purchase(db.Model):
    __tablename__ = "purchases"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    guest_id = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )

    package_id = db.Column(
        db.Integer,
        db.ForeignKey("packages.id"),
        nullable=False
    )

    router_id = db.Column(
        db.Integer,
        db.ForeignKey("routers.id"),
        nullable=True,
        index=True
    )

    package_name = db.Column(
        db.String(100),
        nullable=False
    )

    amount = db.Column(
        db.Float,
        nullable=False
    )

    duration_value = db.Column(
        db.Integer,
        nullable=False
    )

    duration_unit = db.Column(
        db.String(20),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )

    payment_reference = db.Column(
        db.String(100),
        nullable=True
    )

    voucher_code = db.Column(
        db.String(100),
        unique=True,
        nullable=True
    )

    activated_at = db.Column(
        db.String(30),
        nullable=True
    )

    expires_at = db.Column(
        db.String(30),
        nullable=True
    )

    created_at = db.Column(
        db.String(30),
        nullable=False,
        default=lambda: datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    )

    package = db.relationship(
        "Package",
        backref=db.backref("purchases", lazy=True)
    )

    router = db.relationship(
        "Router",
        backref=db.backref("purchases", lazy=True)
    )


@event.listens_for(Purchase, "before_insert")
def create_voucher_before_insert(mapper, connection, purchase):
    """Generate a voucher if a purchase is inserted as paid."""
    if purchase.status == "paid" and not purchase.voucher_code:
        purchase.voucher_code = generate_voucher_code()


@event.listens_for(Purchase, "before_update")
def create_voucher_after_payment(mapper, connection, purchase):
    """Generate a voucher when a pending purchase becomes paid."""
    if purchase.status == "paid" and not purchase.voucher_code:
        purchase.voucher_code = generate_voucher_code()
