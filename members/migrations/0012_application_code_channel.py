import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("members", "0011_merge_volunteer_groups")]

    operations = [
        migrations.AddField(
            model_name="applicationaccesscode",
            name="channel",
            field=models.CharField(
                choices=[("office", "Church office"), ("email", "Email")],
                default="office", max_length=6,
            ),
        ),
        migrations.AlterField(
            model_name="applicationaccesscode",
            name="member",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="application_access_codes", to="members.member",
            ),
        ),
        migrations.AddConstraint(
            model_name="applicationaccesscode",
            constraint=models.UniqueConstraint(fields=("member", "channel"), name="one_application_code_per_channel"),
        ),
    ]
