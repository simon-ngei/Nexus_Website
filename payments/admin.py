from django.contrib import admin

from .models import Payment, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'price_monthly', 'price_yearly', 'is_popular')


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ('created_at',)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'billing_cycle', 'amount', 'status', 'starts_at', 'ends_at')
    list_filter = ('status', 'billing_cycle')
    inlines = (PaymentInline,)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'amount', 'phone', 'status', 'mpesa_receipt', 'created_at')
    list_filter = ('status',)
    search_fields = ('phone', 'mpesa_receipt', 'checkout_request_id', 'user__username')
    readonly_fields = ('created_at',)
