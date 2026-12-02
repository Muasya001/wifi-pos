
import secrets
from datetime import datetime

from extensions import db


class Router(db.Model):
    __tablename__ = "routers"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(100),
        nullable=False,
        unique=True
    )

    location = db.Column(
        db.String(150),
        nullable=True
    )

    description = db.Column(
        db.Text,
        nullable=True
    )

    portal_token = db.Column(
        db.String(64),
        nullable=False,
        unique=True,
        default=lambda: secrets.token_urlsafe(32)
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

    def __repr__(self):
        return f"<Router {self.name}>"
