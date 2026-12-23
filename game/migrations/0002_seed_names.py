from django.db import migrations

NAMES = [
    'Peshal Bastola',
    'Satyam Thakur',
    'Manoj Khati Chhetri',
    'Sangharsha Khatri',
    'Ashri Dahal',
    'Unisha Chaulagain',
    'Utsab Pathak',
    'Saurav Kandel',
    'Sapana Bhatta',
    'Anamika Sharma',
]


def add_names(apps, schema_editor):
    Participant = apps.get_model('game', 'Participant')
    for name in NAMES:
        Participant.objects.get_or_create(name=name)


def remove_names(apps, schema_editor):
    apps.get_model('game', 'Participant').objects.filter(name__in=NAMES).delete()


class Migration(migrations.Migration):
    dependencies = [('game', '0001_participant')]
    operations = [migrations.RunPython(add_names, remove_names)]
