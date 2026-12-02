import sqlite3

DATABASE = "wifi_pos.db"

connection = sqlite3.connect(DATABASE)

try:
    connection.execute("PRAGMA foreign_keys = OFF")

    # Preserve existing indexes and triggers.
    indexes = connection.execute("""
        SELECT sql FROM sqlite_master
        WHERE type = 'index'
        AND tbl_name = 'purchases'
        AND sql IS NOT NULL
    """).fetchall()

    triggers = connection.execute("""
        SELECT sql FROM sqlite_master
        WHERE type = 'trigger'
        AND tbl_name = 'purchases'
        AND sql IS NOT NULL
    """).fetchall()

    old_count = connection.execute(
        "SELECT COUNT(*) FROM purchases"
    ).fetchone()[0]

    connection.execute("BEGIN")

    connection.execute("""
        CREATE TABLE purchases_new (
            id INTEGER NOT NULL,
            user_id INTEGER,
            package_id INTEGER NOT NULL,
            package_name VARCHAR(100) NOT NULL,
            amount FLOAT NOT NULL,
            duration_value INTEGER NOT NULL,
            duration_unit VARCHAR(20) NOT NULL,
            status VARCHAR(20) NOT NULL,
            payment_reference VARCHAR(100),
            voucher_code VARCHAR(100),
            created_at VARCHAR(30) NOT NULL,
            guest_id VARCHAR(100),
            activated_at VARCHAR(30),
            expires_at VARCHAR(30),
            PRIMARY KEY (id),
            FOREIGN KEY(user_id) REFERENCES users (id),
            FOREIGN KEY(package_id) REFERENCES packages (id),
            UNIQUE (voucher_code)
        )
    """)

    connection.execute("""
        INSERT INTO purchases_new (
            id, user_id, package_id, package_name,
            amount, duration_value, duration_unit,
            status, payment_reference, voucher_code,
            created_at, guest_id, activated_at, expires_at
        )
        SELECT
            id, user_id, package_id, package_name,
            amount, duration_value, duration_unit,
            status, payment_reference, voucher_code,
            created_at, guest_id, activated_at, expires_at
        FROM purchases
    """)

    connection.execute("DROP TABLE purchases")
    connection.execute(
        "ALTER TABLE purchases_new RENAME TO purchases"
    )

    for (sql,) in indexes + triggers:
        connection.execute(sql)

    connection.commit()

    new_count = connection.execute(
        "SELECT COUNT(*) FROM purchases"
    ).fetchone()[0]

    user_id_column = [
        column for column in connection.execute(
            "PRAGMA table_info(purchases)"
        ).fetchall()
        if column[1] == "user_id"
    ][0]

    print("Previous purchase records:", old_count)
    print("Current purchase records:", new_count)
    print("user_id allows NULL:", user_id_column[3] == 0)
    print("Database migration completed.")

except Exception:
    connection.rollback()
    print("Migration failed. Changes were rolled back.")
    raise

finally:
    connection.close()