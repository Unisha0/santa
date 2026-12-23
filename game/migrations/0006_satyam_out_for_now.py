from django.db import migrations


def take_out(apps, schema_editor):
    # Satyam is out for now; the host can put him back with "Put back in".
    apps.get_model('game', 'Participant').objects.filter(name='Satyam Thakur').update(active=False)


class Migration(migrations.Migration):
    dependencies = [('game', '0005_active')]
    operations = [migrations.RunPython(take_out, migrations.RunPython.noop)]
