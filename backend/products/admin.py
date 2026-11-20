import nested_admin
from django.contrib import admin
from parler.admin import TranslatableAdmin
from django.utils.html import mark_safe
from .forms import ProductAdminForm
from django.utils.html import format_html
from django.contrib import messages
from django.db.models import Q
from django.urls import reverse
from django.utils.http import urlencode

from .models import Category, Product, Promotion, Brand, ProductGallery, Order, OrderItem, ProductVariation, ProductVariationImage, VariationType, SearchAlias, SearchQueryLog, WebPushSubscription, MobilePushToken, PushCampaign, get_translated_value
from .services.expo_push import send_promotion_push, send_campaign


def format_variation_label(variation):
    if not variation:
        return "—"
    variation_type = variation.variation_type.name if variation.variation_type_id else "Вариация"
    return f"{variation_type}: {variation.value}"


class ProductVariationImageInline(admin.TabularInline):
    model = ProductVariationImage
    extra = 0
    fields = ("image", "alt_text")


class ProductGalleryInline(nested_admin.NestedTabularInline):
    model = ProductGallery
    extra = 3
    fields = ("image", "alt_text")


@admin.register(VariationType)
class VariationTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    search_fields = ("name", "code")
    prepopulated_fields = {"code": ("name",)}
    
@admin.register(Category)
class CategoryAdmin(TranslatableAdmin):
    list_display = ("name", "parent", "get_full_path")
    list_display_links = ("name", "parent")
    list_filter = ("parent",)
    search_fields = ("translations__name",)
    readonly_fields = ('slug',)
    fields = ('name', "parent", "slug")  # name редактируется через перевод
    list_per_page = 50

    def get_full_path(self, obj):
        path = [get_translated_value(obj, "name", f"Category #{obj.pk}")]
        parent = obj.parent
        while parent:
            parent_name = get_translated_value(parent, "name", f"Category #{parent.pk}")
            path.insert(0, parent_name)
            parent = parent.parent
        return " > ".join(path)
    get_full_path.short_description = "Полный путь"


# ------------------ Product ------------------
@admin.register(Product)
class ProductAdmin(nested_admin.NestedModelAdmin, TranslatableAdmin):
    inlines = [
        ProductGalleryInline,      # основная галерея
    ]

    list_display = (
        "id",
        "barcode",
        "name",
        "price",
        "discount_price",
        "isNew",
        "isOnSale",
        "count",
        "image_preview",
        "variations_link",
    )

    search_fields = ("translations__name", "barcode")
    list_filter = ("category", "brand", "isNew", "isOnSale")
    readonly_fields = ("barcode", "created_at", "updated_at", "slug", "image_preview", "variations_link")
    list_editable = ("price", "discount_price", "isNew", "isOnSale")
    list_per_page = 10

    fieldsets = (
        ("Основная информация", {
            "fields": ("name", "description", "isRecommended", "isNew")
        }),
        ("Цены и наличие", {
            "fields": ("price", "discount_price", "count", "isOnSale",)
        }),
        ("Категории и бренды", {
            "fields": ("brand", "category")
        }),
        ("Изображение товара", {
            "fields": ("image", "image_preview")
        }),
        ("Вариации", {
            "fields": ("variations_link",)
        }),
        ("Системные данные", {
            "classes": ("collapse",),
            "fields": ("barcode", "slug", "created_at", "updated_at")
        }),
		
    )

    def image_preview(self, obj):
        if obj.image:
            return mark_safe(
                f'<img src="{obj.image.url}" width="80" style="object-fit:cover;" />'
            )
        return "—"

    image_preview.short_description = "Превью"

    @admin.display(description="Вариации")
    def variations_link(self, obj):
        if not obj.pk:
            return "Сначала сохраните товар"
        count = obj.variations.count()
        url = reverse("admin:products_productvariation_changelist")
        return format_html('<a href="{}?{}">Управлять вариациями ({})</a>', url, urlencode({"product__id__exact": obj.pk}), count)

    def get_search_results(self, request, queryset, search_term):
        queryset, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        search_term = (search_term or "").strip()
        if not search_term:
            return queryset, may_have_duplicates
        extra_query = (
            Q(translations__name__icontains=search_term)
            | Q(barcode__icontains=search_term)
            | Q(slug__icontains=search_term)
            | Q(brand__name__icontains=search_term)
        )
        if search_term.isdigit():
            extra_query |= Q(id=int(search_term))
        queryset = queryset | Product.objects.filter(extra_query)
        return queryset.distinct(), True


@admin.register(ProductVariation)
class ProductVariationAdmin(admin.ModelAdmin):
    inlines = [ProductVariationImageInline]
    list_display = ("value", "variation_type", "color_preview", "is_active", "images_count", "product_link")
    list_filter = ("variation_type", "is_active")
    search_fields = ("value", "product__translations__name", "product__barcode")
    autocomplete_fields = ("product",)
    fields = ("product", "variation_type", "value", "color_hex", "is_active")
    list_per_page = 30
    show_full_result_count = False
    change_list_template = "admin/products/productvariation/change_list.html"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("product", "variation_type")

    def get_readonly_fields(self, request, obj=None):
        return ("product", "product_link") if obj else ()

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        return (*fields, "product_link") if obj else fields

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        product_id = request.GET.get("product")
        if product_id and product_id.isdecimal() and Product.objects.filter(pk=product_id).exists():
            initial["product"] = product_id
        return initial

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        product_id = request.GET.get("product__id__exact")
        if product_id and product_id.isdecimal():
            extra_context["product_scope"] = Product.objects.filter(pk=product_id).first()
        return super().changelist_view(request, extra_context=extra_context)

    @admin.display(description="Цвет")
    def color_preview(self, obj):
        if not obj.color_hex:
            return "—"
        return format_html('<span style="display:inline-block;width:18px;height:18px;border:1px solid #888;background:{}" title="{}"></span>', obj.color_hex, obj.color_hex)

    @admin.display(description="Фото")
    def images_count(self, obj):
        return obj.gallery.count()

    @admin.display(description="Товар")
    def product_link(self, obj):
        url = reverse("admin:products_product_change", args=[obj.product_id])
        return format_html('<a href="{}">{}</a>', url, get_translated_value(obj.product, "name", f"Товар #{obj.product_id}"))

    def response_add(self, request, obj, post_url_continue=None):
        response = super().response_add(request, obj, post_url_continue)
        if "_addanother" in request.POST:
            response["Location"] = f'{reverse("admin:products_productvariation_add")}?{urlencode({"product": obj.product_id})}'
        elif "_continue" not in request.POST:
            url = reverse("admin:products_productvariation_changelist")
            response["Location"] = f'{url}?{urlencode({"product__id__exact": obj.product_id})}'
        return response

    def response_change(self, request, obj):
        response = super().response_change(request, obj)
        if "_continue" not in request.POST and "_addanother" not in request.POST:
            url = reverse("admin:products_productvariation_changelist")
            response["Location"] = f'{url}?{urlencode({"product__id__exact": obj.product_id})}'
        return response


# ------------------ Promotion ------------------
@admin.register(Promotion)
class PromotionAdmin(TranslatableAdmin):
    list_display = ("title", "link_type", "target_category", "selected_products_count", "mobile_push_target", "discount_only", "active")
    list_editable = ("discount_only", "active")
    list_filter = ("active", "link_type", "discount_only", "target_category")
    search_fields = ("translations__title", "custom_url")
    autocomplete_fields = ("target_category", "products")
    readonly_fields = ("slug",)
    fields = (
        "title",
        "description",
        "image",
        "active",
        "slug",
        "link_type",
        "custom_url",
        "target_category",
        "discount_only",
        "products",
    )
    actions = ("send_push_for_selected_promotions",)
    list_per_page = 10

    class Media:
        css = {
            "all": ("products/css/admin_promotion.css",)
        }

    def selected_products_count(self, obj):
        return obj.products.count()

    selected_products_count.short_description = "Products"

    def mobile_push_target(self, obj):
        link = obj.get_link()
        if link.startswith("/promotions/"):
            return format_html(
                '<span style="color:#1f7a1f;font-weight:600;">Opens selected products page</span>'
            )
        if "category=" in link:
            return format_html(
                '<span style="color:#1f7a1f;font-weight:600;">Opens mobile promotion</span>'
            )
        return format_html(
            '<span style="color:#b42318;font-weight:600;">No category: use Push campaign for text only</span>'
        )

    mobile_push_target.short_description = "Mobile push"

    def send_push_for_selected_promotions(self, request, queryset):
        sent = 0
        partial = 0
        failed = 0
        total_tokens = 0
        success_count = 0
        failure_count = 0

        for promotion in queryset:
            campaign = send_promotion_push(promotion)
            total_tokens += campaign.total_tokens
            success_count += campaign.success_count
            failure_count += campaign.failure_count
            if campaign.status == PushCampaign.STATUS_SENT:
                sent += 1
            elif campaign.status == PushCampaign.STATUS_PARTIAL:
                partial += 1
            else:
                failed += 1

        self.message_user(
            request,
            (
                f"Push campaigns finished. Campaigns: sent {sent}, partial {partial}, failed {failed}. "
                f"Devices: {success_count}/{total_tokens} delivered, {failure_count} failed."
            ),
            level=messages.SUCCESS if failed == 0 else messages.WARNING,
        )

    send_push_for_selected_promotions.short_description = "Send mobile push for selected promotions"


# ------------------ Brand ------------------
@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "logo")
    readonly_fields = ('slug',)
    list_per_page = 10


@admin.register(SearchAlias)
class SearchAliasAdmin(admin.ModelAdmin):
    list_display = ("term", "active", "updated_at")
    list_editable = ("active",)
    search_fields = ("term", "aliases")
    list_filter = ("active",)
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 50


@admin.register(SearchQueryLog)
class SearchQueryLogAdmin(admin.ModelAdmin):
    list_display = (
        "query",
        "source",
        "products_count",
        "categories_count",
        "brands_count",
        "created_at",
    )
    search_fields = ("query", "normalized_query")
    list_filter = ("source", "created_at")
    readonly_fields = (
        "query",
        "normalized_query",
        "source",
        "products_count",
        "categories_count",
        "brands_count",
        "created_at",
    )
    list_per_page = 50

    def has_add_permission(self, request):
        return False


@admin.register(WebPushSubscription)
class WebPushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "is_active", "updated_at", "endpoint_preview")
    list_filter = ("is_active", "updated_at")
    search_fields = ("user__username", "endpoint", "user_agent")
    readonly_fields = ("user", "endpoint", "p256dh", "auth", "user_agent", "created_at", "updated_at")
    list_per_page = 50

    def endpoint_preview(self, obj):
        return obj.endpoint[:80]

    def has_add_permission(self, request):
        return False


@admin.register(MobilePushToken)
class MobilePushTokenAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "platform", "is_active", "permission_status", "app_version", "last_seen_at", "updated_at", "token_preview")
    list_filter = ("provider", "platform", "is_active", "permission_status", "updated_at")
    search_fields = ("token", "user__username", "session_id", "device_id", "device_name")
    readonly_fields = ("created_at", "updated_at", "last_seen_at")
    list_per_page = 50

    def token_preview(self, obj):
        return obj.token[:60]


@admin.register(PushCampaign)
class PushCampaignAdmin(admin.ModelAdmin):
    list_display = ("id", "promotion", "title", "status_badge", "delivery_summary", "sent_at", "created_at")
    list_filter = ("status", "created_at", "sent_at")
    search_fields = ("title", "body", "error_message")
    readonly_fields = ("status", "total_tokens", "success_count", "failure_count", "error_message", "created_at", "sent_at")
    fields = ("promotion", "title", "body", "status", "total_tokens", "success_count", "failure_count", "error_message", "created_at", "sent_at")
    list_per_page = 50

    def status_badge(self, obj):
        colors = {
            PushCampaign.STATUS_SENT: "#1f7a1f",
            PushCampaign.STATUS_PARTIAL: "#9a6700",
            PushCampaign.STATUS_FAILED: "#b42318",
            PushCampaign.STATUS_PENDING: "#555555",
        }
        labels = {
            PushCampaign.STATUS_SENT: "Sent",
            PushCampaign.STATUS_PARTIAL: "Partial",
            PushCampaign.STATUS_FAILED: "Failed",
            PushCampaign.STATUS_PENDING: "Pending",
        }
        return format_html(
            '<strong style="color:{};">{}</strong>',
            colors.get(obj.status, "#555555"),
            labels.get(obj.status, obj.status),
        )

    status_badge.short_description = "Status"

    def delivery_summary(self, obj):
        if not obj.total_tokens:
            return "No active mobile tokens"
        return f"{obj.success_count}/{obj.total_tokens} delivered, {obj.failure_count} failed"

    delivery_summary.short_description = "Delivery"

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return self.readonly_fields + ("promotion", "title", "body")
        return self.readonly_fields

    def save_model(self, request, obj, form, change):
        if change:
            super().save_model(request, obj, form, change)
            return

        super().save_model(request, obj, form, change)
        campaign = send_campaign(obj)
        if campaign.total_tokens == 0:
            details = " No active mobile push tokens found."
        elif campaign.error_message:
            details = f" Error: {campaign.error_message}"
        else:
            details = ""
        self.message_user(
            request,
            (
                f"Push campaign finished: {campaign.success_count}/{campaign.total_tokens} delivered, "
                f"{campaign.failure_count} failed. Status: {campaign.status}.{details}"
            ),
            level=messages.SUCCESS if campaign.status == PushCampaign.STATUS_SENT else messages.WARNING,
        )



class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product_image_preview",
        "product",
        "product_name",
        "barcode",
        "variation_display",
        "quantity",
        "price",
    )

    def product_image_preview(self, obj):
        if obj.product and obj.product.image:
            return format_html('<img src="{}" style="max-height:80px;" />', obj.product.image.url)
        return "—"
    
    def variation_display(self, obj):
        return format_variation_label(obj.variation)
    
    variation_display.short_description = "Вариация"



# Регистрация в админке
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "first_name",
        "phone",
        "address",
        "total_price",
        "created_at",
    )

    list_filter = ("created_at",)
    search_fields = ("phone", "first_name", "address")

    readonly_fields = (
        "first_name",
        "phone",
        "address",
        "comment",
        "total_price",
        "created_at",
    )

    inlines = [OrderItemInline]
    
	
@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        "product_name",
        "variation_display",      # <-- используем метод вместо поля variation
        "variation_color_display", # <-- показываем цвет
        "quantity",
        "price",
        "order",
    )

    readonly_fields = (
        "order",
        "product",
        "product_name",
        "barcode",
        "variation_display",      # <-- метод вместо поля
        "variation_color_display",# <-- метод
        "quantity",
        "price",
        "product_image_preview",
    )

    def product_image_preview(self, obj):
        if obj.product_image:
            return format_html(
                '<img src="{}" style="max-height:80px;" />',
                obj.product_image.url
            )
        return "—"
    product_image_preview.short_description = "Фото товара"

    def variation_display(self, obj):
        return format_variation_label(obj.variation)
    variation_display.short_description = "Вариация"

    def variation_color_display(self, obj):
        if obj.variation and obj.variation.color_hex:
            return format_html(
                '<span style="display:inline-block;width:20px;height:20px;background:{};border:1px solid #000;"></span>',
                obj.variation.color_hex
            )
        return "—"
    variation_color_display.short_description = "Цвет"
