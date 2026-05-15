from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import SupportConversation, SupportMessage
from .support import (
    create_support_message,
    get_or_create_support_conversation,
    recent_support_messages,
    serialize_support_message,
)


class UserSupportConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get('user')
        self.session = self.scope.get('session')
        self.conversation = await database_sync_to_async(get_or_create_support_conversation)(self.user, self.session)
        self.group_name = f'support_conversation_{self.conversation.id}'

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({
            'type': 'support.init',
            'conversation_id': self.conversation.id,
            'messages': await database_sync_to_async(recent_support_messages)(self.conversation),
        })

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        body = (content.get('message') or '').strip()
        if not body:
            return

        message = await database_sync_to_async(create_support_message)(
            self.conversation,
            sender=self.user,
            role=SupportMessage.SenderRole.USER,
            body=body,
        )
        serialized = await database_sync_to_async(serialize_support_message)(message)
        await self.channel_layer.group_send(self.group_name, {
            'type': 'support.message',
            'message': serialized,
        })
        await self.channel_layer.group_send('support_staff_inbox', {
            'type': 'support.inbox_update',
            'conversation_id': self.conversation.id,
            'message': serialized,
        })


    async def support_message(self, event):
        await self.send_json({
            'type': 'support.message',
            'message': event['message'],
        })


class StaffSupportConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get('user')
        if not self.user or not self.user.is_authenticated or not self.user.is_staff:
            await self.close(code=4403)
            return

        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.conversation = await self._get_conversation(self.conversation_id)
        if not self.conversation:
            await self.close(code=4404)
            return

        self.group_name = f'support_conversation_{self.conversation.id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self._mark_staff_read(self.conversation.id)
        await self.send_json({
            'type': 'support.init',
            'conversation_id': self.conversation.id,
            'messages': await database_sync_to_async(recent_support_messages)(self.conversation),
        })

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        body = (content.get('message') or '').strip()
        if not body:
            return

        message = await database_sync_to_async(create_support_message)(
            self.conversation,
            sender=self.user,
            role=SupportMessage.SenderRole.STAFF,
            body=body,
            mark_staff_unread=False,
        )
        serialized = await database_sync_to_async(serialize_support_message)(message)
        await self.channel_layer.group_send(self.group_name, {
            'type': 'support.message',
            'message': serialized,
        })

    async def support_message(self, event):
        await self.send_json({
            'type': 'support.message',
            'message': event['message'],
        })

    @database_sync_to_async
    def _get_conversation(self, conversation_id):
        try:
            return SupportConversation.objects.get(id=conversation_id)
        except SupportConversation.DoesNotExist:
            return None

    @database_sync_to_async
    def _mark_staff_read(self, conversation_id):
        SupportConversation.objects.filter(id=conversation_id).update(unread_for_staff=0)


class StaffInboxConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get('user')
        if not self.user or not self.user.is_authenticated or not self.user.is_staff:
            await self.close(code=4403)
            return
        await self.channel_layer.group_add('support_staff_inbox', self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard('support_staff_inbox', self.channel_name)

    async def support_inbox_update(self, event):
        await self.send_json({
            'type': 'support.inbox_update',
            'conversation_id': event['conversation_id'],
            'message': event['message'],
        })
