
from datetime import datetime

from extensions import db


class Package(db.Model):
    __tablename__ = "packages"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(100),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=True
    )

    price = db.Column(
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

    router_id = db.Column(
        db.Integer,
        db.ForeignKey("routers.id"),
        nullable=True,
        index=True
    )

    router = db.relationship(
        "Router",
        backref=db.backref("packages", lazy=True)
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    created_at = db.Column(
        db.String(30),
        nullable=False,
        default=lambda: datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    )
