from django.urls import path

from . import views

app_name = "payment"

urlpatterns = [
    path('checkout/<int:plan_id>/', views.checkout, name='checkout'),
    path('checkout/<int:plan_id>/stk/', views.initiate_stk, name='initiate_stk'),
    path('status/<str:checkout_request_id>/', views.payment_status, name='payment_status'),
    path('status/<str:checkout_request_id>/query/', views.check_now, name='check_now'),
    path('callback/', views.mpesa_callback, name='mpesa_callback'),
    path('history/', views.payment_history, name='history'),
    path('subscription/<int:pk>/cancel/', views.cancel_subscription, name='cancel_subscription'),
]
