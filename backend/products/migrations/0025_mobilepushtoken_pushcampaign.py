import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("products", "0024_webpushsubscription"),
    ]

    operations = [
        migrations.CreateModel(
            name="MobilePushToken",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_id", models.CharField(blank=True, max_length=255)),
                ("token", models.TextField(unique=True)),
                ("provider", models.CharField(choices=[("expo", "Expo")], default="expo", max_length=20)),
                ("platform", models.CharField(choices=[("ios", "iOS"), ("android", "Android")], max_length=20)),
                ("device_id", models.CharField(blank=True, max_length=255)),
                ("device_name", models.CharField(blank=True, max_length=255)),
                ("app_version", models.CharField(blank=True, max_length=50)),
                ("permission_status", models.CharField(blank=True, max_length=30)),
                ("locale", models.CharField(blank=True, max_length=20)),
                ("timezone", models.CharField(blank=True, max_length=100)),
                ("is_active", models.BooleanField(default=True)),
                ("last_seen_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="mobile_push_tokens", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Mobile push token",
                "verbose_name_plural": "Mobile push tokens",
                "ordering": ("-updated_at",),
            },
        ),
        migrations.CreateModel(
            name="PushCampaign",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255)),
                ("body", models.TextField()),
                ("status", models.CharField(choices=[("pending", "Pending"), ("sent", "Sent"), ("failed", "Failed"), ("partial", "Partial")], default="pending", max_length=20)),
                ("total_tokens", models.PositiveIntegerField(default=0)),
                ("success_count", models.PositiveIntegerField(default=0)),
                ("failure_count", models.PositiveIntegerField(default=0)),
                ("error_message", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("promotion", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="push_campaigns", to="products.promotion")),
            ],
            options={
                "verbose_name": "Push campaign",
                "verbose_name_plural": "Push campaigns",
                "ordering": ("-created_at",),
            },
        ),
        migrations.AddIndex(
            model_name="mobilepushtoken",
            index=models.Index(fields=["is_active", "provider"], name="products_mob_is_acti_8f247e_idx"),
        ),
        migrations.AddIndex(
            model_name="mobilepushtoken",
            index=models.Index(fields=["user", "is_active"], name="products_mob_user_id_426b44_idx"),
        ),
    ]
