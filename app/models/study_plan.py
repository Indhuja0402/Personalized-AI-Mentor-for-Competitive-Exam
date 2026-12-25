from datetime import datetime
from mongoengine import Document, ReferenceField, ListField, DictField, DateTimeField, StringField


class StudyPlan(Document):
    user = ReferenceField('User', required=True)
    weeks = ListField(DictField(), default=list)
    generated_at = DateTimeField(default=datetime.utcnow)
    exam_type = StringField(default='GATE')
    plan_start_date = DateTimeField(default=datetime.utcnow)
    plan_end_date   = DateTimeField()

    meta = {'collection': 'study_plans', 'indexes': ['user']}

    def to_dict(self):
        return {
            'id': str(self.id),
            'weeks': self.weeks,
            'generated_at': self.generated_at.isoformat() if self.generated_at else None,
            'exam_type': self.exam_type,
            'plan_start_date': self.plan_start_date.isoformat() if self.plan_start_date else None,
            'plan_end_date':   self.plan_end_date.isoformat()   if self.plan_end_date   else None,
        }
