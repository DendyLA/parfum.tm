from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.filters import OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend
from slugify import slugify
import json
from django.utils.translation import gettext_lazy as _
from .filters import ProductFilter
from django.db.models import Case, When, F, Value, IntegerField, Q, DecimalField
from django.contrib.postgres.search import TrigramSimilarity
from rest_framework.decorators import api_view
from collections import defaultdict
from django.shortcuts import get_object_or_404
from rest_framework.generics import GenericAPIView

from .models import Category, Product, Promotion, Brand, Order, OrderItem, ProductVariation
from .serializers import CategorySerializer, ProductSerializer, PromotionSerializer, BrandSerializer, CategoryTreeSerializer, OrderCreateSerializer
from .permissions import IsWarehouseUser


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
    queryset = Promotion.objects.all()
    serializer_class = PromotionSerializer
    permission_classes = [AllowAny]
     # Добавляем фильтры
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = {
        'active': ['exact'],  # фильтр по полю active
    }


class BrandViewSet(ReadOnlyModelViewSet):
	queryset = Brand.objects.all()
	serializer_class = BrandSerializer
	permission_classes = [AllowAny]
	lookup_field = 'slug'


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
    """
    Принимает массив товаров от склада в формате:
    {
      "rows": [
        {
          "goods_id": "...",
          "count_goods": "...",
          "price": "...",
          "discount_price": "...",
          "code": "...",
          "name": "...",
          "barcode": "..."
        },
        ...
      ]
    }
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        rows = data.get("rows")
        if not rows or not isinstance(rows, list):
            return Response({"error": "Ожидается поле 'rows' с массивом товаров"}, status=400)

        results = []

        for item in rows:
            barcode = item.get("barcode") or item.get("code")
            name = item.get("name")
            count_goods = item.get("count_goods")
            price = item.get("price")
            discount_price = item.get("discount_price")

            # Приводим числа к правильному типу
            try:
                count_goods = int(count_goods)
                price = float(str(price).replace(",", "."))
                if discount_price is not None:
                    discount_price = float(str(discount_price).replace(",", "."))
            except (ValueError, TypeError):
                results.append({"barcode": barcode, "name": name, "error": "Неправильный формат числовых полей"})
                continue

            if discount_price in (0, price):
                discount_price = None

            if not barcode or not name or count_goods is None or price is None:
                results.append({"barcode": barcode, "name": name, "error": "Поля barcode/code, name, count_goods и price обязательны"})
                continue

            try:
                product = Product.objects.get(barcode=barcode)
                product.set_current_language("ru")
                updated = False

                if product.safe_translation_getter("name") != name:
                    product.name = name
                    updated = True
                if product.count != count_goods:
                    product.count = count_goods
                    updated = True
                if product.price != price:
                    product.price = price
                    updated = True
                if discount_price is not None and product.discount_price != discount_price:
                    product.discount_price = discount_price
                    updated = True
                elif discount_price is None and product.discount_price is not None:
                    product.discount_price = None
                    updated = True

                if updated:
                    base_slug = slugify(product.name)[:45]
                    slug = base_slug
                    counter = 1
                    while Product.objects.filter(slug=slug).exclude(pk=product.pk).exists():
                        slug = f"{base_slug}-{counter}"
                        counter += 1
                    product.slug = slug
                    product.save()

                results.append({"barcode": barcode, "created": False, "product_id": product.id})

            except Product.DoesNotExist:
                try:
                    product = Product(
                        barcode=barcode,
                        count=count_goods,
                        price=price,
                        discount_price=discount_price
                    )
                    product.save()
                    product.set_current_language("ru")
                    product.name = name

                    base_slug = slugify(name)[:45]
                    slug = base_slug
                    counter = 1
                    while Product.objects.filter(slug=slug).exclude(pk=product.pk).exists():
                        slug = f"{base_slug}-{counter}"
                        counter += 1
                    product.slug = slug
                    product.save()

                    results.append({"barcode": barcode, "created": True, "product_id": product.id})

                except Exception as e:
                    results.append({"barcode": barcode, "name": name, "error": f"Ошибка при создании: {str(e)}"})
                    continue

            except Exception as e:
                results.append({"barcode": barcode, "name": name, "error": f"Ошибка при обновлении: {str(e)}"})
                continue

        return Response({"results": results}, status=200)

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


def transliterate_query(query):
	query = query.strip()
	variants = [query]

	# транслит ru → lat
	try:
		lat = translit(query, 'ru', reversed=True)
		if lat != query:
			variants.append(lat)
	except:
		pass

	# транслит lat → ru
	try:
		ru = translit(query, 'ru')
		if ru != query:
			variants.append(ru)
	except:
		pass

    # замена слов по словарю
	words = query.lower().split()
	mapped_words = [WORD_MAP.get(w, w) for w in words]
	if mapped_words != words:
		mapped = ' '.join(mapped_words)
		variants.append(mapped)
		try:
			lat2 = translit(mapped, 'ru', reversed=True)
			if lat2 not in variants:
				variants.append(lat2)
		except:
			pass

    # замена многословных фраз из словаря
	query_lower = query.lower()
	for key, value in WORD_MAP.items():
		if ' ' in key and key in query_lower:
			replaced = query_lower.replace(key, value)
			if replaced not in variants:
				variants.append(replaced)
				try:
					lat3 = translit(replaced, 'ru', reversed=True)
					if lat3 not in variants:
						variants.append(lat3)
				except:
					pass

	return list(set(v.strip() for v in variants if v and v.strip()))


class GlobalSearchView(APIView):
	permission_classes = [AllowAny]

	MIN_QUERY_LENGTH = 3

	def get(self, request):
		query = (request.GET.get("q") or request.GET.get("search") or "").strip()
		limit = int(request.GET.get("limit", 3))

		# 🚨 защита от поиска по 1 символу
		if not query or len(query.replace(' ', '')) < self.MIN_QUERY_LENGTH:
			return Response({
				"products": [],
				"categories": [],
				"brands": []
			})

		all_variants = transliterate_query(query)

		# ========================
		# PRODUCTS
		# ========================
		def search_products():
			qs = Product.objects.language(None)

			# AND поиск
			for variant in all_variants:
				words = variant.lower().split()

				q = Q()
				for word in words:
					q &= Q(translations__name__icontains=word)

				results = list(
					qs.filter(q)
					.distinct()[:limit]
				)

				if results:
					return results

			# OR fallback
			for variant in all_variants:
				words = [w for w in variant.lower().split() if len(w) > 3]  # только слова длиннее 3 символов
				if not words:
					continue
				q = Q()
				for word in words:
					q |= Q(translations__name__icontains=word)
				results = list(qs.filter(q).distinct()[:limit])
				if results:
					return results

			return []

		# ========================
		# BRANDS
		# ========================
		def search_brands():
			qs = Brand.objects.all()

			# AND поиск
			for variant in all_variants:
				words = variant.lower().split()

				q = Q()
				for word in words:
					q &= Q(name__icontains=word)

				results = list(
					qs.filter(q)
					.distinct()[:limit]
				)

				if results:
					return results

			# OR fallback
			for variant in all_variants:
				words = [w for w in variant.lower().split() if len(w) > 3]  # только слова длиннее 3 символов
				if not words:
					continue
				q = Q()
				for word in words:
					q |= Q(translations__name__icontains=word)
				results = list(qs.filter(q).distinct()[:limit])
				if results:
					return results

			return []

		# ========================
		# CATEGORIES
		# ========================
		def search_categories():
			qs = Category.objects.language(None)

			# AND поиск
			for variant in all_variants:
				words = variant.lower().split()

				q = Q()
				for word in words:
					q &= Q(translations__name__icontains=word)

				results = list(
					qs.filter(q).distinct()
				)

				if results:
					return results

			# OR fallback
			for variant in all_variants:
				words = [w for w in variant.lower().split() if len(w) > 3]  # только слова длиннее 3 символов
				if not words:
					continue
				q = Q()
				for word in words:
					q |= Q(translations__name__icontains=word)
				results = list(qs.filter(q).distinct()[:limit])
				if results:
					return results

			return []

		# ========================
		# SEARCH
		# ========================
		exact_products = search_products()
		exact_brands = search_brands()
		categories_list = search_categories()

		# ========================
		# CATEGORY TREE
		# ========================
		categories_final = []

		parent_ids = [
			c.id for c in categories_list
			if c.parent_id is None
		]

		child_parent_ids = [
			c.parent_id for c in categories_list
			if c.parent_id is not None
		]

		if parent_ids:
			parents_qs = Category.objects.filter(
				id__in=parent_ids
			)
		else:
			parents_qs = Category.objects.filter(
				id__in=child_parent_ids
			)

		children = Category.objects.filter(
			parent__in=parents_qs
		)

		for parent in parents_qs[:limit]:
			parent_children = children.filter(
				parent=parent
			)[:limit]

			parent_data = CategorySerializer(parent).data

			parent_data["children"] = CategorySerializer(
				parent_children,
				many=True
			).data

			categories_final.append(parent_data)

		return Response({
			"products": ProductSerializer(
				exact_products,
				many=True,
				context={"request": request}
			).data,

			"categories": categories_final,

			"brands": BrandSerializer(
				exact_brands,
				many=True,
				context={"request": request}
			).data,
		})
    


class GlobalSearchFullView(APIView):
    """
    Полный поиск с поддержкой триграмм и более точного релевантного порядка.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        query = request.GET.get("q") or request.GET.get("search", "")
        query = query.strip()
        lang = request.GET.get("lang", "ru")
        limit = int(request.GET.get("limit", 10))

        if not query:
            return Response({"products": [], "categories": [], "brands": []})

        # --- Категории ---
        categories = Category.objects.language(lang).annotate(
            similarity=TrigramSimilarity(f"translations__{lang}__name", query)
        ).annotate(
            relevance=F("similarity")
        ).filter(
            Q(translations__name__icontains=query) | Q(similarity__gt=0.05)
        ).distinct().order_by("-relevance")[:limit]

        # --- Бренды ---
        brands = Brand.objects.annotate(
            similarity=TrigramSimilarity("name", query)
        ).annotate(
            relevance=F("similarity")
        ).filter(
            Q(name__icontains=query) | Q(similarity__gt=0.05)
        ).order_by("-relevance")[:limit]

        # --- Товары ---
        products = Product.objects.language(lang).annotate(
            similarity=TrigramSimilarity(f"translations__{lang}__name", query)
        ).annotate(
            relevance=F("similarity")
        ).filter(
            Q(translations__name__icontains=query) |
            Q(slug__icontains=query) |
            Q(similarity__gt=0.05)
        ).distinct().order_by("-relevance")[:limit]

        return Response({
            "products": ProductSerializer(products, many=True).data,
            "categories": CategorySerializer(categories, many=True).data,
            "brands": BrandSerializer(brands, many=True).data,
        })
    
	

class CreateOrderView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = OrderCreateSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        order = Order.objects.create(
            first_name=data["first_name"],
            phone=data["phone"],
            address=data["address"],
            comment=data.get("comment", ""),
            total_price=data["total_price"],
        )

        for item in data["items"]:
            product = get_object_or_404(Product, id=item["product_id"])

            variation = None
            if item.get("variation_id"):
                variation = get_object_or_404(
                    ProductVariation,
                    id=item["variation_id"],
                    product=product
                )

            price = product.discount_price or product.price  # ✅ ВАЖНО

            OrderItem.objects.create(
                order=order,
                product=product,
                variation=variation,
                product_name=product.safe_translation_getter(
                    "name", any_language=True
                ),
                product_image=product.image,
                barcode=product.barcode,
                quantity=item["quantity"],
                price=price,
            )

        return Response(
            {"success": True, "order_id": order.id},
            status=status.HTTP_201_CREATED
        )