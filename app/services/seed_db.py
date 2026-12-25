"""
seed_db.py — seeds hardcoded + extra questions and resources into MongoDB.
Call seed_all() inside an app context.
"""

def seed_questions():
    from app.services.question_bank import ALL_GATE_QUESTIONS, ALL_CAT_QUESTIONS
    from app.models.question import Question

    all_q = [(q, 'GATE') for q in ALL_GATE_QUESTIONS] + [(q, 'CAT') for q in ALL_CAT_QUESTIONS]
    inserted = skipped = 0

    for q, exam_type in all_q:
        if Question.objects(qid=q['id']).first():
            skipped += 1
            continue
        year_val = q.get('year')
        if isinstance(year_val, str) and not str(year_val).isdigit():
            year_val = None
        try:
            Question(
                qid        = q['id'],
                topic      = q['topic'],
                subject    = q.get('subject', q['topic']),
                difficulty = q.get('difficulty', 'medium'),
                year       = int(year_val) if year_val and str(year_val).isdigit() else None,
                source     = q.get('source', ''),
                exam_type  = exam_type,
                question   = q['question'],
                options    = q['options'],
                answer     = q['answer'],
                explanation= q.get('explanation', ''),
            ).save()
            inserted += 1
        except Exception as e:
            print(f'  seed_questions error: {e}')

    print(f"Questions: {inserted} inserted, {skipped} skipped")


def seed_resources():
    from app.models.resource import Resource
    from app.services.recommendation_service import GATE_RESOURCES, CAT_RESOURCES

    inserted = skipped = 0
    for exam_type, res_dict in [('GATE', GATE_RESOURCES), ('CAT', CAT_RESOURCES)]:
        for topic, resources in res_dict.items():
            for r in resources:
                if Resource.objects(topic=topic, url=r['url']).first():
                    skipped += 1
                    continue
                Resource(
                    topic     = topic,
                    exam_type = exam_type,
                    title     = r['title'],
                    url       = r['url'],
                    rtype     = r.get('type', 'article'),
                    icon      = '🔗',
                ).save()
                inserted += 1

    print(f"Resources: {inserted} inserted, {skipped} skipped")


def seed_all():
    print("Seeding database...")
    seed_questions()
    seed_resources()
    print("Done.")
