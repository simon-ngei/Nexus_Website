from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path('', views.index, name='index'),
    path('jobs/', views.jobs, name='jobs'),
    path('jobs/<int:pk>/', views.job_detail, name='job_detail'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/post-job/', views.post_job, name='post_job'),
    path('privacy/', views.privacy, name='privacy'),
    path('terms/', views.terms, name='terms'),
    path(
    'applications/<int:pk>/status/',
    views.update_application_status,
    name='update_application_status'
    ),
    path(
    'applications/<int:pk>/cv/',
    views.download_application_cv,
    name='download_application_cv'
),
]
