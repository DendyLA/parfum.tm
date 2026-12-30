import re

from rest_framework import serializers
from parler_rest.serializers import TranslatableModelSerializer, TranslatedFieldsField

from .models import Category, Product, Promotion, Brand, ProductGallery, Order, OrderItem, ProductVariation, ProductVariationImage, VariationType, MobilePushToken


class CategorySerializer(TranslatableModelSerializer):
	translations = TranslatedFieldsField(shared_model=Category)
	children = serializers.SerializerMethodField()
     
	def get_children(self, obj):
		# Возвращаем список дочерних категорий
		children = Category.objects.filter(parent=obj)
		return CategorySerializer(children, many=True).data

	class Meta:
		model = Category
		fields = ("id", "parent", "translations",  "slug", "children",)
		read_only_fields = ("id", "slug",)
          
		  


class CategoryTreeSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "children"]

    def get_name(self, obj):
        # Получаем переведённое имя (любой язык, если нет текущего)
        return obj.safe_translation_getter("name", any_language=True)

    def get_children(self, obj):
        return CategoryTreeSerializer(obj.children.all(), many=True).data



class BrandSerializer(serializers.ModelSerializer):

    class Meta:
        model = Brand
        fields = ("id", 'name', "logo", "slug",)
        read_only_fields = ("id", "slug",)


class ProductGallerySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductGallery
        fields = ("id", "image", "alt_text")

class ProductVariationImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariationImage
        fields = ("id", "image", "alt_text")

class VariationTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = VariationType
        fields = ("id", "code", "name")


class ProductVariationSerializer(serializers.ModelSerializer):
    variation_type = VariationTypeSerializer(read_only=True)
    gallery = ProductVariationImageSerializer(many=True, read_only=True)

    class Meta:
        model = ProductVariation
        fields = (
            "id",
            "variation_type",
            "value",
            "color_hex",
            "is_active",
            "gallery",
        )



class ProductSerializer(TranslatableModelSerializer):
    translations = TranslatedFieldsField(shared_model=Product)

    brand = BrandSerializer(read_only=True)
    category = CategorySerializer(read_only=True)

    gallery = ProductGallerySerializer(many=True, read_only=True)
    variations = ProductVariationSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "barcode",
            "translations",
            "brand",
            "category",
            "price",
            "discount_price",
            "image",
            "count",
            "gallery",
            "variations",
            "isRecommended",
            "isOnSale",
            "created_at",
            "updated_at",
            "slug",
        )
        read_only_fields = ("id", "created_at", "updated_at", "slug")



class PromotionSerializer(TranslatableModelSerializer):
    translations = TranslatedFieldsField(shared_model=Promotion)
    link = serializers.SerializerMethodField()
    products_count = serializers.SerializerMethodField()

    class Meta:
        model = Promotion
        fields = (
            "id",
            "slug",
            "translations",
            "image",
            "active",
            "link_type",
            "target_category",
            "discount_only",
            "custom_url",
            "link",
            "products_count",
        )
        read_only_fields = ("id",)

    def get_link(self, obj):
        return obj.get_link()

    def get_products_count(self, obj):
        return obj.products.filter(count__gt=0, price__gt=0).count()


class PromotionDetailSerializer(PromotionSerializer):
    products = serializers.SerializerMethodField()

    class Meta(PromotionSerializer.Meta):
        fields = PromotionSerializer.Meta.fields + ("products",)

    def get_products(self, obj):
        queryset = obj.products.filter(count__gt=0, price__gt=0).select_related("brand", "category")
        return ProductSerializer(queryset, many=True, context=self.context).data


class MobilePushTokenSerializer(serializers.ModelSerializer):
    class Meta:
        model = MobilePushToken
        fields = (
            "token",
            "platform",
            "device_id",
            "device_name",
            "app_version",
            "permission_status",
            "locale",
            "timezone",
        )

    def validate_token(self, value):
        value = str(value or "").strip()
        if not value:
            raise serializers.ValidationError("Token is required.")
        if not (
            value.startswith("ExponentPushToken[")
            or value.startswith("ExpoPushToken[")
        ):
            raise serializers.ValidationError("Expected an Expo push token.")
        return value


class OrderItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    variation_id = serializers.IntegerField(required=False, allow_null=True)
    quantity = serializers.IntegerField(min_value=1)




class OrderCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100)
    phone = serializers.CharField(max_length=30)
    address = serializers.CharField(max_length=500)
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
    )
    total_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    items = OrderItemCreateSerializer(many=True, allow_empty=False, max_length=200)

    def validate_phone(self, value):
        if not re.fullmatch(r"[+0-9()\s-]+", value):
            raise serializers.ValidationError("Enter a valid phone number.")
        digits = re.sub(r"[^0-9]", "", value)
        if not 5 <= len(digits) <= 15:
            raise serializers.ValidationError("Enter a valid phone number.")
        local_digits = digits[3:] if digits.startswith("993") else digits
        if not local_digits or set(local_digits) == {"0"}:
            raise serializers.ValidationError("Enter a valid phone number.")
        return value

    def validate(self, attrs):
        fields = (attrs["first_name"], attrs["address"], attrs.get("comment") or "")
        if any("pentest" in value.casefold() for value in fields):
            raise serializers.ValidationError("Test submissions are not accepted.")
        return attrs
