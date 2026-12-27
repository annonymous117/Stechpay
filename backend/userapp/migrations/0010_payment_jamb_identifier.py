# Generated manually to backfill PaymentObligation identifiers before updating the unique constraint.

from django.db import migrations, models


def backfill_obligation_identifiers(apps, schema_editor):
    PaymentObligation = apps.get_model("userapp", "PaymentObligation")
    for obligation in PaymentObligation.objects.all().iterator():
        obligation.identifier_type = "matric"
        obligation.identifier_value = obligation.matric_number
        obligation.save(update_fields=["identifier_type", "identifier_value"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("userapp", "0009_department_live_subaccount_code_and_more"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="paymentobligation",
            name="unique_dues_obligation",
        ),
        migrations.AddField(
            model_name="payment",
            name="identifier_type",
            field=models.CharField(
                choices=[
                    ("matric", "Matric Number"),
                    ("jamb", "JAMB Registration Number"),
                ],
                default="matric",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="payment",
            name="jamb_number",
            field=models.CharField(blank=True, db_index=True, max_length=20),
        ),
        migrations.AlterField(
            model_name="payment",
            name="matric_number",
            field=models.CharField(blank=True, db_index=True, max_length=20),
        ),
        migrations.AddField(
            model_name="paymentobligation",
            name="identifier_type",
            field=models.CharField(default="matric", max_length=10),
        ),
        migrations.AddField(
            model_name="paymentobligation",
            name="identifier_value",
            field=models.CharField(default="", max_length=20),
        ),
        migrations.AlterField(
            model_name="paymentobligation",
            name="matric_number",
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.RunPython(backfill_obligation_identifiers, noop_reverse),
        migrations.AddConstraint(
            model_name="paymentobligation",
            constraint=models.UniqueConstraint(
                fields=(
                    "identifier_type",
                    "identifier_value",
                    "session_start",
                    "mode",
                    "fee_type",
                ),
                name="unique_dues_obligation",
            ),
        ),
    ]
