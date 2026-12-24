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

# Any number, the same everywhere: only one copy of the site sets up the database at a time.
MIGRATE_LOCK = 4242


def prepare_database():
    """Online, set up the database the first time each copy of the site starts.

    Vercel will not hand out the database's address, so it cannot be set up from a computer:
    the site does it itself. Runs the migrations (tables, names, Satyam out) and creates the
    host login from DJANGO_HOST_USERNAME and DJANGO_HOST_PASSWORD if it does not exist yet.
    """
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection

    with connection.cursor() as c:
        c.execute('SELECT pg_advisory_lock(%s)', [MIGRATE_LOCK])
    try:
        call_command('migrate', interactive=False, verbosity=0)
        username = os.environ.get('DJANGO_HOST_USERNAME', '').strip()
        password = os.environ.get('DJANGO_HOST_PASSWORD', '')
        User = get_user_model()
        if username and password and not User.objects.filter(username=username).exists():
            # Only creates it; a password changed later on the host page is kept.
            User.objects.create_superuser(username=username, email=username if '@' in username else '',
                                          password=password)
    finally:
        with connection.cursor() as c:
            c.execute('SELECT pg_advisory_unlock(%s)', [MIGRATE_LOCK])


def tables_problem():
    """None once the database is ready; otherwise what is wrong."""
    global _tables_ok
    if _tables_ok:
        return None
    from django.db import connection
    try:
        if connection.vendor == 'postgresql':
            prepare_database()
        names = connection.introspection.table_names()
    except Exception as e:  # noqa: BLE001
        print(f'Database setup failed: {e!r}', file=sys.stderr)
        return f'Could not set up the database: {short(e)}'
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
