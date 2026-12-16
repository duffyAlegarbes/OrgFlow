from django.db import migrations

SSO_GROUP = "Student Success Office"


def create_sso_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("auth", "User")
    group, _ = Group.objects.get_or_create(name=SSO_GROUP)
    # Previously the SSO role was "is_staff"; carry those users over.
    for user in User.objects.filter(is_staff=True, is_superuser=False):
        user.groups.add(group)


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0003_alter_organization_logo"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(create_sso_group, migrations.RunPython.noop)]
