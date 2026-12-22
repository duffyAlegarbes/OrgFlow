from django.db import migrations


def create_group(apps, schema_editor):
    apps.get_model("auth", "Group").objects.get_or_create(name="University Administration")


class Migration(migrations.Migration):
    dependencies = [("organizations", "0007_organization_follow")]
    operations = [migrations.RunPython(create_group, migrations.RunPython.noop)]
