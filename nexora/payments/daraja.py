"""
Safaricom M-Pesa Daraja API client.

Handles OAuth access tokens and the Lipa na M-Pesa Online (STK Push) flow,
plus the STK status query endpoint used as a fallback when the callback
does not arrive (e.g. the user closed the phone prompt).

Docs: https://developer.safaricom.co.ke
"""
import base64
from datetime import datetime

import requests
from django.conf import settings


class DarajaError(Exception):
    pass


def base_url():
    if settings.DARAJA_ENVIRONMENT == 'production':
        return 'https://api.safaricom.co.ke'
    return 'https://sandbox.safaricom.co.ke'


def get_access_token():
    url = f'{base_url()}/oauth/v1/generate?grant_type=client_credentials'
    try:
        resp = requests.get(
            url,
            auth=(settings.DARAJA_CONSUMER_KEY, settings.DARAJA_CONSUMER_SECRET),
            timeout=30,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise DarajaError(f'Could not reach Daraja to get an access token: {exc}') from exc
    data = resp.json()
    token = data.get('access_token')
    if not token:
        raise DarajaError(f'Daraja did not return an access token: {data}')
    return token


def format_phone(phone):
    """Normalize Kenyan numbers to 2547XXXXXXXX for the Daraja API."""
    digits = ''.join(c for c in phone if c.isdigit())
    if digits.startswith('+'):
        digits = digits[1:]
    if digits.startswith('0'):
        digits = '254' + digits[1:]
    if len(digits) == 9:
        digits = '254' + digits
    return digits


def is_valid_phone(phone):
    return len(phone) == 12 and phone.startswith('254')


def _timestamp():
    return datetime.now().strftime('%Y%m%d%H%M%S')


def _password(timestamp):
    raw = f'{settings.DARAJA_SHORTCODE}{settings.DARAJA_PASSKEY}{timestamp}'
    return base64.b64encode(raw.encode('utf-8')).decode('utf-8')


def stk_push(phone, amount, account_reference, transaction_desc):
    """
    Initiate an STK Push (Lipa na M-Pesa Online) prompt on the customer's phone.
    Returns Daraja's response dict on success, raises DarajaError otherwise.
    """
    phone = format_phone(phone)
    if not is_valid_phone(phone):
        raise DarajaError('Enter a valid Safaricom number, e.g. 0712345678.')
    timestamp = _timestamp()
    payload = {
        'BusinessShortCode': settings.DARAJA_SHORTCODE,
        'Password': _password(timestamp),
        'Timestamp': timestamp,
        'TransactionType': 'CustomerPayBillOnline',
        'Amount': int(amount),
        'PartyA': phone,
        'PartyB': settings.DARAJA_SHORTCODE,
        'PhoneNumber': phone,
        'CallBackURL': settings.DARAJA_CALLBACK_URL,
        'AccountReference': account_reference[:12],
        'TransactionDesc': transaction_desc[:13],
    }
    try:
        resp = requests.post(
            f'{base_url()}/mpesa/stkpush/v1/processrequest',
            json=payload,
            headers={'Authorization': f'Bearer {get_access_token()}'},
            timeout=30,
        )
    except requests.RequestException as exc:
        raise DarajaError(f'Network error while contacting Daraja: {exc}') from exc
    data = resp.json()
    if resp.status_code == 200 and data.get('ResponseCode') == '0':
        return data
    raise DarajaError(f"{data.get('errorMessage') or data.get('ResponseDescription') or data}")


def query_stk_status(checkout_request_id):
    """
    Query the result of an STK Push (used when the callback never arrived).
    Returns Daraja's response dict; raises DarajaError on transport errors.
    """
    timestamp = _timestamp()
    payload = {
        'BusinessShortCode': settings.DARAJA_SHORTCODE,
        'Password': _password(timestamp),
        'Timestamp': timestamp,
        'CheckoutRequestID': checkout_request_id,
    }
    try:
        resp = requests.post(
            f'{base_url()}/mpesa/stkpushquery/v1/query',
            json=payload,
            headers={'Authorization': f'Bearer {get_access_token()}'},
            timeout=30,
        )
    except requests.RequestException as exc:
        raise DarajaError(f'Network error while contacting Daraja: {exc}') from exc
    data = resp.json()
    if resp.status_code == 200 and data.get('ResponseCode') == '0':
        return data
    raise DarajaError(f"{data.get('errorMessage') or data.get('ResponseDescription') or data}")
