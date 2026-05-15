from django.urls import path

from . import consumers

websocket_urlpatterns = [
    path('ws/support/user/', consumers.UserSupportConsumer.as_asgi()),
    path('ws/support/staff/', consumers.StaffInboxConsumer.as_asgi()),
    path('ws/support/staff/<int:conversation_id>/', consumers.StaffSupportConsumer.as_asgi()),
]
