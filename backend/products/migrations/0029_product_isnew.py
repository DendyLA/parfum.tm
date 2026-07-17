from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0028_promotion_selected_products_page"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="isNew",
            field=models.BooleanField(
                default=False,
                help_text="Показывать товар в новинках",
                verbose_name="Новинка",
            ),
        ),
    ]
