from datetime import datetime
from mongoengine import Document, ReferenceField, StringField, DateTimeField, ListField, DictField


class ChatLog(Document):
    user = ReferenceField('User', required=True)
    messages = ListField(DictField(), default=list)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {'collection': 'chat_logs', 'indexes': ['user']}
