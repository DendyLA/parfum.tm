from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.filters import OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend
from slugify import slugify
import json
import re
from difflib import SequenceMatcher
from decimal import Decimal, InvalidOperation
from django.utils.translation import gettext_lazy as _
from .filters import ProductFilter
from django.db.models import Case, When, F, Value, IntegerField, Q, DecimalField
from django.db import transaction
from django.contrib.postgres.search import TrigramSimilarity
from rest_framework.decorators import api_view
from collections import defaultdict
from django.shortcuts import get_object_or_404
from rest_framework.generics import GenericAPIView
from rest_framework.exceptions import ValidationError
from django.utils import timezone
from django.utils.html import strip_tags

from .models import Category, Product, Promotion, Brand, Order, OrderItem, ProductVariation, SearchAlias, SearchQueryLog, MobilePushToken, PushCampaign
from .serializers import CategorySerializer, ProductSerializer, PromotionSerializer, PromotionDetailSerializer, BrandSerializer, CategoryTreeSerializer, OrderCreateSerializer, OrderItemCreateSerializer, MobilePushTokenSerializer
from .permissions import IsWarehouseUser
from .services.admin_notifications import notify_admins_new_order
from .services.expo_push import send_promotion_push
from .throttles import OrderIPThrottle, OrderPhoneThrottle


class CategoryViewSet(ReadOnlyModelViewSet):
	queryset = Category.objects.all()
	serializer_class = CategorySerializer
	permission_classes = [AllowAny]  # GET разрешен всем

	filter_backends = [DjangoFilterBackend]
	filterset_fields = ['id', 'slug']  # <-- фильтр по slug
    
	
class CategoryTreeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        category = Category.objects.get(pk=pk)
        data = CategoryTreeSerializer(category).data
        return Response(data)

   

class ProductViewSet(ModelViewSet):
	queryset = Product.objects.annotate(
		real_price=Case(
			When(discount_price__isnull=False, then=F('discount_price')),
			default=F('price')
		),
		in_stock_order=Case(
			When(count__gt=0, then=Value(1)),
			default=Value(0),
			output_field=IntegerField()
		)
	)
	serializer_class = ProductSerializer
	filter_backends = [DjangoFilterBackend, OrderingFilter]
	lookup_field = 'slug'	
	filterset_class = ProductFilter

    # Разрешённые сортировки
	ordering_fields = [
		'price',
		'discount_price',
		'created_at',
		'real_price',  # умная цена
		'in_stock_order',
	]

	ordering = ['-in_stock_order', 'created_at']  # по умолчанию — старые товары
     
	def get_queryset(self):
		queryset = Product.objects.all().order_by('id')   
			   
		queryset = queryset.annotate(
			real_price=Case(
				When(discount_price__isnull=False, then=F('discount_price')),
				default=F('price'),
				output_field=DecimalField(max_digits=10, decimal_places=2)  # подставь реальные значения из модели!
			),
			in_stock_order=Case(
				When(count__gt=0, then=Value(1)),
				default=Value(0),
				output_field=IntegerField()
			)
		)
		return queryset
	 

	def get_permissions(self):
		if self.action in ["list", "retrieve"]:
			return [AllowAny()]
		return [IsWarehouseUser()]


class PromotionViewSet(ReadOnlyModelViewSet):
    queryset = Promotion.objects.prefetch_related("products").all()
    serializer_class = PromotionSerializer
    permission_classes = [AllowAny]
     # Добавляем фильтры
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = {
        'active': ['exact'],  # фильтр по полю active
    }


    def get_serializer_class(self):
        if self.action == "retrieve":
            return PromotionDetailSerializer
        return PromotionSerializer


class CurrentPromotionView(APIView):
	permission_classes = [AllowAny]

	def get(self, request):
		promotion = Promotion.objects.filter(active=True).order_by("-id").first()
		if not promotion:
			return Response({
				"id": None,
				"title": "Что нового",
				"text": None,
				"image": None,
				"link": "",
				"slug": "",
				"link_type": "",
				"products_count": 0,
			})

		title = promotion.safe_translation_getter("title", any_language=True) or "Что нового"
		description = promotion.safe_translation_getter("description", any_language=True) or ""
		image = request.build_absolute_uri(promotion.image.url) if promotion.image else None

		return Response({
			"id": promotion.id,
			"title": title,
			"text": strip_tags(description).strip(),
			"image": image,
			"link": promotion.get_link(),
			"slug": promotion.slug,
			"link_type": promotion.link_type,
			"products_count": promotion.products.filter(count__gt=0, price__gt=0).count(),
		})


class PromotionDetailBySlugView(APIView):
	permission_classes = [AllowAny]

	def get(self, request, slug):
		promotion = get_object_or_404(Promotion, slug=slug, active=True)
		serializer = PromotionDetailSerializer(promotion, context={"request": request})
		return Response(serializer.data)


class MobilePushTokenView(APIView):
	permission_classes = [AllowAny]

	def post(self, request):
		payload = request.data.copy()
		payload.setdefault("device_id", payload.get("deviceId", ""))
		payload.setdefault("device_name", payload.get("deviceName", ""))
		payload.setdefault("app_version", payload.get("appVersion", ""))
		payload.setdefault("permission_status", payload.get("permissionStatus", ""))

		serializer = MobilePushTokenSerializer(data=payload)
		serializer.is_valid(raise_exception=True)
		data = serializer.validated_data

		user = request.user if request.user.is_authenticated else None
		session_id = request.session.session_key or ""
		if not session_id:
			request.session.save()
			session_id = request.session.session_key or ""

		token, created = MobilePushToken.objects.update_or_create(
			token=data["token"],
			defaults={
				"user": user,
				"session_id": session_id,
				"provider": MobilePushToken.PROVIDER_EXPO,
				"platform": data["platform"],
				"device_id": data.get("device_id", ""),
				"device_name": data.get("device_name", ""),
				"app_version": data.get("app_version", ""),
				"permission_status": data.get("permission_status", ""),
				"locale": data.get("locale", ""),
				"timezone": data.get("timezone", ""),
				"is_active": True,
				"last_seen_at": timezone.now(),
			}
		)

		return Response({
			"success": True,
			"id": token.id,
			"created": created,
		}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

	def delete(self, request):
		raw_token = request.data.get("token") or request.query_params.get("token")
		token = str(raw_token or "").strip()
		if not token:
			return Response({"success": False, "error": "Token is required."}, status=status.HTTP_400_BAD_REQUEST)

		updated = MobilePushToken.objects.filter(token=token).update(
			is_active=False,
			permission_status="disabled",
			last_seen_at=timezone.now(),
		)
		return Response({"success": True, "updated": updated})


class AdminPromotionPushView(APIView):
	permission_classes = [IsAdminUser]

	def post(self, request, pk):
		promotion = get_object_or_404(Promotion, pk=pk)
		title = request.data.get("title") or None
		body = request.data.get("body") or None
		campaign = send_promotion_push(promotion, title=title, body=body)

		return Response({
			"success": campaign.status in (
				PushCampaign.STATUS_SENT,
				PushCampaign.STATUS_PARTIAL,
			),
			"campaignId": campaign.id,
			"status": campaign.status,
			"totalTokens": campaign.total_tokens,
			"successCount": campaign.success_count,
			"failureCount": campaign.failure_count,
			"errors": campaign.error_message.splitlines()[:20],
		})


class BrandViewSet(ReadOnlyModelViewSet):
	queryset = Brand.objects.all().order_by("name", "id")
	serializer_class = BrandSerializer
	permission_classes = [AllowAny]
	lookup_field = 'slug'

	def get_object(self):
		slug = self.kwargs.get(self.lookup_field)
		queryset = self.filter_queryset(self.get_queryset())

		if slug:
			obj = queryset.filter(slug=slug).first()
			if obj:
				self.check_object_permissions(self.request, obj)
				return obj

		return super().get_object()


from django.utils.text import slugify
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from products.models import Product
from django.utils.text import slugify
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from products.models import Product


class ProductImportView(APIView):
    permission_classes = [IsAuthenticated]

    def parse_decimal(self, value):
        if value in (None, ""):
            return None
        try:
            return Decimal(str(value).replace(",", ".")).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            raise ValueError("Invalid decimal value")

    def normalize_row(self, item):
        barcode = str(item.get("barcode") or item.get("code") or "").strip()
        name = str(item.get("name") or "").strip()

        if not barcode or not name:
            raise ValueError("barcode/code and name are required")

        try:
            count_goods = int(item.get("count_goods"))
        except (TypeError, ValueError):
            raise ValueError("count_goods must be an integer")

        price = self.parse_decimal(item.get("price"))
        discount_price = self.parse_decimal(item.get("discount_price"))

        if price is None:
            raise ValueError("price is required")

        if discount_price in (Decimal("0.00"), price):
            discount_price = None

        return {
            "barcode": barcode,
            "name": name,
            "count": count_goods,
            "price": price,
            "discount_price": discount_price,
        }

    def make_unique_slug(self, name, product_id=None):
        base_slug = slugify(name or "")[:45] or "product"
        slug = base_slug
        counter = 1
        queryset = Product.objects.filter(slug=slug)
        if product_id:
            queryset = queryset.exclude(pk=product_id)
        while queryset.exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
            queryset = Product.objects.filter(slug=slug)
            if product_id:
                queryset = queryset.exclude(pk=product_id)
        return slug

    def post(self, request):
        rows = request.data.get("rows")
        if not rows or not isinstance(rows, list):
            return Response({"error": "Expected 'rows' list"}, status=400)

        normalized_rows = []
        errors = []
        seen_barcodes = set()

        for index, item in enumerate(rows):
            try:
                row = self.normalize_row(item)
            except ValueError as error:
                errors.append({
                    "index": index,
                    "barcode": item.get("barcode") or item.get("code"),
                    "name": item.get("name"),
                    "error": str(error),
                })
                continue

            if row["barcode"] in seen_barcodes:
                continue
            seen_barcodes.add(row["barcode"])
            normalized_rows.append(row)

        if not normalized_rows:
            return Response({
                "received": len(rows),
                "processed": 0,
                "created": 0,
                "updated": 0,
                "unchanged": 0,
                "errors_count": len(errors),
                "errors": errors[:20],
            }, status=400)

        existing_products = Product.objects.in_bulk(
            [row["barcode"] for row in normalized_rows],
            field_name="barcode"
        )

        created = 0
        updated = 0
        unchanged = 0
        results = []

        for row in normalized_rows:
            product = existing_products.get(row["barcode"])

            if product:
                product.set_current_language("ru")
                update_fields = []
                name_changed = product.safe_translation_getter("name") != row["name"]

                if name_changed:
                    product.name = row["name"]

                if product.count != row["count"]:
                    product.count = row["count"]
                    update_fields.append("count")

                if product.price != row["price"]:
                    product.price = row["price"]
                    update_fields.append("price")

                if product.discount_price != row["discount_price"]:
                    product.discount_price = row["discount_price"]
                    update_fields.append("discount_price")

                if name_changed and not product.slug:
                    product.slug = self.make_unique_slug(row["name"], product.id)
                    update_fields.append("slug")

                if name_changed or update_fields:
                    product.save(update_fields=list(dict.fromkeys(update_fields)) or None)
                    updated += 1
                    results.append({"barcode": row["barcode"], "created": False, "updated": True, "product_id": product.id})
                else:
                    unchanged += 1
                    results.append({"barcode": row["barcode"], "created": False, "updated": False, "product_id": product.id})
                continue

            try:
                product = Product(
                    barcode=row["barcode"],
                    count=row["count"],
                    price=row["price"],
                    discount_price=row["discount_price"],
                    slug=self.make_unique_slug(row["name"]),
                )
                product.set_current_language("ru")
                product.name = row["name"]
                product.save()
                created += 1
                results.append({"barcode": row["barcode"], "created": True, "updated": True, "product_id": product.id})
            except Exception as error:
                errors.append({"barcode": row["barcode"], "name": row["name"], "error": str(error)})

        return Response({
            "received": len(rows),
            "processed": len(normalized_rows),
            "created": created,
            "updated": updated,
            "unchanged": unchanged,
            "errors_count": len(errors),
            "errors": errors[:20],
            "results": results[:50],
        }, status=200)
from django.contrib.postgres.search import TrigramSimilarity, TrigramWordSimilarity
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from transliterate import translit


WORD_MAP = {
    # артикли и предлоги
    'зе': 'the',
    'де': 'de',
    'ла': 'la',
    'ле': 'le',
    'ди': 'di',
    'дю': 'du',
    'дэ': 'de',
    'эль': 'el',
    'вэ': 've',
    'ван': 'van',
    'фон': 'von',

    # популярные бренды косметики и парфюма
    'шанель': 'chanel',
    'диор': 'dior',
    'гуччи': 'gucci',
    'гучи': 'gucci',
    'армани': 'armani',
    'версаче': 'versace',
    'версача': 'versace',
    'живанши': 'givenchy',
    'живанши': 'givenchy',
    'живанши': 'givenchy',
    'ланком': 'lancome',
    'ланкоме': 'lancome',
    'лореаль': 'loreal',
    'лорель': 'loreal',
    'лореал': 'loreal',
    'мейбелин': 'maybelline',
    'мейбиллин': 'maybelline',
    'мейбеллин': 'maybelline',
    'майбелин': 'maybelline',
    'ревлон': 'revlon',
    'макс фактор': 'max factor',
    'макс': 'max',
    'найки': 'nike',
    'найк': 'nike',
    'буржуа': 'bourjois',
    'буржуэ': 'bourjois',
    'кларанс': 'clarins',
    'клэранс': 'clarins',
    'клинск': 'clinique',
    'клиник': 'clinique',
    'клинике': 'clinique',
    'эсте лаудер': 'estee lauder',
    'эсте': 'estee',
    'лаудер': 'lauder',
    'хуго босс': 'hugo boss',
    'хьюго босс': 'hugo boss',
    'хуго': 'hugo',
    'хьюго': 'hugo',
    'босс': 'boss',
    'бос': 'boss',
    'нина ричи': 'nina ricci',
    'нина': 'nina',
    'ричи': 'ricci',
    'пако рабан': 'paco rabanne',
    'пако': 'paco',
    'рабан': 'rabanne',
    'рабанн': 'rabanne',
    'кензо': 'kenzo',
    'кенцо': 'kenzo',
    'исси мияке': 'issey miyake',
    'исси': 'issey',
    'мияке': 'miyake',
    'миякэ': 'miyake',
    'живлюш': 'givenchy',
    'монблан': 'mont blanc',
    'монт блан': 'mont blanc',
    'картье': 'cartier',
    'картьер': 'cartier',
    'булгари': 'bvlgari',
    'булгари': 'bulgari',
    'бвлгари': 'bvlgari',
    'балгари': 'bvlgari',
    'бальгари': 'bvlgari',
    'герлен': 'guerlain',
    'герлан': 'guerlain',
    'гэрлен': 'guerlain',
    'роша': 'rochas',
    'рошас': 'rochas',
    'живанши': 'givenchy',
    'нарцисо родригес': 'narciso rodriguez',
    'нарцисо': 'narciso',
    'родригес': 'rodriguez',
    'каролина херрера': 'carolina herrera',
    'каролина': 'carolina',
    'херрера': 'herrera',
    'эррера': 'herrera',
    'валентино': 'valentino',
    'валентин': 'valentino',
    'тьерри мюглер': 'thierry mugler',
    'тьерри': 'thierry',
    'мюглер': 'mugler',
    'мюглэр': 'mugler',
    'ив сен лоран': 'yves saint laurent',
    'ив': 'yves',
    'сен лоран': 'saint laurent',
    'ив сен': 'yves saint',
    'лоран': 'laurent',
    'ипсл': 'ysl',
    'ысл': 'ysl',
    'дольче': 'dolce',
    'габбана': 'gabbana',
    'дольче габбана': 'dolce gabbana',
    'дольчегабана': 'dolce gabbana',
    'дэвидофф': 'davidoff',
    'давидоф': 'davidoff',
    'давидофф': 'davidoff',
    'дэвидоф': 'davidoff',
    'бурберри': 'burberry',
    'барберри': 'burberry',
    'барбери': 'burberry',
    'бурбери': 'burberry',
    'трусарди': 'trussardi',
    'труссарди': 'trussardi',
    'феррагамо': 'ferragamo',
    'сальватор': 'salvatore',
    'сальваторе': 'salvatore',
    'сальваторе феррагамо': 'salvatore ferragamo',
    'балансиага': 'balenciaga',
    'баленсиага': 'balenciaga',
    'баленциага': 'balenciaga',
    'джанни версаче': 'gianni versace',
    'джанни': 'gianni',
    'пуччи': 'pucci',
    'эмилио пуччи': 'emilio pucci',
    'лакост': 'lacoste',
    'лакосте': 'lacoste',
    'ральф лорен': 'ralph lauren',
    'ральф': 'ralph',
    'лорен': 'lauren',
    'кельвин кляйн': 'calvin klein',
    'кэлвин кляйн': 'calvin klein',
    'кэлвин': 'calvin',
    'кельвин': 'calvin',
    'кляйн': 'klein',
    'томми хилфигер': 'tommy hilfiger',
    'томми': 'tommy',
    'хилфигер': 'hilfiger',
    'хилфайгер': 'hilfiger',
    'виктория бекхэм': 'victoria beckham',
    'виктория': 'victoria',
    'бекхэм': 'beckham',
    'биотерм': 'biotherm',
    'байотерм': 'biotherm',
    'виши': 'vichy',
    'вичи': 'vichy',
    'лярош позэ': 'la roche posay',
    'ля рош позэ': 'la roche posay',
    'ла рош позэ': 'la roche posay',
    'рош позэ': 'roche posay',
    'позэ': 'posay',
    'нивеа': 'nivea',
    'нивея': 'nivea',
    'нивиа': 'nivea',
    'гарньер': 'garnier',
    'гарниер': 'garnier',
    'гарнье': 'garnier',
    'авен': 'avene',
    'авен': 'avène',
    'юриаж': 'uriage',
    'урьяж': 'uriage',
    'урияж': 'uriage',
    'кьел': 'kiehl',
    'килс': 'kiehl',
    'килз': 'kiehls',
    'нюкс': 'nuxe',
    'нукс': 'nuxe',
    'роже гале': 'roger gallet',
    'роже': 'roger',
    'гале': 'gallet',
    'элизабет арден': 'elizabeth arden',
    'элизабет': 'elizabeth',
    'арден': 'arden',
    'хелена рубинштейн': 'helena rubinstein',
    'хелена': 'helena',
    'рубинштейн': 'rubinstein',
    'живот': 'givenchy',
    'льюи виттон': 'louis vuitton',
    'луи виттон': 'louis vuitton',
    'луи': 'louis',
    'виттон': 'vuitton',
    'витон': 'vuitton',
    'джо малон': 'jo malone',
    'джо': 'jo',
    'малон': 'malone',
    'крид': 'creed',
    'крэд': 'creed',
    'том форд': 'tom ford',
    'том': 'tom',
    'форд': 'ford',
    'диптик': 'diptyque',
    'диптих': 'diptyque',
    'серж лютан': 'serge lutens',
    'серж': 'serge',
    'лютан': 'lutens',
    'анник гуталь': 'annick goutal',
    'анник': 'annick',
    'гуталь': 'goutal',
    'гуэталь': 'goutal',
    'зе' : 'the',
    'акт': 'act',
	'ак': 'ac',
	'акте': 'act',
	'зе ак': 'the ac',
	'зе акт': 'the act',
	'зе акте': 'the act',
}


def normalize_search_text(value):
	value = str(value or "").lower().replace("ё", "е")
	value = re.sub(r"[^\w\s]+", " ", value, flags=re.UNICODE)
	return re.sub(r"\s+", " ", value).strip()


def add_search_variant(variants, value):
	normalized = normalize_search_text(value)
	if normalized and normalized not in variants:
		variants.append(normalized)


def build_bidirectional_word_map():
	search_map = {}
	for key, value in WORD_MAP.items():
		key = normalize_search_text(key)
		value = normalize_search_text(value)
		if not key or not value:
			continue
		search_map[key] = value
		search_map.setdefault(value, key)
	return search_map


STATIC_SEARCH_WORD_MAP = build_bidirectional_word_map()


def split_alias_terms(value):
	return [
		term.strip()
		for term in re.split(r"[,;\n\r]+", value or "")
		if term.strip()
	]


def get_search_word_map():
	search_map = dict(STATIC_SEARCH_WORD_MAP)
	try:
		for alias in SearchAlias.objects.filter(active=True):
			term = normalize_search_text(alias.term)
			if not term:
				continue
			for raw_alias in split_alias_terms(alias.aliases):
				alias_term = normalize_search_text(raw_alias)
				if not alias_term:
					continue
				search_map[alias_term] = term
				search_map.setdefault(term, alias_term)
	except Exception:
		pass
	return search_map


def transliterate_query(query):
	search_word_map = get_search_word_map()
	variants = []
	add_search_variant(variants, query)

	for value in list(variants):
		try:
			add_search_variant(variants, translit(value, "ru", reversed=True))
		except Exception:
			pass
		try:
			add_search_variant(variants, translit(value, "ru"))
		except Exception:
			pass

	for variant in list(variants):
		words = variant.split()
		mapped_words = [search_word_map.get(word, word) for word in words]
		add_search_variant(variants, " ".join(mapped_words))

		replaced = variant
		for key, value in search_word_map.items():
			if key in replaced:
				replaced = replaced.replace(key, value)
		add_search_variant(variants, replaced)

	for value in list(variants):
		try:
			add_search_variant(variants, translit(value, "ru", reversed=True))
		except Exception:
			pass
		try:
			add_search_variant(variants, translit(value, "ru"))
		except Exception:
			pass

	return variants


def phrase_alias_variants(query):
	search_word_map = get_search_word_map()
	variants = []
	add_search_variant(variants, query)

	alias = search_word_map.get(query)
	if alias and len(alias.split()) > 1:
		add_search_variant(variants, alias)

	for value in list(variants):
		try:
			add_search_variant(variants, translit(value, "ru", reversed=True))
		except Exception:
			pass
		try:
			add_search_variant(variants, translit(value, "ru"))
		except Exception:
			pass

	return [variant for variant in variants if len(variant.split()) > 1]


def get_translation_name(obj):
	return obj.safe_translation_getter("name", any_language=True) or ""


def build_words_query(variants, fields, require_all_words=True):
	query = Q()
	for variant in variants:
		words = [word for word in variant.split() if len(word) >= 2]
		if not words:
			continue

		variant_query = Q()
		for word in words:
			word_query = Q()
			for field in fields:
				word_query |= Q(**{f"{field}__icontains": word})

			if require_all_words:
				variant_query &= word_query
			else:
				variant_query |= word_query

		query |= variant_query
	return query


def score_text(value, variants, weight):
	text = normalize_search_text(value)
	if not text:
		return 0

	text_words = text.split()
	best = 0
	for index, variant in enumerate(variants):
		words = [word for word in variant.split() if word]
		if not words:
			continue

		order_bonus = max(0, 20 - index)
		all_words_match = all(
			word in text_words or any(token.startswith(word) for token in text_words if len(word) >= 3)
			for word in words
		)
		any_word_match = any(
			word in text_words or any(token.startswith(word) for token in text_words if len(word) >= 3)
			for word in words
		)

		if text == variant:
			best = max(best, weight + 90 + order_bonus)
		elif text.startswith(variant):
			best = max(best, weight + 65 + order_bonus)
		elif len(words) > 1 and variant in text:
			best = max(best, weight + 45 + order_bonus)
		elif all_words_match:
			best = max(best, weight + 30 + order_bonus)
		elif any_word_match and len(words) == 1:
			best = max(best, weight + 12 + order_bonus)
		else:
			ratio = SequenceMatcher(None, text, variant).ratio()
			if ratio >= 0.72:
				best = max(best, weight + int(ratio * 25) + order_bonus)
	return best


def strict_multiword_match(value, variants):
	text = normalize_search_text(value)
	if not text:
		return False

	text_words = text.split()
	for variant in variants:
		words = [word for word in variant.split() if word]
		if len(words) < 2:
			continue
		if variant in text:
			return True
		if all(
			word in text_words or any(token.startswith(word) for token in text_words if len(word) >= 3)
			for word in words
		):
			return True
	return False


def unique_by_id(items):
	result = []
	seen = set()
	for item in items:
		if item.id in seen:
			continue
		seen.add(item.id)
		result.append(item)
	return result


def sort_scored(items, scorer, limit):
	scored = []
	for item in unique_by_id(items):
		score = scorer(item)
		if score > 0:
			scored.append((score, item.id, item))
	return [item for score, item_id, item in sorted(scored, key=lambda row: (-row[0], row[1]))[:limit]]


def get_trigram_candidates(query, limit):
	candidates = {
		"products": [],
		"categories": [],
		"brands": [],
	}

	try:
		candidates["products"] = list(
			Product.objects.language(None)
			.select_related("brand", "category")
			.annotate(search_similarity=TrigramSimilarity("translations__name", query))
			.filter(search_similarity__gt=0.08)
			.distinct()[:limit]
		)
	except Exception:
		pass

	try:
		candidates["categories"] = list(
			Category.objects.language(None)
			.annotate(search_similarity=TrigramSimilarity("translations__name", query))
			.filter(search_similarity__gt=0.08)
			.distinct()[:limit]
		)
	except Exception:
		pass

	try:
		candidates["brands"] = list(
			Brand.objects
			.annotate(search_similarity=TrigramSimilarity("name", query))
			.filter(search_similarity__gt=0.08)
			.distinct()[:limit]
		)
	except Exception:
		pass

	return candidates


def run_catalog_search(raw_query, limit=10, full=False):
	query = normalize_search_text(raw_query)
	if not query or len(query.replace(" ", "")) < 3:
		return {
			"products": [],
			"categories": [],
			"brands": [],
		}

	limit = max(1, min(int(limit or 10), 1000))
	candidate_limit = max(limit * 5, 50)
	variants = transliterate_query(query)
	query_word_count = len(query.split())

	if query_word_count > 1:
		variants = phrase_alias_variants(query) or [variant for variant in variants if len(variant.split()) > 1] or [query]

	product_fields = [
		"translations__name",
		"brand__name",
		"category__translations__name",
		"slug",
		"barcode",
	]
	category_fields = ["translations__name", "slug"]
	brand_fields = ["name", "slug"]

	product_query = build_words_query(variants, product_fields, require_all_words=True)
	category_query = build_words_query(variants, category_fields, require_all_words=True)
	brand_query = build_words_query(variants, brand_fields, require_all_words=True)

	if query_word_count == 1:
		product_query |= build_words_query(variants, product_fields, require_all_words=False)
		category_query |= build_words_query(variants, category_fields, require_all_words=False)
		brand_query |= build_words_query(variants, brand_fields, require_all_words=False)

	products = list(
		Product.objects.language(None)
		.select_related("brand", "category")
		.filter(product_query)
		.distinct()[:candidate_limit]
	)
	categories = list(
		Category.objects.language(None)
		.filter(category_query)
		.distinct()[:candidate_limit]
	)
	brands = list(
		Brand.objects
		.filter(brand_query)
		.distinct()[:candidate_limit]
	)

	if full:
		trigram = get_trigram_candidates(query, candidate_limit)
		products.extend(trigram["products"])
		categories.extend(trigram["categories"])
		brands.extend(trigram["brands"])

	if query_word_count > 1:
		products = [
			product for product in products
			if strict_multiword_match(
				" ".join([
					get_translation_name(product),
					product.brand.name if product.brand else "",
					product.slug or "",
				]),
				variants
			)
		]
		categories = [
			category for category in categories
			if strict_multiword_match(
				" ".join([get_translation_name(category), category.slug or ""]),
				variants
			)
		]
		brands = [
			brand for brand in brands
			if strict_multiword_match(" ".join([brand.name or "", brand.slug or ""]), variants)
		]

	def product_score(product):
		score = max(
			score_text(get_translation_name(product), variants, 120),
			score_text(product.brand.name if product.brand else "", variants, 100),
			score_text(get_translation_name(product.category) if product.category else "", variants, 55),
			score_text(product.slug, variants, 75),
			score_text(product.barcode, variants, 80),
		)
		if product.count > 0:
			score += 30
		if product.isRecommended:
			score += 2
		return score

	def category_score(category):
		return max(
			score_text(get_translation_name(category), variants, 90),
			score_text(category.slug, variants, 55),
		)

	def brand_score(brand):
		return max(
			score_text(brand.name, variants, 110),
			score_text(brand.slug, variants, 70),
		)

	return {
		"products": sort_scored(products, product_score, limit),
		"categories": sort_scored(categories, category_score, limit),
		"brands": sort_scored(brands, brand_score, limit),
	}


def log_search_query(raw_query, source, results):
	try:
		SearchQueryLog.objects.create(
			query=str(raw_query or "")[:255],
			normalized_query=normalize_search_text(raw_query)[:255],
			source=source,
			products_count=len(results.get("products", [])),
			categories_count=len(results.get("categories", [])),
			brands_count=len(results.get("brands", [])),
		)
	except Exception:
		pass


class GlobalSearchView(APIView):
	permission_classes = [AllowAny]

	def get(self, request):
		query = request.GET.get("q") or request.GET.get("search", "")
		limit = request.GET.get("limit", 3)
		results = run_catalog_search(query, limit=limit, full=False)
		log_search_query(query, "quick", results)

		return Response({
			"products": ProductSerializer(
				results["products"],
				many=True,
				context={"request": request}
			).data,
			"categories": CategorySerializer(
				results["categories"],
				many=True,
				context={"request": request}
			).data,
			"brands": BrandSerializer(
				results["brands"],
				many=True,
				context={"request": request}
			).data,
		})


class GlobalSearchFullView(APIView):
	permission_classes = [AllowAny]

	def get(self, request):
		query = request.GET.get("q") or request.GET.get("search", "")
		limit = request.GET.get("limit", 10)
		results = run_catalog_search(query, limit=limit, full=True)
		log_search_query(query, "full", results)

		return Response({
			"products": ProductSerializer(results["products"], many=True, context={"request": request}).data,
			"categories": CategorySerializer(results["categories"], many=True, context={"request": request}).data,
			"brands": BrandSerializer(results["brands"], many=True, context={"request": request}).data,
		})

def inspect_cart_items(items, lock_products=False):
    product_ids = {item["product_id"] for item in items}
    variation_ids = {item["variation_id"] for item in items if item.get("variation_id")}
    products_query = Product.objects.filter(id__in=product_ids)
    if lock_products:
        products_query = products_query.select_for_update()
    products = {product.id: product for product in products_query}
    variations = {
        variation.id: variation
        for variation in ProductVariation.objects.filter(id__in=variation_ids)
    }
    requested_quantity = defaultdict(int)
    for item in items:
        requested_quantity[item["product_id"]] += item["quantity"]

    statuses = []
    for item in items:
        product_id = item["product_id"]
        variation_id = item.get("variation_id")
        product = products.get(product_id)
        variation = variations.get(variation_id) if variation_id else None
        reason = None

        if product is None:
            reason = "product_unavailable"
        elif product.count < 1:
            reason = "out_of_stock"
        elif requested_quantity[product_id] > product.count:
            reason = "insufficient_stock"
        elif variation_id and (
            variation is None or variation.product_id != product_id or not variation.is_active
        ):
            reason = "variation_unavailable"

        statuses.append({
            "product_id": product_id,
            "variation_id": variation_id,
            "available": reason is None,
            "available_quantity": product.count if product else 0,
            "price": str(product.discount_price or product.price) if product else None,
            "reason": reason,
        })

    return statuses, products, variations


class CartAvailabilityView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OrderItemCreateSerializer(data=request.data.get("items"), many=True)
        serializer.is_valid(raise_exception=True)
        statuses, _, _ = inspect_cart_items(serializer.validated_data)
        return Response({"items": statuses, "available": all(item["available"] for item in statuses)})


class CreateOrderView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = OrderCreateSerializer
    throttle_classes = [OrderIPThrottle, OrderPhoneThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            statuses, products, variations = inspect_cart_items(data["items"], lock_products=True)
            if not all(item["available"] for item in statuses):
                raise ValidationError({"items": statuses, "detail": "Cart contains unavailable items."})

            total_price = sum(
                (products[item["product_id"]].discount_price or products[item["product_id"]].price)
                * item["quantity"]
                for item in data["items"]
            )
            order = Order.objects.create(
                first_name=data["first_name"],
                phone=data["phone"],
                address=data["address"],
                comment=data.get("comment", ""),
                total_price=total_price,
            )

            for item in data["items"]:
                product = products[item["product_id"]]
                variation = variations.get(item.get("variation_id"))
                price = product.discount_price or product.price
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    variation=variation,
                    product_name=product.safe_translation_getter("name", any_language=True),
                    product_image=product.image,
                    barcode=product.barcode,
                    quantity=item["quantity"],
                    price=price,
                )

            transaction.on_commit(lambda: notify_admins_new_order(order), robust=True)

        return Response(
            {"success": True, "order_id": order.id},
            status=status.HTTP_201_CREATED
        )
