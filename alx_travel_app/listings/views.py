from rest_framework import viewsets
from .models import Listing, Booking
from .serializers import ListingSerializer, BookingSerializer
import os
import json
import requests
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import redirect
from django.db import transaction
from .models import Payment
# from .serializers import ReviewSerializer, Review (Add these if you plan to expose Review API later)

class ListingViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows Listings to be viewed, created, updated, or deleted.
    Provides full CRUD functionality for the Listing model.
    """
    queryset = Listing.objects.all().order_by('-created_at')
    serializer_class = ListingSerializer

class BookingViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows Bookings to be viewed, created, updated, or deleted.
    Provides full CRUD functionality for the Booking model.
    """
    queryset = Booking.objects.all().order_by('-created_at')
    serializer_class = BookingSerializer

CHAPA_SECRET_KEY = os.environ.get("CHAPA_SECRET_KEY")
CHAPA_INITIATE_URL = "https://api.chapa.co/v1/transaction/initialize"
CHAPA_VERIFY_URL = "https://api.chapa.co/v1/transaction/verify/"

# Mock function for email confirmation (replace with actual Celery task)
def send_confirmation_email(booking_reference, status):
    print(f"MOCK: Sending email for booking {booking_reference} with status: {status}")
    # Example integration:
    # if status == 'COMPLETED':
    #     send_confirmation_email.delay(booking_reference)

@csrf_exempt
@require_http_methods(["POST"])
def initiate_payment(request):
    """
    API endpoint to initiate payment with Chapa.
    """
    if not CHAPA_SECRET_KEY:
        return JsonResponse({"error": "Chapa API key is not configured."}, status=500)

    try:
        data = json.loads(request.body)
        booking_reference = data.get('booking_reference')
        amount = data.get('amount')
        currency = data.get('currency', 'ETB')
        email = data.get('email', 'test.user@example.com')
        first_name = data.get('first_name', 'Test')
        last_name = data.get('last_name', 'User')

        if not all([booking_reference, amount]):
            return JsonResponse({"error": "Missing booking_reference or amount."}, status=400)

        # 1. Create a unique transaction reference (Chapa requirement)
        tx_ref = f"{booking_reference}-{uuid.uuid4().hex[:8]}"

        # 2. Prepare Chapa payload
        chapa_payload = {
            "amount": amount,
            "currency": currency,
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "tx_ref": tx_ref,
            "callback_url": request.build_absolute_uri('/api/verify-payment/'),
            # You can set a custom return URL here if needed
            "return_url": request.build_absolute_uri('/payment-success/')
        }

        headers = {
            "Authorization": f"Bearer {CHAPA_SECRET_KEY}",
            "Content-Type": "application/json"
        }

        # 3. Call Chapa API to initiate
        response = requests.post(CHAPA_INITIATE_URL, headers=headers, json=chapa_payload)
        response_data = response.json()

        if response.status_code == 200 and response_data.get('status') == 'success':
            checkout_url = response_data['data']['checkout_url']
            chapa_id = response_data['data']['id']

            # 4. Save Pending Payment Record
            with transaction.atomic():
                payment, created = Payment.objects.get_or_create(
                    booking_reference=booking_reference,
                    defaults={
                        'amount': amount,
                        'currency': currency,
                        'chapa_transaction_id': chapa_id,
                        'status': 'PENDING',
                        'checkout_url': checkout_url,
                    }
                )
                if not created and payment.status != 'PENDING':
                    # Handle case where payment was already attempted
                    return JsonResponse({"error": "Payment already initiated or completed."}, status=400)


            return JsonResponse({
                "message": "Payment initiated.",
                "checkout_url": checkout_url,
                "chapa_transaction_id": chapa_id,
            })
        else:
            error_msg = response_data.get('message', 'Unknown error from Chapa.')
            return JsonResponse({"error": f"Chapa initiation failed: {error_msg}"}, status=400)

    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON in request body."}, status=400)
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return JsonResponse({"error": "An internal server error occurred."}, status=500)


@csrf_exempt
@require_http_methods(["GET"]) # Chapa uses a GET request for callback verification
def verify_payment(request):
    """
    API endpoint to verify payment status after Chapa callback.
    It expects the 'trx_ref' (transaction reference) in the query parameters from the Chapa callback.
    """
    tx_ref = request.GET.get('trx_ref')

    if not tx_ref:
        return JsonResponse({"error": "Missing transaction reference (trx_ref)."}, status=400)

    if not CHAPA_SECRET_KEY:
        return JsonResponse({"error": "Chapa API key is not configured."}, status=500)

    # 1. Call Chapa API to verify
    verification_url = f"{CHAPA_VERIFY_URL}{tx_ref}"
    headers = {"Authorization": f"Bearer {CHAPA_SECRET_KEY}"}

    try:
        response = requests.get(verification_url, headers=headers)
        response_data = response.json()

        # 2. Extract verification status
        if response.status_code == 200 and response_data.get('status') == 'success':
            verification_status = response_data['data']['status']
            booking_reference = response_data['data']['meta'].get('booking_reference') # If included in meta

            # 3. Retrieve and Update Payment Record
            try:
                # Since Chapa doesn't always return the original tx_ref in the callback URL
                # but rather their own ID, we must map back to our Payment model.
                # Assuming our 'booking_reference' is the unique value we saved.
                # For this example, let's assume tx_ref is unique enough for lookup.
                # In a real app, you might look up the Payment by chapa_transaction_id.

                # Simple lookup using the transaction reference (which we generated)
                payment = Payment.objects.get(booking_reference__startswith=tx_ref.split('-')[0])

                new_status = 'PENDING'
                if verification_status == 'success':
                    new_status = 'COMPLETED'
                elif verification_status == 'failed':
                    new_status = 'FAILED'

                # Update status
                if payment.status != new_status:
                    payment.status = new_status
                    payment.save(update_fields=['status', 'updated_at'])

                # 4. Handle Post-Payment Actions (e.g., Email Confirmation)
                send_confirmation_email(payment.booking_reference, new_status)

                if new_status == 'COMPLETED':
                    # Redirect user to a successful payment page
                    return redirect('/payment-success-page/?ref=' + payment.booking_reference)
                else:
                    # Redirect user to a failure page
                    return redirect('/payment-failure-page/?ref=' + payment.booking_reference)

            except Payment.DoesNotExist:
                return JsonResponse({"error": f"Payment record not found for transaction reference {tx_ref}"}, status=404)

        else:
            error_msg = response_data.get('message', 'Verification failed or unknown status.')
            return JsonResponse({"error": f"Chapa verification failed: {error_msg}"}, status=400)

    except Exception as e:
        print(f"Verification error: {e}")
        return JsonResponse({"error": "An internal server error occurred during verification."}, status=500)
