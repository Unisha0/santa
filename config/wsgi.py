"""WSGI entry point, used by Vercel (it looks for a variable named app).

If the online setup is not finished, every page says what is missing instead of failing
with a bare server error. It names what is missing, never any setting's value.
"""
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')


def setup_page(problems):
    body = '<h1>Secret Santa is not set up yet</h1><ul>' + ''.join(
        f'<li>{p}</li>' for p in problems
    ) + '</ul><p>Fix these in Vercel, then redeploy.</p>'
    page = (
        '<!DOCTYPE html><meta charset="utf-8"><title>Setup needed</title>'
        '<body style="font-family:system-ui;max-width:640px;margin:40px auto;padding:0 16px">'
        + body
    ).encode()

    def app(environ, start_response):
        start_response('503 Service Unavailable', [('Content-Type', 'text/html; charset=utf-8')])
        return [page]

    return app


def short(e):
    from html import escape
    return escape(f'{type(e).__name__}: {e}'.splitlines()[0][:300])


try:
    from django.conf import settings
    from django.core.wsgi import get_wsgi_application

    application = get_wsgi_application()
    problems = list(settings.SETUP_PROBLEMS)
except Exception as e:  # noqa: BLE001 - shown on the page so the cause is visible
    print(f'Startup failed: {e!r}', file=sys.stderr)
    application = None
    problems = [f'The app could not start: {short(e)}']

_tables_ok = False


def tables_problem():
    """None once the database has the game's tables; otherwise what to do."""
    global _tables_ok
    if _tables_ok:
        return None
    from django.db import connection
    try:
        names = connection.introspection.table_names()
    except Exception as e:  # noqa: BLE001
        return f'Could not reach the database: {short(e)}'
    finally:
        connection.close()
    if 'game_participant' not in names:
        return 'The database is empty: run "manage.py migrate" against it (see README).'
    _tables_ok = True
    return None


def app(environ, start_response):
    if problems:
        return setup_page(problems)(environ, start_response)
    problem = tables_problem()
    if problem:
        return setup_page([problem])(environ, start_response)
    return application(environ, start_response)
