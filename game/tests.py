import random

from django.test import TestCase
from django.urls import reverse

from .draw import draw, make_cycle, put_back, remake, take_out
from .models import Participant


class CycleTests(TestCase):
    def test_nobody_gets_themselves_and_everyone_is_given_once(self):
        for seed in range(500):
            people = list(range(10))
            pairs = make_cycle(people, random.Random(seed))
            self.assertEqual(sorted(pairs), people)
            self.assertEqual(sorted(pairs.values()), people)
            self.assertTrue(all(g != r for g, r in pairs.items()))
            self.assertTrue(all(pairs[r] != g for g, r in pairs.items()))


class GameTests(TestCase):
    def join(self, name, email, client=None):
        client = client or self.client
        p = Participant.objects.get(name=name)
        return client.post(reverse('index'), {'name': p.pk, 'email': email})

    def test_seeded_names(self):
        self.assertEqual(sorted(Participant.objects.values_list('name', flat=True)), [
            'Anamika Sharma', 'Ashri Dahal', 'Manoj Khati Chhetri', 'Peshal Kumar Bastola', 'Pratik Bhatt',
            'Sangharsha Khatri', 'Satyam Chaudhary', 'Saurav Kandel', 'Unisha Chaulagain', 'Utsab Pathak',
        ])
        self.assertEqual(Participant.objects.filter(active=True).count(), 8)
        self.assertFalse(Participant.objects.get(name='Satyam Chaudhary').active)
        self.assertFalse(Participant.objects.get(name='Pratik Bhatt').active)
        self.assertEqual(Participant.objects.get(name='Sangharsha Khatri').wish_1, 'Anything')

    def test_one_spin_then_only_the_result(self):
        r = self.join('Manoj Khati Chhetri', 'Manoj@Example.com')
        self.assertRedirects(r, reverse('spin'))
        manoj = Participant.objects.get(name='Manoj Khati Chhetri')
        self.assertEqual(manoj.email, 'manoj@example.com')

        page = self.client.get(reverse('spin'))
        self.assertFalse(page.context['spun'])
        self.assertIsNone(page.context['target'])  # not on the page before the spin
        self.assertContains(page, 'id="spin"')

        first = self.client.post(reverse('spin')).json()['target']
        self.assertNotEqual(first, manoj.name)
        manoj.refresh_from_db()
        spun_at = manoj.spun_at
        self.assertIsNotNone(spun_at)

        page = self.client.get(reverse('spin'))
        self.assertTrue(page.context['spun'])
        self.assertEqual(page.context['target'], first)
        self.assertNotContains(page, 'id="spin"')

        # Spinning again changes nothing: same person, first spin time kept.
        self.assertEqual(self.client.post(reverse('spin')).json()['target'], first)
        manoj.refresh_from_db()
        self.assertEqual(manoj.spun_at, spun_at)
        self.assertEqual(Participant.objects.filter(active=True, gives_to__isnull=True).count(), 0)

    def test_redraw_gives_a_new_spin(self):
        self.join('Saurav Kandel', 'saurav@example.com')
        self.client.post(reverse('spin'))
        draw(force=True)
        self.assertFalse(self.client.get(reverse('spin')).context['spun'])

    def test_other_email_cannot_open_a_claimed_name(self):
        self.join('Ashri Dahal', 'ashri@example.com')
        other = self.client_class()
        r = self.join('Ashri Dahal', 'someone@example.com', other)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'already claimed')
        self.assertRedirects(other.get(reverse('spin')), reverse('index'))
        # Same email again, from another browser, works.
        self.assertRedirects(self.join('Ashri Dahal', 'ASHRI@example.com', other), reverse('spin'))

    def test_one_email_one_name(self):
        self.join('Ashri Dahal', 'ashri@example.com')
        other = self.client_class()
        r = self.join('Utsab Pathak', 'ASHRI@example.com', other)
        self.assertContains(r, 'already used for another name')
        self.assertEqual(Participant.objects.get(name='Utsab Pathak').email, '')

    def test_browser_stays_on_its_person(self):
        self.join('Ashri Dahal', 'ashri@example.com')
        self.assertRedirects(self.client.get(reverse('index')), reverse('spin'))
        # Posting the form again from the same browser does not switch person.
        self.join('Utsab Pathak', 'utsab@example.com')
        self.assertEqual(Participant.objects.get(name='Utsab Pathak').email, '')
        self.assertEqual(self.client.get(reverse('spin')).context['person'].name, 'Ashri Dahal')
        self.assertNotContains(self.client.get(reverse('spin')), 'Switch person')

    def test_everyone_receives_exactly_one_gift(self):
        draw()
        receivers = list(Participant.objects.filter(active=True).values_list('gives_to', flat=True))
        self.assertEqual(sorted(receivers), sorted(Participant.objects.filter(active=True).values_list('pk', flat=True)))

    def test_reel_leaves_out_people_already_taken(self):
        draw()
        a = Participant.objects.get(name='Ashri Dahal')
        Participant.objects.filter(pk=a.pk).update(spun_at='2026-12-24T10:00Z')
        taken = a.gives_to.name
        self.join('Utsab Pathak', 'utsab@example.com')
        data = self.client.post(reverse('spin')).json()
        self.assertNotIn(taken, data['names'])
        self.assertNotIn('Utsab Pathak', data['names'])
        self.assertIn(data['target'], data['names'])

    def test_wish_shows_only_after_the_spin(self):
        draw()
        manoj = Participant.objects.get(name='Manoj Khati Chhetri')
        Participant.objects.filter(pk=manoj.gives_to_id).update(
            wish_1='Football <script>alert(1)</script>', avoid='Socks', message='Thanks!')
        self.join('Manoj Khati Chhetri', 'manoj@example.com')
        before = self.client.get(reverse('spin'))
        self.assertNotContains(before, 'Football')
        data = self.client.post(reverse('spin')).json()
        self.assertIn('Football &lt;script&gt;', data['wish_html'])
        self.assertNotIn('<script>alert', data['wish_html'])
        self.assertIn('Socks', data['wish_html'])
        after = self.client.get(reverse('spin'))
        self.assertContains(after, 'Football &lt;script&gt;')
        self.assertContains(after, 'Thanks!')

    def test_no_wish_yet(self):
        draw()
        self.join('Ashri Dahal', 'ashri@example.com')
        self.assertIn('has not shared a wish yet', self.client.post(reverse('spin')).json()['wish_html'])

    def test_spin_needs_a_name(self):
        self.assertRedirects(self.client.get(reverse('spin')), reverse('index'))

    def test_draw_happens_once_unless_forced(self):
        self.assertTrue(draw())
        pairs = dict(Participant.objects.values_list('pk', 'gives_to'))
        self.assertFalse(draw())
        self.assertEqual(dict(Participant.objects.values_list('pk', 'gives_to')), pairs)
        self.assertTrue(draw(force=True))
        self.assertEqual(Participant.objects.filter(active=True, gives_to__isnull=True).count(), 0)

    def test_person_added_after_draw_is_told(self):
        draw()
        late = Participant.objects.create(name='Late Person')
        self.join('Late Person', 'late@example.com')
        r = self.client.get(reverse('spin'))
        self.assertContains(r, 'draw the names again')
        self.assertEqual(self.client.post(reverse('spin')).status_code, 409)
        draw(force=True)
        late.refresh_from_db()
        self.assertIsNotNone(late.gives_to)



class TakeOutTests(TestCase):
    def assert_one_circle(self):
        people = {p.pk: p.gives_to_id for p in Participant.objects.filter(active=True)}
        self.assertTrue(people)
        start = next(iter(people))
        seen, cur = set(), start
        while cur not in seen:
            seen.add(cur)
            cur = people[cur]
        self.assertEqual(seen, set(people))  # one circle through everyone, nobody left out
        self.assertFalse(Participant.objects.filter(active=False, gives_to__isnull=False).exists())

    def test_take_out_only_changes_their_santa(self):
        draw()
        out = Participant.objects.get(name='Sangharsha Khatri')
        santa = Participant.objects.get(gives_to=out)
        before = dict(Participant.objects.values_list('pk', 'gives_to'))
        Participant.objects.filter(pk=santa.pk).update(spun_at='2026-12-24T10:00Z')
        self.assertTrue(take_out(out))
        after = dict(Participant.objects.values_list('pk', 'gives_to'))
        changed = {pk for pk in before if before[pk] != after[pk]}
        self.assertEqual(changed, {out.pk, santa.pk})
        self.assertEqual(after[santa.pk], before[out.pk])
        self.assertIsNone(Participant.objects.get(pk=santa.pk).spun_at)  # their person changed
        self.assert_one_circle()

    def test_taken_out_person_is_hidden_everywhere(self):
        draw()
        out = Participant.objects.get(name='Sangharsha Khatri')
        take_out(out)
        self.assertNotContains(self.client.get(reverse('index')), 'Sangharsha Khatri')
        self.client.post(reverse('index'), {'name': out.pk, 'email': 's@example.com'})
        self.assertEqual(Participant.objects.get(pk=out.pk).email, '')
        p = Participant.objects.get(name='Ashri Dahal')
        self.client.post(reverse('index'), {'name': p.pk, 'email': 'a@example.com'})
        data = self.client.post(reverse('spin')).json()
        self.assertNotIn('Sangharsha Khatri', data['names'])
        self.assertNotEqual(data['target'], 'Sangharsha Khatri')

    def test_put_back_joins_the_circle(self):
        draw()
        out = Participant.objects.get(name='Sangharsha Khatri')
        take_out(out)
        Participant.objects.filter(active=True).exclude(name='Ashri Dahal').update(spun_at='2026-12-24T10:00Z')
        self.assertFalse(put_back(out))  # slotted after the one santa who has not spun
        self.assertEqual(Participant.objects.get(gives_to=out).name, 'Ashri Dahal')
        self.assert_one_circle()

    def test_take_out_before_any_draw(self):
        take_out(Participant.objects.get(name='Sangharsha Khatri'))
        draw()
        self.assert_one_circle()
        self.assertEqual(Participant.objects.filter(gives_to__isnull=False).count(), 7)


class PairsPageTests(TestCase):
    url = '/admin/game/participant/pairs/'

    def setUp(self):
        from django.contrib.auth.models import User
        self.host = User.objects.create_superuser('host@example.com', 'host@example.com', 'pw')

    def test_needs_the_host(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertEqual(self.client.post(self.url, {'show': '1'}).status_code, 302)

    def test_draw_now_then_show_only_after_click(self):
        self.client.force_login(self.host)
        r = self.client.get(self.url)
        self.assertContains(r, 'Draw the names now')
        self.client.post(self.url, {'draw_now': '1'})
        self.assertFalse(Participant.objects.filter(active=True, gives_to__isnull=True).exists())
        hidden = self.client.get(self.url)
        self.assertContains(hidden, 'Show the pairs')
        self.assertNotContains(hidden, '<strong>Ashri Dahal</strong>')
        shown = self.client.post(self.url, {'show': '1'})
        for p in Participant.objects.filter(active=True):
            self.assertContains(shown, f'<strong>{p.gives_to.name}</strong>')
        # Drawing "now" again does not change anything.
        before = dict(Participant.objects.values_list('pk', 'gives_to'))
        self.client.post(self.url, {'draw_now': '1'})
        self.assertEqual(dict(Participant.objects.values_list('pk', 'gives_to')), before)

    def test_link_on_the_list(self):
        self.client.force_login(self.host)
        self.assertContains(self.client.get('/admin/game/participant/'), 'Show pairs')


class RemakeTests(TestCase):
    def setUp(self):
        draw()
        self.p = {p.name: p for p in Participant.objects.all()}

    def check_valid(self):
        act = {p.pk: p.gives_to_id for p in Participant.objects.filter(active=True)}
        self.assertTrue(all(act.values()))
        self.assertEqual(sorted(act.values()), sorted(act))  # everyone receives exactly once
        self.assertFalse(any(g == r for g, r in act.items()))
        self.assertFalse(Participant.objects.filter(active=False, gives_to__isnull=False).exists())
        return act

    def test_keeps_spun_and_fixed_pair(self):
        ashri = Participant.objects.get(name='Ashri Dahal')
        kept = ashri.gives_to_id
        Participant.objects.filter(pk=ashri.pk).update(spun_at='2026-12-24T10:00Z')
        unisha, peshal = self.p['Unisha Chaulagain'], self.p['Peshal Kumar Bastola']
        if kept == peshal.pk:  # make the test about keeping, not a clash
            Participant.objects.filter(pk=ashri.pk).update(spun_at=None)
            kept = None
        respin = remake({unisha: peshal})
        act = self.check_valid()
        self.assertEqual(act[unisha.pk], peshal.pk)
        if kept:
            self.assertEqual(act[ashri.pk], kept)
            self.assertEqual(respin, [])

    def test_clash_with_fixed_pair_gives_a_new_spin(self):
        peshal = self.p['Peshal Kumar Bastola']
        santa = Participant.objects.get(gives_to=peshal)
        unisha = self.p['Unisha Chaulagain']
        if santa.pk == unisha.pk:
            return  # already the fixed pair; nothing clashes
        Participant.objects.filter(pk=santa.pk).update(spun_at='2026-12-24T10:00Z')
        respin = remake({unisha: peshal})
        self.assertEqual(respin, [santa.name])
        self.assertIsNone(Participant.objects.get(pk=santa.pk).spun_at)
        self.check_valid()

    def test_spinners_of_a_removed_person_get_a_new_spin(self):
        out = self.p['Sangharsha Khatri']
        santa = Participant.objects.get(gives_to=out)
        Participant.objects.filter(pk=santa.pk).update(spun_at='2026-12-24T10:00Z')
        Participant.objects.filter(pk=out.pk).update(active=False)
        respin = remake({})
        self.assertIn(santa.name, respin)
        self.check_valid()

    def test_many_runs_stay_valid(self):
        unisha, peshal = self.p['Unisha Chaulagain'], self.p['Peshal Kumar Bastola']
        for _ in range(50):
            remake({unisha: peshal}, keep_spun=False)
            self.assertEqual(self.check_valid()[unisha.pk], peshal.pk)

    def test_bad_fixed_pairs(self):
        u = self.p['Unisha Chaulagain']
        with self.assertRaises(ValueError):
            remake({u: u})

    def test_through_the_host_form(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_superuser('h@example.com', 'h@example.com', 'pw'))
        u, pe = self.p['Unisha Chaulagain'], self.p['Peshal Kumar Bastola']
        r = self.client.post('/admin/game/participant/pairs/', {
            'remake': '1', 'keep_spun': 'on', 'fixed_giver': u.pk, 'fixed_receiver': pe.pk}, follow=True)
        self.assertContains(r, 'Pairs made again')
        self.assertEqual(self.check_valid()[u.pk], pe.pk)
