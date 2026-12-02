
import secrets
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "wifi_pos.db"


def get_columns(connection, table_name):
    return {
        row[1]
        for row in connection.execute(
            f"PRAGMA table_info({table_name})"
        ).fetchall()
    }


def migrate():
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    connection = sqlite3.connect(DATABASE_PATH)
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        connection.execute("BEGIN IMMEDIATE")

        required_tables = {
            "routers",
            "packages",
            "purchases"
        }

        existing_tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

        missing_tables = required_tables - existing_tables

        if missing_tables:
            raise RuntimeError(
                f"Missing database tables: {missing_tables}"
            )

        # Add a secure portal identifier to every router.
        router_columns = get_columns(connection, "routers")

        if "portal_token" not in router_columns:
            connection.execute(
                """
                ALTER TABLE routers
                ADD COLUMN portal_token VARCHAR(64)
                """
            )
            print("Added routers.portal_token")

        # Link packages to routers.
        package_columns = get_columns(connection, "packages")

        if "router_id" not in package_columns:
            connection.execute(
                """
                ALTER TABLE packages
                ADD COLUMN router_id INTEGER
                REFERENCES routers(id)
                """
            )
            print("Added packages.router_id")

        # Link purchases to routers.
        purchase_columns = get_columns(connection, "purchases")

        if "router_id" not in purchase_columns:
            connection.execute(
                """
                ALTER TABLE purchases
                ADD COLUMN router_id INTEGER
                REFERENCES routers(id)
                """
            )
            print("Added purchases.router_id")

        # Give every existing router a unique portal token.
        routers = connection.execute(
            """
            SELECT id
            FROM routers
            WHERE portal_token IS NULL
               OR portal_token = ''
            """
        ).fetchall()

        for router in routers:
            token = secrets.token_urlsafe(32)

            connection.execute(
                """
                UPDATE routers
                SET portal_token = ?
                WHERE id = ?
                """,
                (token, router[0])
            )

        # Add indexes for efficient router filtering.
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            ix_packages_router_id
            ON packages(router_id)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            ix_purchases_router_id
            ON purchases(router_id)
            """
        )

        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            ix_routers_portal_token
            ON routers(portal_token)
            """
        )

        connection.commit()

        print("\nMigration completed successfully.")

        for table in ("routers", "packages", "purchases"):
            print(f"\n{table.upper()} columns:")
            print(sorted(get_columns(connection, table)))

        router_count = connection.execute(
            "SELECT COUNT(*) FROM routers"
        ).fetchone()[0]

        package_count = connection.execute(
            "SELECT COUNT(*) FROM packages"
        ).fetchone()[0]

        purchase_count = connection.execute(
            "SELECT COUNT(*) FROM purchases"
        ).fetchone()[0]

        print("\nExisting records preserved:")
        print(f"Routers: {router_count}")
        print(f"Packages: {package_count}")
        print(f"Purchases: {purchase_count}")

        print(
            "\nExisting packages and purchases remain "
            "unassigned until you assign them."
        )

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    migrate()
