import json
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .daraja import DarajaError, format_phone, is_valid_phone, query_stk_status, stk_push
from .models import Payment, Plan, Subscription


@login_required
def checkout(request, plan_id):
    plan = get_object_or_404(Plan, pk=plan_id)

    user_role = request.user.profile.role

    if plan.audience != user_role:
        messages.error(
            request,
            'This subscription plan is not available for your account type.'
        )
        return redirect('core:index')

    return render(request, 'payments/checkout.html', {'plan': plan})


@login_required
@require_POST
def initiate_stk(request, plan_id):
    """AJAX endpoint: create the subscription + payment and trigger the STK Push."""
    plan = get_object_or_404(Plan, pk=plan_id)

    user_role = request.user.profile.role

    if plan.audience != user_role:
        return JsonResponse({
            'ok': False,
            'error': 'This subscription plan is not available for your account type.'
        }, status=403)

    billing = request.POST.get('billing', Subscription.Billing.MONTHLY)
    if billing not in (Subscription.Billing.MONTHLY, Subscription.Billing.YEARLY):
        billing = Subscription.Billing.MONTHLY
    phone = format_phone(request.POST.get('phone', ''))
    if not is_valid_phone(phone):
        return JsonResponse({'ok': False, 'error': 'Enter a valid Safaricom number, e.g. 0712345678.'}, status=400)

    amount = plan.price_for(billing)
    subscription = Subscription.objects.create(
        user=request.user, plan=plan, billing_cycle=billing,
        amount=amount, status=Subscription.Status.PENDING,
    )
    payment = Payment.objects.create(
        user=request.user, subscription=subscription, plan=plan,
        phone=phone, amount=amount, status=Payment.Status.PENDING,
    )

    if not settings_configured():
        payment.mark_failed(-1, 'Daraja credentials are not configured. Add them to your .env file.')
        return JsonResponse({
            'ok': False,
            'error': 'M-Pesa is not configured yet. Add your Daraja consumer key/secret/passkey to .env.',
        }, status=503)

    try:
        data = stk_push(
            phone=phone,
            amount=amount,
            account_reference=f'NEXUS{plan.pk}',
            transaction_desc=f'Nexus {plan.name}',
        )
    except DarajaError as exc:
        payment.mark_failed(-1, str(exc))
        return JsonResponse({'ok': False, 'error': str(exc)}, status=502)

    payment.merchant_request_id = data.get('MerchantRequestID', '')
    payment.checkout_request_id = data.get('CheckoutRequestID', '')
    payment.save(update_fields=('merchant_request_id', 'checkout_request_id'))

    return JsonResponse({
        'ok': True,
        'checkout_request_id': payment.checkout_request_id,
        'message': 'Check your phone and enter your M-Pesa PIN to complete the payment.',
    })


def settings_configured():
    from django.conf import settings
    return bool(settings.DARAJA_CONSUMER_KEY and settings.DARAJA_CONSUMER_SECRET and settings.DARAJA_PASSKEY)


@login_required
def payment_status(request, checkout_request_id):
    """AJAX polling endpoint used by the checkout page."""
    payment = get_object_or_404(Payment, checkout_request_id=checkout_request_id, user=request.user)
    return JsonResponse({
        'status': payment.status,
        'receipt': payment.mpesa_receipt,
        'description': payment.result_desc,
    })


@login_required
@require_POST
def check_now(request, checkout_request_id):
    """Manually query Daraja when the callback did not arrive (e.g. 1032 timeout)."""
    payment = get_object_or_404(Payment, checkout_request_id=checkout_request_id, user=request.user)
    if payment.status != Payment.Status.PENDING:
        return payment_status(request, checkout_request_id)
    try:
        data = query_stk_status(payment.checkout_request_id)
    except DarajaError as exc:
        return JsonResponse({'ok': False, 'error': str(exc), 'status': payment.status}, status=502)

    result_code = int(data.get('ResultCode', -1))
    items = (data.get('CallbackMetadata') or {}).get('Item') or []
    meta = {i.get('Name'): i.get('Value') for i in items}
    _settle_payment(payment, result_code, data.get('ResultDesc', ''), meta)
    return JsonResponse({
        'ok': True, 'status': payment.status, 'receipt': payment.mpesa_receipt,
        'description': payment.result_desc,
    })


@csrf_exempt
@require_POST
def mpesa_callback(request):
    """Daraja calls this URL when the customer completes/cancels the STK prompt."""
    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'ResultCode': 1, 'ResultDesc': 'Invalid payload'}, status=400)

    cb = (body.get('Body') or {}).get('stkCallback') or {}
    checkout_request_id = cb.get('CheckoutRequestID', '')
    result_code = int(cb.get('ResultCode', -1))
    result_desc = cb.get('ResultDesc', '')
    items = ((cb.get('CallbackMetadata') or {}).get('Item')) or []
    meta = {i.get('Name'): i.get('Value') for i in items}

    payment = Payment.objects.filter(checkout_request_id=checkout_request_id).first()
    if payment:
        _settle_payment(payment, result_code, result_desc, meta)

    # Always acknowledge so Safaricom stops retrying.
    return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Accepted'})


def _settle_payment(payment, result_code, result_desc, meta):
    if result_code == 0:
        receipt = meta.get('MpesaReceiptNumber', '')
        raw_date = str(meta.get('TransactionDate', ''))
        txn_date = None
        try:
            txn_date = datetime.strptime(raw_date, '%Y%m%d%H%M%S')
        except ValueError:
            pass
        payment.mark_success(receipt, result_desc, txn_date)
    else:
        payment.mark_failed(result_code, result_desc)


@login_required
def payment_history(request):
    payments = request.user.payments.select_related('plan')
    return render(request, 'payments/history.html', {'payments': payments})


@login_required
def cancel_subscription(request, pk):
    subscription = get_object_or_404(Subscription, pk=pk, user=request.user)
    if subscription.status == Subscription.Status.PENDING:
        subscription.status = Subscription.Status.CANCELLED
        subscription.save(update_fields=('status',))
        messages.info(request, 'Pending subscription cancelled.')
    return redirect('core:dashboard')
