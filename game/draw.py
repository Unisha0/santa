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


def remake(fixed=None, keep_spun=True, rng=random, tries=2000):
    """Make the pairs again for everyone playing.

    fixed: {giver: receiver} pairs the host wants. With keep_spun, people who already spun keep
    their person, unless that clashes with a fixed pair or their person is no longer playing;
    those people get a new spin. Everyone else gets a new random person, nobody gets themselves,
    and two people are not paired with each other when it can be avoided.
    Returns the names of people who had spun and now get a new spin.
    """
    fixed = {g.pk: r.pk for g, r in (fixed or {}).items()}
    with transaction.atomic():
        people = list(Participant.objects.select_for_update().filter(active=True))
        ids = {p.pk for p in people}
        if len(people) < 3:
            raise ValueError('Secret Santa needs at least 3 people.')
        for g, r in fixed.items():
            if g not in ids or r not in ids:
                raise ValueError('A fixed pair names someone who is not playing.')
            if g == r:
                raise ValueError('Nobody can give to themselves.')
        if len(set(fixed.values())) != len(fixed):
            raise ValueError('Two fixed pairs give to the same person.')

        keep = dict(fixed)
        if keep_spun:
            for p in people:
                if (p.spun_at and p.gives_to_id in ids and p.pk not in keep
                        and p.gives_to_id not in keep.values()):
                    keep[p.pk] = p.gives_to_id
        givers = [p.pk for p in people if p.pk not in keep]
        receivers = [pk for pk in ids if pk not in set(keep.values())]

        best = None
        for _ in range(tries):
            rng.shuffle(receivers)
            pairs = dict(zip(givers, receivers))
            if any(g == r for g, r in pairs.items()):
                continue
            pairs.update(keep)
            mutual = sum(pairs.get(r) == g for g, r in pairs.items())
            if best is None or mutual < best[0]:
                best = (mutual, pairs)
            if mutual == 0:
                break
        if best is None:
            raise ValueError('These fixed pairs leave no way to pair everyone. Change them and try again.')
        pairs = best[1]

        respin = [p for p in people if p.spun_at and pairs[p.pk] != p.gives_to_id]
        Participant.objects.update(gives_to=None)
        for p in people:
            Participant.objects.filter(pk=p.pk).update(gives_to=pairs[p.pk])
        Participant.objects.filter(pk__in=[p.pk for p in respin]).update(spun_at=None)
        Participant.objects.filter(active=False).update(spun_at=None)
        return [p.name for p in respin]
