from django.db import migrations, models
from slugify import slugify


def fill_promotion_slugs(apps, schema_editor):
    Promotion = apps.get_model("products", "Promotion")

    for promotion in Promotion.objects.all():
        if promotion.slug:
            continue

        title = ""
        translation = promotion.translations.first()
        if translation:
            title = getattr(translation, "title", "") or ""

        base_slug = slugify(title) or f"promotion-{promotion.id}"
        slug = base_slug
        counter = 1

        while Promotion.objects.filter(slug=slug).exclude(pk=promotion.pk).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        promotion.slug = slug
        promotion.save(update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0027_promotion_link_filters"),
    ]

    operations = [
        migrations.AddField(
            model_name="promotion",
            name="slug",
            field=models.SlugField(blank=True, null=True, unique=True, verbose_name="Slug"),
        ),
        migrations.AddField(
            model_name="promotion",
            name="link_type",
            field=models.CharField(
                choices=[
                    ("auto", "Auto"),
                    ("custom", "Custom URL"),
                    ("category", "Category/filter page"),
                    ("products", "Selected products page"),
                ],
                default="auto",
                max_length=20,
                verbose_name="Тип ссылки",
            ),
        ),
        migrations.AddField(
            model_name="promotion",
            name="products",
            field=models.ManyToManyField(
                blank=True,
                related_name="promotions",
                to="products.product",
                verbose_name="Товары акции",
            ),
        ),
        migrations.RunPython(fill_promotion_slugs, migrations.RunPython.noop),
    ]
