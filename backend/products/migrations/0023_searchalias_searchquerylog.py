from django.db import migrations, models


def create_default_search_aliases(apps, schema_editor):
    SearchAlias = apps.get_model("products", "SearchAlias")
    defaults = [
        ("The Act", "зе акт, зе акте, ze act, the act"),
        ("Hugo Boss", "босс, бос, хуго босс, хьюго босс, hugo boss"),
        ("Likato", "ликато, likato"),
        ("Max Factor", "макс фактор, max factor, максфактор"),
    ]
    for term, aliases in defaults:
        SearchAlias.objects.get_or_create(
            term=term,
            defaults={"aliases": aliases, "active": True},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0022_product_isonsale_alter_orderitem_barcode_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="SearchAlias",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("term", models.CharField(max_length=255, unique=True)),
                ("aliases", models.TextField(blank=True, help_text="Comma or line separated search variants")),
                ("active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Search alias",
                "verbose_name_plural": "Search aliases",
                "ordering": ("term",),
            },
        ),
        migrations.CreateModel(
            name="SearchQueryLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("query", models.CharField(max_length=255)),
                ("normalized_query", models.CharField(blank=True, max_length=255)),
                ("source", models.CharField(blank=True, max_length=20)),
                ("products_count", models.PositiveIntegerField(default=0)),
                ("categories_count", models.PositiveIntegerField(default=0)),
                ("brands_count", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Search query log",
                "verbose_name_plural": "Search query logs",
                "ordering": ("-created_at",),
            },
        ),
        migrations.RunPython(create_default_search_aliases, migrations.RunPython.noop),
    ]
