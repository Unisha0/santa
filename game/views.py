from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone

from .draw import draw
from .forms import JoinForm
from .models import Participant

SESSION_KEY = 'participant_id'


def index(request):
    if request.session.get(SESSION_KEY):
        return redirect('spin')
    form = JoinForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        person = form.cleaned_data['name']
        email = form.cleaned_data['email'].strip().lower()
        with transaction.atomic():
            # One email, one name: an email already used for someone else cannot claim this one.
            used_elsewhere = Participant.objects.filter(email=email).exclude(pk=person.pk).exists()
            if not used_elsewhere:
                # Claim the name if nobody has yet; otherwise the email must match.
                Participant.objects.filter(pk=person.pk, email='').update(email=email)
            person.refresh_from_db()
        if used_elsewhere:
            form.add_error('email', 'This email is already used for another name.')
        elif person.email == email:
            request.session.cycle_key()
            request.session[SESSION_KEY] = person.pk
            return redirect('spin')
        else:
            form.add_error('email', 'This name was already claimed with a different email.')
    return render(request, 'game/index.html', {'form': form})


def current_person(request):
    return Participant.objects.filter(pk=request.session.get(SESSION_KEY)).first()


def still_open(person):
    """Names the reel shows: everyone not yet taken by a santa who spun, and never yourself.

    Each person already has exactly one santa from the draw; this only keeps the reel honest
    by not showing people who have been taken.
    """
    taken = Participant.objects.filter(spun_at__isnull=False).exclude(pk=person.pk).values('gives_to')
    return list(
        Participant.objects.filter(active=True).exclude(pk=person.pk).exclude(pk__in=taken)
        .values_list('name', flat=True)
    )


def spin(request):
    """GET shows the reel, or the result if they already spun. POST is the one spin."""
    person = current_person(request)
    if person is None:
        request.session.flush()
        return redirect('index')
    error = None
    try:
        draw()
    except ValueError as e:
        error = str(e)
    person.refresh_from_db()
    if not person.active:
        error = 'You are taken out of Secret Santa for now. Ask the host if this is a mistake.'
    elif not error and person.gives_to is None:
        error = 'You were added after the names were drawn. Ask the host to draw the names again.'

    if request.method == 'POST':
        if error:
            return JsonResponse({'error': error}, status=409)
        # Only the first spin is recorded; a second one (two tabs, double click) gets the same answer.
        Participant.objects.filter(pk=person.pk, spun_at__isnull=True).update(spun_at=timezone.now())
        return JsonResponse({
            'target': person.gives_to.name,
            'names': still_open(person),
            # Rendered (and escaped) by the template, so the page can drop it straight in.
            'wish_html': render_to_string('game/wish_card.html', {'who': person.gives_to}),
        })

    return render(request, 'game/spin.html', {
        'person': person,
        'spun': person.spun_at is not None,
        'target': person.gives_to.name if person.spun_at and person.gives_to else None,
        'receiver': person.gives_to if person.spun_at else None,
        'error': error,
    })
