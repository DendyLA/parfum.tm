import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0026_rename_products_mob_is_acti_8f247e_idx_products_mo_is_acti_69f4c2_idx_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="promotion",
            name="custom_url",
            field=models.CharField(
                blank=True,
                help_text="Например: /sale?category=5&has_discount=true. Если заполнена, используется она",
                max_length=500,
                verbose_name="Ручная ссылка",
            ),
        ),
        migrations.AddField(
            model_name="promotion",
            name="discount_only",
            field=models.BooleanField(
                default=False,
                help_text="Если включено, баннер откроет только товары с discount_price",
                verbose_name="Только товары со скидкой",
            ),
        ),
        migrations.AddField(
            model_name="promotion",
            name="target_category",
            field=models.ForeignKey(
                blank=True,
                help_text="Если выбрать категорию, баннер откроет список товаров этой категории",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="promotions",
                to="products.category",
                verbose_name="Категория для перехода",
            ),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["category", "discount_price"], name="product_cat_discount_idx"),
        ),
    ]
