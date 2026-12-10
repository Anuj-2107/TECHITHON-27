"""Run after configuring SMTP and/or WhatsApp. Manual delivery worker, no background promises."""
from backend.core import connect, init
from backend.upgrade import deliver_one
init()
with connect() as c:
    rows = c.execute("SELECT d.id,d.channel,u.email,u.phone,u.email_opt,u.wa_opt,a.title,a.message FROM delivery d JOIN users u ON u.id=d.user_id JOIN announcements a ON a.id=d.announcement_id WHERE d.status IN ('pending','not configured','failed')").fetchall()
for row in rows:
    try:
        if not (row['email_opt'] if row['channel'] == 'email' else row['wa_opt']):
            status = 'opted out'
        else:
            status = deliver_one(row)
    except Exception:
        status = 'failed'
    with connect() as c:
        c.execute('UPDATE delivery SET status=? WHERE id=?', (status, row['id']))
    print(row['id'], row['channel'], status)
