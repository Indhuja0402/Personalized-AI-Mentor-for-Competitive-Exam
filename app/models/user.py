from datetime import datetime
from mongoengine import Document, StringField, FloatField, IntField, DictField, DateTimeField, ListField, BooleanField


class User(Document):
    name             = StringField(required=True, max_length=100)
    email            = StringField(required=True, unique=True, max_length=200)
    password_hash    = StringField(required=True)
    target_exam      = StringField(default='GATE', choices=['GATE', 'CAT'])
    topic_scores     = DictField(default=dict)    # {"Algorithms": 60.0, ...}
    total_attempted  = IntField(default=0)
    total_correct    = IntField(default=0)
    level            = StringField(default='Beginner', choices=['Beginner', 'Intermediate', 'Advanced'])
    streak_days      = IntField(default=0)
    last_active      = DateTimeField(default=datetime.utcnow)
    created_at       = DateTimeField(default=datetime.utcnow)
    progress_history = ListField(default=list)

    topic_time       = DictField(default=dict)
    topic_wrong      = DictField(default=dict)
    topic_attempted  = DictField(default=dict)
    wrong_questions  = ListField(default=list)

    option_patterns  = DictField(default=dict)
    xai_explanation  = StringField(default='')

    # IRT fields
    topic_theta      = DictField(default=dict)    # {topic: theta}

    # Change 3 — set at registration
    daily_study_hours = IntField(default=4)

    # Change 4 — diagnostic done once flag
    diagnostic_done  = BooleanField(default=False)

    meta = {'collection': 'users', 'indexes': ['email'], 'strict': False}

    def get_accuracy(self):
        if self.total_attempted == 0:
            return 0.0
        return round((self.total_correct / self.total_attempted) * 100, 1)

    def to_dict(self):
        return {
            'id':                str(self.id),
            'name':              self.name,
            'email':             self.email,
            'target_exam':       self.target_exam,
            'topic_scores':      self.topic_scores,
            'total_attempted':   self.total_attempted,
            'total_correct':     self.total_correct,
            'accuracy':          self.get_accuracy(),
            'level':             self.level,
            'streak_days':       self.streak_days,
            'created_at':        self.created_at.isoformat() if self.created_at else None,
            'daily_study_hours': self.daily_study_hours or 4,
            'diagnostic_done':   self.diagnostic_done or False,
            'topic_theta':       self.topic_theta or {},
        }
