from django.db import migrations

# The group, as of 2026-12-24. Everyone else is removed.
PEOPLE = [
    'Ashri Dahal',
    'Manoj Khati Chhetri',
    'Satyam Chaudhary',
    'Peshal Kumar Bastola',
    'Saurav Kandel',
    'Anamika Sharma',
    'Utsab Pathak',
    'Unisha Chaulagain',
]
RENAMED = {'Peshal Bastola': 'Peshal Kumar Bastola', 'Satyam Thakur': 'Satyam Chaudhary'}


def set_group(apps, schema_editor):
    Participant = apps.get_model('game', 'Participant')
    for old, new in RENAMED.items():
        if not Participant.objects.filter(name=new).exists():
            Participant.objects.filter(name=old).update(name=new)
    for name in PEOPLE:
        Participant.objects.get_or_create(name=name)
    Participant.objects.exclude(name__in=PEOPLE).delete()
    # A new group needs a new draw: clear any old pairs and spins, everyone plays.
    Participant.objects.update(gives_to=None, spun_at=None, active=True)


class Migration(migrations.Migration):
    dependencies = [('game', '0006_satyam_out_for_now')]
    operations = [migrations.RunPython(set_group, migrations.RunPython.noop)]
