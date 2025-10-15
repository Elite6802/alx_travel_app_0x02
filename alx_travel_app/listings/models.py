from django.db import models

# Create your models here.
from django.db import models
from django.contrib.auth.models import User

# A property available for booking.
class Listing(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='listings')
    title = models.CharField(max_length=200)
    description = models.TextField()
    address = models.CharField(max_length=255)
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    max_guests = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

# A booking made by a user for a specific listing.
class Booking(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings')
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='bookings')
    start_date = models.DateField()
    end_date = models.DateField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Booking of {self.listing.title} by {self.user.username}"

# A review for a listing left by a user.
class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField()  # e.g., 1 to 5
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review for {self.listing.title} by {self.user.username}"


class Payment(models.Model):
    """
    Stores payment-related information for a booking.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELED', 'Canceled'),
    ]

    # Reference used to link payment back to the specific booking (e.g., a Booking ID)
    booking_reference = models.CharField(max_length=100, unique=True, db_index=True,
                                         help_text="Unique reference for the booking.")

    # Chapa's unique identifier for the transaction
    chapa_transaction_id = models.CharField(max_length=255, blank=True, null=True,
                                            help_text="Transaction reference returned by Chapa.")

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=5, default='ETB') # Chapa typically defaults to ETB/USD

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')

    # Optional fields for auditing
    checkout_url = models.URLField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payment for {self.booking_reference} - {self.status}"
