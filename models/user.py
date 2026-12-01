
from datetime import datetime

from flask_login import UserMixin

from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )
    password_hash = db.Column(
        db.String(255),
        nullable=False
    )
    role = db.Column(
        db.String(20),
        nullable=False,
        default="customer"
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

    def get_id(self):
        return str(self.id)

    def is_admin(self):
        return self.role == "admin"

    def is_customer(self):
        return self.role == "customer"
