from django.db.models import Case, DecimalField, F, When
from django_filters import rest_framework as filters

from .models import Category, Product


class ProductFilter(filters.FilterSet):
	barcode = filters.CharFilter(field_name="barcode", lookup_expr="exact")
	category = filters.NumberFilter(method="filter_category_tree")
	min_price = filters.NumberFilter(method="filter_min_price")
	max_price = filters.NumberFilter(method="filter_max_price")
	has_discount = filters.BooleanFilter(method="filter_has_discount")
	is_new = filters.BooleanFilter(field_name="isNew")
	isNew = filters.BooleanFilter(field_name="isNew")
	is_recommended = filters.BooleanFilter(field_name="isRecommended")
	isRecommended = filters.BooleanFilter(field_name="isRecommended")
	in_stock = filters.BooleanFilter(method="filter_in_stock")
	on_sale = filters.BooleanFilter(field_name="isOnSale")
	isOnSale = filters.BooleanFilter(field_name="isOnSale")

	class Meta:
		model = Product
		fields = [
			"category",
			"brand",
			"barcode",
			"is_new",
			"isNew",
			"is_recommended",
			"isRecommended",
			"in_stock",
			"on_sale",
			"isOnSale",
			"has_discount",
		]

	def annotate_effective_price(self, queryset):
		return queryset.annotate(
			effective_price=Case(
				When(discount_price__isnull=False, then=F("discount_price")),
				default=F("price"),
				output_field=DecimalField(max_digits=10, decimal_places=2),
			)
		)

	def filter_min_price(self, queryset, name, value):
		queryset = self.annotate_effective_price(queryset)
		return queryset.filter(effective_price__gte=value)

	def filter_max_price(self, queryset, name, value):
		queryset = self.annotate_effective_price(queryset)
		return queryset.filter(effective_price__lte=value)

	def filter_has_discount(self, queryset, name, value):
		if value:
			return queryset.filter(discount_price__isnull=False)
		return queryset

	def filter_category_tree(self, queryset, name, value):
		try:
			root = Category.objects.get(id=value)
		except (Category.DoesNotExist, TypeError, ValueError):
			return queryset.none()

		category_ids = [root.id]
		queue = [root.id]

		while queue:
			child_ids = list(
				Category.objects.filter(parent_id__in=queue).values_list("id", flat=True)
			)
			if not child_ids:
				break
			category_ids.extend(child_ids)
			queue = child_ids

		return queryset.filter(category_id__in=category_ids)

	def filter_in_stock(self, queryset, name, value):
		if value:
			return queryset.filter(count__gt=0)
		return queryset.filter(count__lte=0)
