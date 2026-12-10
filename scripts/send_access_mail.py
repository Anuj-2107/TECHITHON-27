"""Retire historical queued links: raw reset secrets must never be replayed."""
from backend.core import init, connect
init()
with connect() as c:
    count=c.execute("UPDATE access_mail SET message='',status='cancelled' WHERE status='pending'").rowcount
print(f"Retired {count} old queued messages. Request a fresh reset or invitation from the website.")
