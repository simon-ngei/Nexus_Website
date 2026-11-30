# Nexus — Connect. Grow. Succeed.

A professional networking platform (like a mini LinkedIn) built with Django,
Bootstrap 5 and Safaricom **M-Pesa Daraja (STK Push)** payments.

## Features

- **Landing page** — hero, features, how-it-works, opportunities preview, FAQ (your `index.html`, fully wired to Django)
- **Accounts** — register as *Professional* or *Employer*, login/logout, profile editing (avatar, title, company, bio)
- **Jobs** — employers post opportunities; professionals browse, search, filter and apply with cover letter + CV upload
- **Dashboard** — profile, applications (or posted jobs + received applications for employers), membership status
- **Memberships** — Explorer / Professional / Employer plans (from your design), monthly or yearly
- **M-Pesa integration** — STK Push checkout: phone prompt → PIN → callback → subscription activated instantly
  - Payment history with M-Pesa receipts
  - Automatic fallback: "check now" button queries Daraja when the callback is slow/times out
  - Sandbox + production support

## Tech stack

- Python 3.11+, Django 5, SQLite (swap for PostgreSQL in production)
- Bootstrap 5.3, Bootstrap Icons, Google Fonts (Bricolage Grotesque + Figtree)
- `requests` for the Daraja API

## Quick start

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Optional: load env vars from .env (see .env.example)
cp .env.example .env              # fill in your Daraja credentials

python manage.py migrate
python manage.py seed_data        # creates plans, demo employer & jobs
python manage.py createsuperuser  # for the admin panel
python manage.py runserver
```

Open http://127.0.0.1:8000 — the site works end-to-end even **before** you add
M-Pesa keys (payments will report a clear "not configured" message).

## M-Pesa (Daraja) setup

1. Create an app at <https://developer.safaricom.co.ke> and get your
   **Consumer Key** and **Consumer Secret** (sandbox).
2. For sandbox, use Lipa na M-Pesa **Shortcode 174379** with the **Lipa Na
   Mpesa Online Passkey** published on the Daraja portal test-credentials page.
3. The callback URL must be **publicly reachable HTTPS**. For local testing, tunnel with ngrok:

   ```bash
   ngrok http 8000
   ```

   then set in `.env`:

   ```bash
   DARAJA_CONSUMER_KEY=your_key
   DARAJA_CONSUMER_SECRET=your_secret
   DARAJA_SHORTCODE=174379
   DARAJA_PASSKEY=your_sandbox_passkey
   DARAJA_CALLBACK_URL=https://<your-ngrok-id>.ngrok-free.app/payments/callback/
   DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,.ngrok-free.app
   ```

4. Test with sandbox number **254708374149** and any PIN on the simulator.

### How a payment flows

1. User picks a plan → checkout page → enters M-Pesa number → clicks **Pay with M-Pesa**
2. `POST /payments/checkout/<plan_id>/stk/` → `stk_push()` → customer gets the STK prompt
3. User enters PIN → Safaricom calls `POST /payments/callback/` → payment marked
   **success**, receipt saved, subscription **activated** (+30/365 days)
4. The page polls `/payments/status/<id>/` every 4 s and shows success/failure live.
   If the callback never arrives, the "check now" button queries Daraja's
   STK-query endpoint manually (handles the `1032 cancelled/timeout` case).

### Going to production

- Flip `DARAJA_ENVIRONMENT=production`, use your **production** shortcode/passkey
  (initiated at the Safaricom portal), set `DJANGO_DEBUG=0`, put the site behind
  HTTPS, and schedule a periodic job that expires subscriptions (`Subscription.ends_at < now`).

## Project structure

```
nexora/
├── config/            # settings (env-driven), urls
├── accounts/          # registration, login, Profile
├── core/              # homepage, jobs, applications, dashboard
├── payments/
│   ├── daraja.py      # Daraja API client (token, STK push, status query)
│   ├── models.py      # Plan, Subscription, Payment
│   └── management/commands/seed_data.py
├── static/            # css/style.css, js/script.js, js/checkout.js
└── templates/         # base.html, index.html, + all pages
```
