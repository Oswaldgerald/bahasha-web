import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("members", "0007_alter_member_marital_status")]

    operations = [
        migrations.CreateModel(
            name="ApplicationAccessCode",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("digest", models.CharField(max_length=64)),
                ("expires_at", models.DateTimeField()),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("used_at", models.DateTimeField(null=True)),
                ("member", models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE, related_name="application_access_code", to="members.member",
                )),
            ],
        ),
    ]
