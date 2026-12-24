from django.db import migrations


def change(apps, schema_editor):
    Participant = apps.get_model('game', 'Participant')
    # Pratik plays instead of Satyam. Nobody else's pair is touched here: the host makes the
    # pairs again on the host page, so Pratik gets a santa and a person.
    pratik, _ = Participant.objects.get_or_create(name='Pratik Bhatt')
    if not (pratik.wish_1 or pratik.likes):
        Participant.objects.filter(pk=pratik.pk).update(wish_1='Anything', likes='Anything you think he will like')
    Participant.objects.filter(name='Satyam Chaudhary').update(active=False, gives_to=None, spun_at=None)


class Migration(migrations.Migration):
    dependencies = [('game', '0008_wishes')]
    operations = [migrations.RunPython(change, migrations.RunPython.noop)]
