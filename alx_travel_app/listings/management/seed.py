from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from listings.models import Listing, Booking, Review
from decimal import Decimal
import random

class Command(BaseCommand):
    help = 'Seeds the database with sample data for listings, bookings, and reviews.'

    def handle(self, *args, **options):
        # Clean up existing data to prevent duplicates on successive runs
        Listing.objects.all().delete()
        Booking.objects.all().delete()
        Review.objects.all().delete()
        User.objects.filter(is_superuser=False).delete() # Keep superuser for dev

        self.stdout.write(self.style.SUCCESS('Database cleaned. Seeding new data...'))

        # Create a few sample users
        users = []
        for i in range(5):
            user = User.objects.create_user(username=f'user{i}', password='password123')
            users.append(user)
        self.stdout.write(self.style.SUCCESS(f'{len(users)} users created.'))

        # Create 10 sample listings
        listings = []
        for i in range(10):
            owner = random.choice(users)
            listing = Listing.objects.create(
                owner=owner,
                title=f'Cozy Apartment in City {i+1}',
                description=f'A beautiful and cozy apartment in the heart of City {i+1}. Perfect for a getaway.',
                address=f'123 Main St, City {i+1}',
                price_per_night=Decimal(random.randint(50, 200)),
                max_guests=random.randint(1, 6)
            )
            listings.append(listing)
        self.stdout.write(self.style.SUCCESS(f'{len(listings)} listings created.'))

        # Create 20 sample bookings and reviews
        for i in range(20):
            user = random.choice(users)
            listing = random.choice(listings)
            start_date = '2025-10-01'
            end_date = '2025-10-05'
            total_price = listing.price_per_night * 4  # 4 nights

            # Create booking
            Booking.objects.create(
                user=user,
                listing=listing,
                start_date=start_date,
                end_date=end_date,
                total_price=total_price
            )

            # Create review
            Review.objects.create(
                user=user,
                listing=listing,
                rating=random.randint(3, 5),
                comment=f"Had a great stay at '{listing.title}'!"
            )
        self.stdout.write(self.style.SUCCESS('20 bookings and reviews created.'))

        self.stdout.write(self.style.SUCCESS('Database seeding completed successfully!'))