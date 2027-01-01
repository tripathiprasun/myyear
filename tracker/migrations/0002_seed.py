from django.db import migrations

def seed(apps, schema):
    A = apps.get_model("tracker", "Activity")
    for name in ["Workout","Studies","Skill Development","Reading","Personal Development"]:
        A.objects.create(name=name)

class Migration(migrations.Migration):
    dependencies = [("tracker", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
