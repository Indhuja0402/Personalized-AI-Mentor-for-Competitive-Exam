from mongoengine import Document, StringField, ListField, IntField

class Question(Document):
    qid         = StringField(required=True, unique=True)
    topic       = StringField(required=True)
    subject     = StringField()
    difficulty  = StringField(default='medium', choices=['easy','medium','hard'])
    year        = IntField()
    source      = StringField()
    exam_type   = StringField(default='GATE', choices=['GATE','CAT'])
    question    = StringField(required=True)
    options     = ListField(StringField(), required=True)
    answer      = StringField(required=True)
    explanation = StringField(default='')

    meta = {
        'collection': 'questions',
        'indexes': ['qid', 'topic', 'difficulty', 'exam_type']
    }