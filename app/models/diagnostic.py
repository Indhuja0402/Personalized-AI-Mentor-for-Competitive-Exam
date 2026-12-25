from datetime import datetime
from mongoengine import Document, ReferenceField, DictField, IntField, FloatField, StringField, DateTimeField


class DiagnosticResult(Document):
    user = ReferenceField('User', required=True)
    topic_scores = DictField(default=dict)
    total_questions = IntField(default=0)
    correct_answers = IntField(default=0)
    accuracy = FloatField(default=0.0)
    predicted_level = StringField(default='Beginner')
    taken_at = DateTimeField(default=datetime.utcnow)

    meta = {'collection': 'diagnostic_results', 'indexes': ['user']}

    def to_dict(self):
        return {
            'id': str(self.id),
            'topic_scores': self.topic_scores,
            'total_questions': self.total_questions,
            'correct_answers': self.correct_answers,
            'accuracy': self.accuracy,
            'predicted_level': self.predicted_level,
            'taken_at': self.taken_at.isoformat() if self.taken_at else None
        }
