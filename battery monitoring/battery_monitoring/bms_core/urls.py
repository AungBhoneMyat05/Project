from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    BatteryModelViewSet,
    BatteryViewSet,
    BatteryReadingViewSet,
    BatteryAlertViewSet,
    DataUploadBatchViewSet,
    RegisterView,
    BatteryDashboardDataView,
    CurrentUserView,
    AdminUserListCreateView,
    AdminUserDetailView,
    UserManagementViewSet,
    RoleTokenObtainPairView,
)
from bms_core.views import RoleTokenObtainPairView
router = DefaultRouter()
router.register(r'models', BatteryModelViewSet, basename='battery-model')
router.register(r'batteries', BatteryViewSet, basename='battery')
router.register(r'readings', BatteryReadingViewSet, basename='battery-reading')
router.register(r'alerts', BatteryAlertViewSet, basename='battery-alert')
router.register(r'batches', DataUploadBatchViewSet, basename='data-upload-batch')
router.register(r"users", UserManagementViewSet, basename="managed-users")
urlpatterns = [
    path('', include(router.urls)),
    path('auth/register/', RegisterView.as_view(), name='register'),
    path('auth/me/', CurrentUserView.as_view(), name='current-user'),
    path('auth/users/', AdminUserListCreateView.as_view(), name='admin-users'),
    path('auth/users/<int:user_id>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('auth/login/', TokenObtainPairView.as_view(), name='login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('batteries/<int:battery_id>/dashboard/', BatteryDashboardDataView.as_view(), name='battery-dashboard'),
    path("api/v1/token/", RoleTokenObtainPairView.as_view(), name="token_obtain_pair"),
]