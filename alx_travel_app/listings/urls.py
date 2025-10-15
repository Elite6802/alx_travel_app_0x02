from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ListingViewSet, BookingViewSet

# Create a router instance
router = DefaultRouter()

# Register ViewSets. The first argument is the URL prefix.
# This creates /listings/ and /bookings/ endpoints.
router.register(r'listings', ListingViewSet)
router.register(r'bookings', BookingViewSet)

urlpatterns = [
    # Include the router's URLs.
    path('', include(router.urls)),
]