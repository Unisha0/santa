import random

from django.db import transaction

from .models import Participant


def make_cycle(people, rng=random):
    """Shuffle everyone into one circle; each person gives to the next.

    Nobody gets themselves, and with 3 or more people nobody is paired back
    with the person who got them.
    """
    order = list(people)
    rng.shuffle(order)
    return {order[i]: order[(i + 1) % len(order)] for i in range(len(order))}


def draw(force=False):
    """Draw names once. Returns False if a draw already exists and force is off.

    A redraw (force) gives everyone a new person and a new spin, including people who already spun.
    """
    with transaction.atomic():
        # Lock the rows (Postgres) so two first spins at once cannot both draw.
        people = list(Participant.objects.select_for_update().filter(active=True))
        if not force and any(p.gives_to_id for p in people):
            return False
        if len(people) < 3:
            raise ValueError('Secret Santa needs at least 3 people.')
        # Clear first: gives_to is one-to-one, so old pairs would clash with new ones.
        Participant.objects.update(gives_to=None, spun_at=None)
        for giver, receiver in make_cycle(people).items():
            giver.gives_to = receiver
            giver.save(update_fields=['gives_to'])
        return True


def take_out(person):
    """Take one person out of the circle for now, without a full redraw.

    Their santa now gives to the person they were giving to; everyone else keeps their person.
    Returns True if that santa had already spun (they get a new spin, since their person changed).
    """
    with transaction.atomic():
        person = Participant.objects.select_for_update().get(pk=person.pk)
        if not person.active:
            return False
        if person.gives_to_id and Participant.objects.filter(active=True).count() <= 3:
            raise ValueError('Secret Santa needs at least 3 people.')
        santa = Participant.objects.filter(gives_to=person).first()
        target_id = person.gives_to_id
        Participant.objects.filter(pk=person.pk).update(active=False, gives_to=None, spun_at=None)
        santa_had_spun = False
        if santa:
            santa_had_spun = santa.spun_at is not None
            Participant.objects.filter(pk=santa.pk).update(gives_to=target_id, spun_at=None)
        return santa_had_spun


def put_back(person, rng=random):
    """Bring a person back into the circle, without a full redraw.

    They are slotted in after one santa (one who has not spun, if any): that santa now gives to
    them, and they give to that santa's old person. Returns True if the chosen santa had spun.
    """
    with transaction.atomic():
        person = Participant.objects.select_for_update().get(pk=person.pk)
        if person.active:
            return False
        Participant.objects.filter(pk=person.pk).update(active=True, gives_to=None, spun_at=None)
        drawn = list(Participant.objects.filter(active=True, gives_to__isnull=False))
        if not drawn:
            return False  # no draw yet; they will be in it
        not_spun = [p for p in drawn if p.spun_at is None]
        santa = rng.choice(not_spun or drawn)
        old_target = santa.gives_to_id
        Participant.objects.filter(pk=santa.pk).update(gives_to=None)
        Participant.objects.filter(pk=person.pk).update(gives_to=old_target)
        Participant.objects.filter(pk=santa.pk).update(gives_to=person.pk, spun_at=None)
        return santa.spun_at is not None
