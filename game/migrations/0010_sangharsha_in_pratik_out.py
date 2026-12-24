from django.db import migrations


def change(apps, schema_editor):
    Participant = apps.get_model('game', 'Participant')
    # Sangharsha plays instead of Pratik. The host then makes the pairs again on the host page.
    s, _ = Participant.objects.get_or_create(name='Sangharsha Khatri')
    Participant.objects.filter(pk=s.pk).update(active=True)
    if not (s.wish_1 or s.likes):
        Participant.objects.filter(pk=s.pk).update(wish_1='Anything', likes='Anything you think they will like')
    Participant.objects.filter(name='Pratik Bhatt').update(active=False, gives_to=None, spun_at=None)


class Migration(migrations.Migration):
    dependencies = [('game', '0009_pratik_in_satyam_out')]
    operations = [migrations.RunPython(change, migrations.RunPython.noop)]
