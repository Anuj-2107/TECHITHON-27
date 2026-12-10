"""Initialize the application schema before a production WSGI server starts."""
import os

from . import core
from .database import database_url
from .config import is_render_deployment,public_url_error


def main():
    if is_render_deployment() and not database_url():
        raise RuntimeError('DATABASE_URL is required on Render; refusing to initialize ephemeral SQLite.')
    if is_render_deployment():
        if public_url_error(): raise RuntimeError(public_url_error())
        key=os.getenv('SECRET_KEY','')
        if len(key)<32 or key.startswith('replace_'): raise RuntimeError('Set a strong SECRET_KEY in Render.')
    core.init()
    with core.connect() as connection:
        connection.execute('SELECT 1').fetchone()
        if is_render_deployment() and not connection.execute("SELECT 1 FROM users WHERE role='admin' AND active=1 AND email NOT LIKE '%.invalid' LIMIT 1").fetchone(): raise RuntimeError('No real active administrator. Migrate the database first or configure ADMIN_EMAIL and ADMIN_PASSWORD.')
    print('Database schema initialized and connection verified.')


if __name__ == '__main__':
    main()
