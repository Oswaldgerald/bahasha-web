from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0006_member_baptism_date_member_birthplace_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="member",
            name="marital_status",
            field=models.CharField(
                blank=True,
                null=True,
                max_length=20,
                choices=[
                    ("SINGLE", "Not Married"),
                    ("MARRIED", "Married"),
                    ("SEPARATED", "Separated"),
                    ("DIVORCED", "Divorced"),
                    ("WIDOWED", "Widowed"),
                ],
            ),
        ),
    ]
