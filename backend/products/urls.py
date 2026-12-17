from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, ProductViewSet, PromotionViewSet, BrandViewSet, ProductImportView, CategoryTreeView, GlobalSearchView, GlobalSearchFullView, CreateOrderView, CartAvailabilityView, CurrentPromotionView, PromotionDetailBySlugView, MobilePushTokenView, AdminPromotionPushView

router = DefaultRouter()
router.register("categories", CategoryViewSet)
router.register("products", ProductViewSet)
router.register("promotions", PromotionViewSet)
router.register("brands", BrandViewSet)



urlpatterns = [
	path("products/search/", GlobalSearchView.as_view(), name='search-global'),
	path("products/search/full", GlobalSearchFullView.as_view(), name='search-full' ),
	path("mobile/push-tokens/", MobilePushTokenView.as_view(), name="mobile-push-tokens"),
	path("mobile/promotions/current/", CurrentPromotionView.as_view(), name="mobile-current-promotion"),
	path("cart/availability/", CartAvailabilityView.as_view(), name="cart-availability"),
	path("promotions/by-slug/<slug:slug>/", PromotionDetailBySlugView.as_view(), name="promotion-detail-by-slug"),
	path("admin/promotions/<int:pk>/send-push/", AdminPromotionPushView.as_view(), name="admin-promotion-send-push"),

    path("", include(router.urls)),
	path("import-product/", ProductImportView.as_view(), name="import-product"),
	path('categories/<int:pk>/tree/', CategoryTreeView.as_view(), name='category-tree'),
	path("orders/create/", CreateOrderView.as_view(), name='order'),
]



