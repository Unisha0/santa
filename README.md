# Secret Santa (Django)

Everyone picks their name, types their email, and spins the reel. It stops on the person they give a gift to.

- Nobody gets themselves. Everyone is in one shuffled circle, so nobody is paired back with the person who got them either.
- Names are drawn once, the first time anyone spins (or when the host draws them). Only the host can see who got whom, on a separate page, after clicking to show it.
- The first email used with a name locks that name. Only that email can open it again, from any phone or browser.
- One email can claim only one name, and each person gets one spin.
- A browser stays on the person it picked. There is no way to switch person on the page.

## Run it

Needs Python 3.10 or newer.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate     # creates db.sqlite3 with the 10 names
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

Open http://localhost:8000. People on the same Wi-Fi can open http://<this computer's IP>:8000 once you add that IP to `DJANGO_ALLOWED_HOSTS`, for example `DJANGO_ALLOWED_HOSTS=localhost,192.168.1.20`.

## The host

The host signs in at http://localhost:8000/admin/ (the **I am the host** link on the front page). From there the host can:

- add, rename or remove people,
- **Clear email**, for someone who typed the wrong one, so they can claim their name again,
- **Show pairs**, to see who gives to whom (and **Draw the names now**, to prepare before anyone spins),
- **Draw names again for everyone**, after people are added or removed. Everyone gets a new person, including people who already spun.

To make another host login: `.venv/bin/python manage.py createsuperuser`.

## Change the names from the command line

The current group of 8 is set by `game/migrations/0007_final_eight.py`. To change them after that, use the Django shell:

```
.venv/bin/python manage.py shell -c "from game.models import Participant as P; P.objects.create(name='New Person')"
```

If anyone is added or removed after the draw, draw again (everyone gets a new person, including people who already spun):

```
.venv/bin/python manage.py redraw
```

If someone typed the wrong email, clear it so they can claim their name again:

```
.venv/bin/python manage.py shell -c "from game.models import Participant as P; P.objects.filter(name='Ashri Dahal').update(email='')"
```

## Put it online with Vercel

Vercel does not keep files between visits, so online the game uses a Postgres database instead of `db.sqlite3`.

1. Push this repository to GitHub.
2. In Vercel choose **Add New → Project**, import the repository and deploy, leaving the build settings as they are. The first deploy fails until steps 3 and 4 are done; that is expected.
3. In the project's **Storage** tab, add **Neon (Postgres)** on the free plan and connect it to the project. This sets `DATABASE_URL`.
4. In **Settings → Environment Variables**, add `DJANGO_SECRET_KEY` with a long random value. Make one with:
   `.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(50))"`
5. Add `DJANGO_HOST_USERNAME` and `DJANGO_HOST_PASSWORD` the same way: the host login to create.
6. In **Deployments**, redeploy the latest one.

The site sets up its own database when it starts: the tables, the names, and the host login (only
if it does not exist yet, so a password changed on the host page is kept). This is needed because
Vercel will not hand out the database's address, even to its own command-line tool. While
something is missing, every page says what it is.

The site works on its `.vercel.app` address. For your own domain, also set `DJANGO_ALLOWED_HOSTS` to `.vercel.app,yourdomain.com`.

Online, do redraws and email clearing on the host page (`/admin/`).

`.venv/bin/python manage.py test game` checks the rules of the game.
