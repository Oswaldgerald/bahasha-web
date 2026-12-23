from django.db import migrations


def merge_volunteer_groups(apps, schema_editor):
    """Keep each member's volunteer choices as church groups."""
    member_model = apps.get_model("members", "Member")
    for member in member_model.objects.filter(volunteer_groups__isnull=False).distinct():
        member.church_groups.add(*member.volunteer_groups.all())


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0010_member_volunteer_groups"),
    ]

    operations = [
        migrations.RunPython(merge_volunteer_groups, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="member",
            name="volunteer_groups",
        ),
    ]
