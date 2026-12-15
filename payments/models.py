from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Plan(models.Model):
    class Audience(models.TextChoices):
        PROFESSIONAL = 'professional', 'Professional'
        EMPLOYER = 'employer', 'Employer'
    name = models.CharField(max_length=60)
    audience = models.CharField(
        max_length=20,
        choices=Audience.choices,
        default=Audience.PROFESSIONAL
    )
    tagline = models.CharField(max_length=160)
    cta_text = models.CharField(max_length=60, default='Get started')
    price_monthly = models.PositiveIntegerField(default=0)
    price_yearly = models.PositiveIntegerField(default=0)
    features = models.TextField(help_text='One feature per line.')
    is_popular = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    @property
    def feature_list(self):
        return [f.strip() for f in self.features.splitlines() if f.strip()]

    def price_for(self, billing):
        return self.price_yearly if billing == 'yearly' else self.price_monthly


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIVE = 'active', 'Active'
        EXPIRED = 'expired', 'Expired'
        CANCELLED = 'cancelled', 'Cancelled'

    class Billing(models.TextChoices):
        MONTHLY = 'monthly', 'Monthly'
        YEARLY = 'yearly', 'Yearly'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='subscriptions')
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    billing_cycle = models.CharField(max_length=10, choices=Billing.choices, default=Billing.MONTHLY)
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    starts_at = models.DateTimeField(blank=True, null=True)
    ends_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user} - {self.plan} ({self.status})'

    def activate(self):
        self.status = self.Status.ACTIVE
        self.starts_at = timezone.now()
        days = 365 if self.billing_cycle == self.Billing.YEARLY else 30
        self.ends_at = self.starts_at + timedelta(days=days)
        self.save(update_fields=('status', 'starts_at', 'ends_at'))

    @property
    def is_active(self):
        return (self.status == self.Status.ACTIVE and self.ends_at
                and self.ends_at > timezone.now())


class Payment(models.Model):
    """One M-Pesa STK Push transaction."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        SUCCESS = 'success', 'Success'
        FAILED = 'failed', 'Failed'
        CANCELLED = 'cancelled', 'Cancelled'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='payments')
    subscription = models.ForeignKey(Subscription, on_delete=models.SET_NULL,
                                     related_name='payments', blank=True, null=True)
    plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, blank=True, null=True)
    phone = models.CharField(max_length=15)
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    merchant_request_id = models.CharField(max_length=64, blank=True)
    checkout_request_id = models.CharField(max_length=64, blank=True, db_index=True)
    mpesa_receipt = models.CharField(max_length=40, blank=True)
    result_code = models.IntegerField(blank=True, null=True)
    result_desc = models.CharField(max_length=255, blank=True)
    transaction_date = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.user} KES {self.amount} [{self.status}]'

    def mark_success(self, receipt, result_desc, txn_date=None):
        self.status = self.Status.SUCCESS
        self.mpesa_receipt = receipt or ''
        self.result_desc = result_desc or ''
        if txn_date:
            self.transaction_date = txn_date
        self.save(update_fields=('status', 'mpesa_receipt', 'result_desc', 'transaction_date'))
        if self.subscription and self.subscription.status == Subscription.Status.PENDING:
            self.subscription.activate()

    def mark_failed(self, result_code, result_desc):
        self.result_code = result_code
        self.result_desc = result_desc or ''
        self.status = (self.Status.CANCELLED if result_code == 1032 else self.Status.FAILED)
        self.save(update_fields=('result_code', 'result_desc', 'status'))
        if self.subscription and self.subscription.status == Subscription.Status.PENDING:
            self.subscription.status = Subscription.Status.CANCELLED
            self.subscription.save(update_fields=('status',))
