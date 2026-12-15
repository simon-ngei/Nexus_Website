
from django.urls import path
from . import views

app_name = 'messaging'

urlpatterns = [
    path('', views.inbox, name='inbox'),
    path('members/', views.find_members, name='find_members'),
    path('start/<int:user_id>/', views.start_conversation, name='start_conversation'),
    path('<int:conversation_id>/clear/', views.clear_chat, name='clear_chat'),
    path('message/<int:message_id>/delete/', views.delete_message, name='delete_message'),
    path('<int:conversation_id>/', views.conversation_detail, name='conversation'),
]
