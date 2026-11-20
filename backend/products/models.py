from django.db import models
from parler.models import TranslatableModel, TranslatedFields
from slugify import slugify
from django.core.exceptions import ValidationError


from ckeditor.fields import RichTextField


def get_translated_value(obj, field_name, fallback=""):
	try:
		value = obj.safe_translation_getter(field_name, any_language=True)
		if value:
			return value
	except (AttributeError, ValueError):
		pass

	try:
		for translation in obj.translations.all():
			value = getattr(translation, field_name, None)
			if value:
				return value
	except Exception:
		pass

	return fallback


class Category(TranslatableModel):
	translations = TranslatedFields(
		name=models.CharField(max_length=255, verbose_name="Имя категории", help_text="Например: Косметика, Для губ, Помада")
	)

	parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children", verbose_name="Родительская Категория", help_text="Если категория верхнего уровня, оставьте поле пустым")
	slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Слаг (URL)", help_text="Оставьте это поле пустым!! Оно будет создано автоматически из имени категории")

	class Meta:
		verbose_name = "Категория"
		verbose_name_plural = "Категории"
		
	def clean(self):
		"""
		Проверяем, чтобы не было циклов в дереве категорий
		"""
		parent = self.parent
		while parent:
			if parent == self:
				raise ValidationError("Нельзя сделать категорию родителем самой себя или её потомка!")
			parent = parent.parent

	def save(self, *args, **kwargs):
		# Вызов проверки циклов
		self.full_clean()

		# Генерация уникального slug
		if not self.slug:
			base_slug =  slugify(get_translated_value(self, "name", ""))
			slug = base_slug
			counter = 1
			while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
				slug = f"{base_slug}-{counter}"
				counter += 1
			self.slug = slug

		super().save(*args, **kwargs)	
        

	def __str__(self):
		return get_translated_value(self, "name", "No name")



class Brand(models.Model):
    name = models.CharField(
        max_length=255,
        help_text="Например: Chanel, Dior, Gucci",
        verbose_name="Имя бренда"
    )

    logo = models.ImageField(
        upload_to="brands/%Y/%m/%d/",
        null=True,
        blank=True,
        help_text="Логотип бренда",
        verbose_name="Логотип бренда"
    )

    slug = models.SlugField(
        unique=False,
        blank=True,
        null=True,
        verbose_name="Слаг (URL)",
        help_text="Оставьте это поле пустым!! Оно будет создано автоматически из имени бренда"
    )

    class Meta:
        verbose_name = "Бренд"
        verbose_name_plural = "Бренды"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name or "") or "brand"
            slug = base_slug
            counter = 1
            while Brand.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name or "No name"



class Product(TranslatableModel):
	barcode = models.CharField(max_length=255, unique=True, verbose_name="Бар код", help_text='Бар код с склада')  # уникальный с склада


	translations = TranslatedFields(
		name=models.CharField(max_length=255, verbose_name="Имя товара", help_text="Например: Помада Rouge Allure (получаю с склада)"),
		description=RichTextField(blank=True, null=True, verbose_name="Описание товара", help_text="Опишите тоар, его особенности, состав"),
	)
	
	category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Категория", help_text="Выберите категорию товара")
	brand = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Бренд", help_text="Выберите бренд товара")
	price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Цена", help_text="Напишите Цену без скидки")
	isRecommended = models.BooleanField(default=False, verbose_name="Рекомендуемый товар", help_text="Отметьте, если товар рекомендуется")
	isNew = models.BooleanField(default=False, verbose_name="Новинка", help_text="Показывать товар в новинках")
	isOnSale = models.BooleanField(
		default=False,
		verbose_name="Акционный товар",
		help_text="Отметьте, если товар участвует в акции"
	)
	discount_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Скидочная цена", help_text='Напишите Скидочную цену')  # акция
	image = models.ImageField(upload_to="products/%Y/%m/%d/", null=True, blank=True, verbose_name="Фото товара", help_text="Выберите Фото товара")
	count = models.PositiveIntegerField(default=0, verbose_name="Количество на складе", help_text='Колчиество товаров с склада')  # количество на складе
	created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания",null=True, blank=True,)
	updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления",null=True, blank=True,)
	slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Слаг (URL)", help_text="Оставьте это поле пустым!! Оно будет создано автоматически из имени товара")

	class Meta:
		verbose_name = "Товар"
		verbose_name_plural = "Товары"
		indexes = [
			models.Index(fields=["category", "discount_price"], name="product_cat_discount_idx"),
		]

	def save(self, *args, **kwargs):
        # Если нет pk, сначала сохраняем, чтобы был pk
		if not self.pk:
			super().save(*args, **kwargs)


		# Генерация уникального slug
		if not self.slug:
			base_slug = slugify(get_translated_value(self, "name", ""))
			slug = base_slug
			counter = 1
			while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
				slug = f"{base_slug}-{counter}"
				counter += 1
			self.slug = slug

		super().save(*args, **kwargs)
	

	def __str__(self):
		return get_translated_value(self, "name", "No name")


# Модель для галереи
class ProductGallery(models.Model):
	product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="gallery")
	image = models.ImageField(upload_to="products/gallery/%Y/%m/%d/" , verbose_name="Фото товара", help_text="Выберите Фото для галереи товара")
	alt_text = models.CharField(max_length=255, blank=True, null=True, verbose_name="Seo текст(необязательно)", help_text="Добавьте Seo текст(необязательно)")

	class Meta:
		verbose_name = "Фото товара"
		verbose_name_plural = "Галерея товара"

	def __str__(self):
		return f"Фото #{self.id} (product_id={self.product_id})"



class Promotion(TranslatableModel):
    LINK_AUTO = "auto"
    LINK_CUSTOM = "custom"
    LINK_CATEGORY = "category"
    LINK_PRODUCTS = "products"

    LINK_TYPE_CHOICES = (
        (LINK_AUTO, "Auto"),
        (LINK_CUSTOM, "Custom URL"),
        (LINK_CATEGORY, "Category/filter page"),
        (LINK_PRODUCTS, "Selected products page"),
    )

    """Акции/баннеры"""
    translations = TranslatedFields(
        title=models.CharField(max_length=255, verbose_name="Название акции", help_text="Например: Летняя распродажа"),
        description=RichTextField(blank=True, null=True, verbose_name="Описание акции", help_text="Опишите акцию, условия"),
    )
    image = models.ImageField(upload_to="promotions/%Y/%m/%d/", null=True, blank=True, verbose_name="Фото акции", help_text="Выберите Фото акции/баннера")
    slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Slug")
    link_type = models.CharField(
        max_length=20,
        choices=LINK_TYPE_CHOICES,
        default=LINK_AUTO,
        verbose_name="Тип ссылки",
    )
    target_category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="promotions",
        verbose_name="Категория для перехода",
        help_text="Если выбрать категорию, баннер откроет список товаров этой категории",
    )
    discount_only = models.BooleanField(
        default=False,
        verbose_name="Только товары со скидкой",
        help_text="Если включено, баннер откроет только товары с discount_price",
    )
    custom_url = models.CharField(
        max_length=500,
        blank=True,
        verbose_name="Ручная ссылка",
        help_text="Например: /sale?category=5&has_discount=true. Если заполнена, используется она",
    )
    products = models.ManyToManyField(
        Product,
        blank=True,
        related_name="promotions",
        verbose_name="Товары акции",
    )
    active = models.BooleanField(default=True, verbose_name="Активна ли акция?", help_text="Если акция не активна, она не будет отображаться на сайте")

    class Meta:
        verbose_name = "Акция"
        verbose_name_plural = "Акции"

    def __str__(self):
        return get_translated_value(self, "title", "No name")

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(get_translated_value(self, "title", "promotion"))
            base_slug = base_slug or "promotion"
            slug = base_slug
            counter = 1
            while Promotion.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug

        super().save(*args, **kwargs)

    def get_link(self):
        if self.link_type == self.LINK_CUSTOM and self.custom_url:
            return self.custom_url

        if self.link_type == self.LINK_PRODUCTS:
            return f"/promotions/{self.slug}" if self.slug else ""

        if self.link_type == self.LINK_AUTO and self.pk and self.products.exists():
            return f"/promotions/{self.slug}" if self.slug else ""

        params = []
        if self.link_type in (self.LINK_AUTO, self.LINK_CATEGORY) and self.target_category_id:
            params.append(f"category={self.target_category_id}")
        if self.link_type in (self.LINK_AUTO, self.LINK_CATEGORY) and self.discount_only:
            params.append("has_discount=true")

        if params:
            return f"/sale?{'&'.join(params)}"

        if self.link_type == self.LINK_AUTO:
            if self.custom_url:
                return self.custom_url

        return ""



class VariationType(models.Model):
    code = models.CharField(
        max_length=50,
        unique=True,
        help_text="color, scent, size"
    )
    name = models.CharField(
        max_length=100,
        verbose_name="Название"
    )

    class Meta:
        verbose_name = "Тип вариации"
        verbose_name_plural = "Типы вариаций"

    def __str__(self):
        return self.name


class ProductVariation(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="variations"
    )

    variation_type = models.ForeignKey(
        VariationType,
        on_delete=models.CASCADE,
        related_name="variations"
    )

    value = models.CharField(
        max_length=100,
        verbose_name="Значение вариации"
    )

    color_hex = models.CharField(
        max_length=7,
        blank=True,
        null=True,
        help_text="Для цветов #FFFFFF"
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("product", "variation_type", "value")
        verbose_name = "Вариация товара"
        verbose_name_plural = "Вариации товара"

    def __str__(self):
        product_name = "No product"
        if self.product_id:
            try:
                product_name = get_translated_value(self.product, "name", f"Product #{self.product_id}")
            except Product.DoesNotExist:
                product_name = f"Product #{self.product_id}"
        variation_type = self.variation_type.name if self.variation_type_id else "Variation"
        return f"{product_name} — {variation_type}: {self.value}"


class ProductVariationImage(models.Model):
    variation = models.ForeignKey(
        ProductVariation,
        on_delete=models.CASCADE,
        related_name="gallery"
    )

    image = models.ImageField(
        upload_to="products/variations/%Y/%m/%d/"
    )

    alt_text = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    class Meta:
        verbose_name = "Фото вариации"
        verbose_name_plural = "Галерея вариации"

    def __str__(self):
        if not self.variation_id:
            return f"Variation image #{self.id}"
        variation_type = self.variation.variation_type.name if self.variation.variation_type_id else "Variation"
        return f"{variation_type}: {self.variation.value}"



class Order(models.Model):
    first_name = models.CharField(max_length=100, verbose_name="Имя")
    phone = models.CharField(max_length=30, verbose_name="Телефон")
    address = models.TextField(verbose_name="Адрес")
    comment = models.TextField(blank=True, null=True, verbose_name="Комментарий")

    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Общая сумма"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"

    def __str__(self):
        return f"Заказ #{self.id} — {self.phone}"


class OrderItem(models.Model):
	order = models.ForeignKey(
		Order,
		related_name="items",
		on_delete=models.CASCADE,
		verbose_name="Заказ"
	)

	product = models.ForeignKey(
		Product,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		verbose_name="Товар"
	)

	variation = models.ForeignKey(
		ProductVariation,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		verbose_name="Вариация"
	)

	product_name = models.CharField(
		max_length=255,
		verbose_name="Название товара"
	)

	product_image = models.ImageField(
		upload_to="orders/products/",
		null=True,
		blank=True,
		verbose_name="Изображение товара"
	)

	barcode = models.CharField(
		max_length=255,
		verbose_name="Бар код"
	)

	quantity = models.PositiveIntegerField(
		default=1,
		verbose_name="Количество"
	)

	price = models.DecimalField(
		max_digits=10,
		decimal_places=2,
		verbose_name="Цена за единицу"
	)

class SearchAlias(models.Model):
	term = models.CharField(max_length=255, unique=True)
	aliases = models.TextField(blank=True, help_text="Comma or line separated search variants")
	active = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		verbose_name = "Search alias"
		verbose_name_plural = "Search aliases"
		ordering = ("term",)

	def __str__(self):
		return self.term


class SearchQueryLog(models.Model):
	query = models.CharField(max_length=255)
	normalized_query = models.CharField(max_length=255, blank=True)
	source = models.CharField(max_length=20, blank=True)
	products_count = models.PositiveIntegerField(default=0)
	categories_count = models.PositiveIntegerField(default=0)
	brands_count = models.PositiveIntegerField(default=0)
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		verbose_name = "Search query log"
		verbose_name_plural = "Search query logs"
		ordering = ("-created_at",)

	def __str__(self):
		return self.query


class WebPushSubscription(models.Model):
	user = models.ForeignKey(
		"auth.User",
		on_delete=models.CASCADE,
		related_name="web_push_subscriptions"
	)
	endpoint = models.TextField(unique=True)
	p256dh = models.TextField()
	auth = models.TextField()
	user_agent = models.TextField(blank=True)
	is_active = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		verbose_name = "Web push subscription"
		verbose_name_plural = "Web push subscriptions"
		ordering = ("-updated_at",)

	def __str__(self):
		return f"{self.user} - {self.endpoint[:40]}"


class MobilePushToken(models.Model):
	PROVIDER_EXPO = "expo"
	PLATFORM_IOS = "ios"
	PLATFORM_ANDROID = "android"

	PROVIDER_CHOICES = (
		(PROVIDER_EXPO, "Expo"),
	)
	PLATFORM_CHOICES = (
		(PLATFORM_IOS, "iOS"),
		(PLATFORM_ANDROID, "Android"),
	)

	user = models.ForeignKey(
		"auth.User",
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="mobile_push_tokens"
	)
	session_id = models.CharField(max_length=255, blank=True)
	token = models.TextField(unique=True)
	provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default=PROVIDER_EXPO)
	platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
	device_id = models.CharField(max_length=255, blank=True)
	device_name = models.CharField(max_length=255, blank=True)
	app_version = models.CharField(max_length=50, blank=True)
	permission_status = models.CharField(max_length=30, blank=True)
	locale = models.CharField(max_length=20, blank=True)
	timezone = models.CharField(max_length=100, blank=True)
	is_active = models.BooleanField(default=True)
	last_seen_at = models.DateTimeField(null=True, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		verbose_name = "Mobile push token"
		verbose_name_plural = "Mobile push tokens"
		ordering = ("-updated_at",)
		indexes = [
			models.Index(fields=("is_active", "provider")),
			models.Index(fields=("user", "is_active")),
		]

	def __str__(self):
		owner = self.user or self.session_id or "anonymous"
		return f"{owner} - {self.platform} - {self.token[:24]}"


class PushCampaign(models.Model):
	STATUS_PENDING = "pending"
	STATUS_SENT = "sent"
	STATUS_FAILED = "failed"
	STATUS_PARTIAL = "partial"

	STATUS_CHOICES = (
		(STATUS_PENDING, "Pending"),
		(STATUS_SENT, "Sent"),
		(STATUS_FAILED, "Failed"),
		(STATUS_PARTIAL, "Partial"),
	)

	promotion = models.ForeignKey(
		Promotion,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="push_campaigns"
	)
	title = models.CharField(max_length=255)
	body = models.TextField()
	status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
	total_tokens = models.PositiveIntegerField(default=0)
	success_count = models.PositiveIntegerField(default=0)
	failure_count = models.PositiveIntegerField(default=0)
	error_message = models.TextField(blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	sent_at = models.DateTimeField(null=True, blank=True)

	class Meta:
		verbose_name = "Push campaign"
		verbose_name_plural = "Push campaigns"
		ordering = ("-created_at",)

	def __str__(self):
		return f"{self.title} ({self.status})"
