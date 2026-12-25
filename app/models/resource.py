from mongoengine import Document, StringField

class Resource(Document):
    topic     = StringField(required=True)
    exam_type = StringField(default='GATE', choices=['GATE','CAT'])
    title     = StringField(required=True)
    url       = StringField(required=True)
    rtype     = StringField(default='article')
    icon      = StringField(default='🔗')

    meta = {
        'collection': 'resources',
        'indexes': ['topic', 'exam_type']
    }