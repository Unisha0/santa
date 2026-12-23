from django.db import migrations


def add(apps, schema_editor):
    apps.get_model('game', 'Participant').objects.get_or_create(name='Pratik Bhatt')


def remove(apps, schema_editor):
    apps.get_model('game', 'Participant').objects.filter(name='Pratik Bhatt').delete()


class Migration(migrations.Migration):
    dependencies = [('game', '0003_spun_at')]
    operations = [migrations.RunPython(add, remove)]
