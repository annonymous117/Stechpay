# Generated manually to add Department.association_name and populate known defaults.

from django.db import migrations, models

DEFAULT_ASSOCIATIONS = {
    "STA": "National Association of Statistics Students of Nigeria (NASSON)",
    "MCB": "National Association of Microbiology Students",
    "CSC": "National Association of Computing Students (NACOS)",
    "MTH": "National Association of Mathematics Students",
    "PHY": "National Association of Physics Students",
    "ICH": "Industrial Chemistry Students' Association",
}


def backfill_association_names(apps, schema_editor):
    Department = apps.get_model("userapp", "Department")
    for code, assoc in DEFAULT_ASSOCIATIONS.items():
        Department.objects.filter(code=code, association_name="").update(association_name=assoc)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("userapp", "0010_payment_jamb_identifier"),
    ]

    operations = [
        migrations.AddField(
            model_name="department",
            name="association_name",
            field=models.CharField(
                blank=True,
                help_text="Student association name printed at the top of PDF receipts.",
                max_length=160,
            ),
        ),
        migrations.RunPython(backfill_association_names, noop_reverse),
    ]
