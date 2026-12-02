import sqlite3

connection = sqlite3.connect("wifi_pos.db")

result = connection.execute(
    "SELECT sql FROM sqlite_master WHERE type='table' AND name='purchases'"
).fetchone()

print(result[0] if result else "Purchases table not found.")

connection.close()