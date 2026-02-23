from django.urls import path

from .views import HealthView, WebhookView, instagram_callback

urlpatterns = [
    path('health', HealthView.as_view(), name='health'),
    path('webhook', WebhookView.as_view(), name='webhook'),
    path('auth/instagram/callback', instagram_callback, name='instagram_callback'),
]
