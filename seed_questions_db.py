"""
seed_questions_db.py
====================
Generates 1000 GATE + 1000 CAT synthetic questions topic-wise
and seeds them directly into MongoDB using Groq API.

Usage:
    python seed_questions_db.py              # seed everything
    python seed_questions_db.py --exam GATE  # only GATE
    python seed_questions_db.py --exam CAT   # only CAT
    python seed_questions_db.py --wipe       # drop and reseed all

Run from inside ai_mentor/ folder.
"""

import os, sys, json, time, re, argparse
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Bootstrap Flask app context ───────────────────────────────────────────────
from app import create_app
app = create_app()

# ── Config ────────────────────────────────────────────────────────────────────
GROQ_MODEL  = 'llama-3.1-8b-instant'
BATCH_SIZE  = 5
DELAY       = 10   # seconds between API calls

GATE_TOPICS = {
    'Algorithms': {
        'target': 125,
        'subtopics': ['Sorting algorithms', 'Graph algorithms (BFS DFS Dijkstra)', 'Dynamic Programming', 'Greedy algorithms', 'Divide and Conquer', 'NP-Completeness and complexity', 'Recursion and recurrences'],
    },
    'Data Structures': {
        'target': 125,
        'subtopics': ['Arrays and Linked Lists', 'Stacks and Queues', 'Binary Trees and BST', 'AVL and Red-Black Trees', 'Heaps and Priority Queues', 'Hash Tables', 'Graphs representation'],
    },
    'DBMS': {
        'target': 125,
        'subtopics': ['ER Model and keys', 'Normalization 1NF 2NF 3NF BCNF', 'SQL queries and joins', 'Transactions and ACID', 'Indexing and B+ trees', 'Concurrency control', 'Recovery and logging'],
    },
    'Computer Networks': {
        'target': 125,
        'subtopics': ['OSI and TCP/IP model', 'Data Link layer and MAC', 'IP addressing and subnetting', 'Routing protocols OSPF RIP BGP', 'TCP UDP and transport layer', 'Application layer HTTP DNS SMTP', 'Network security SSL TLS'],
    },
    'Compiler Design': {
        'target': 125,
        'subtopics': ['Lexical analysis and DFA NFA', 'Context-free grammars', 'LL(1) and LR parsing', 'Semantic analysis and type checking', 'Intermediate code generation', 'Code optimization techniques', 'Runtime environments'],
    },
    'Computer Organization': {
        'target': 125,
        'subtopics': ['Number systems and Boolean algebra', 'Combinational circuits', 'Pipelining and hazards', 'Cache memory and mapping', 'Virtual memory and paging', 'Instruction set architecture', 'I/O and interrupts'],
    },
    'Verbal Ability': {
        'target': 75,
        'subtopics': ['Grammar and sentence correction', 'Vocabulary and synonyms antonyms', 'Reading comprehension', 'Para jumbles', 'Idioms and phrases', 'Fill in the blanks'],
    },
    'Numerical Ability': {
        'target': 75,
        'subtopics': ['Arithmetic percentages ratios', 'Algebra and equations', 'Probability and statistics', 'Permutations and combinations', 'Number series and sequences', 'Time speed distance work'],
    },
}

CAT_TOPICS = {
    'Reading Comprehension': {'target': 100, 'subtopics': ['Main idea and theme', 'Author tone and purpose', 'Inference questions', 'Vocabulary in context', 'Weakening strengthening arguments']},
    'Logical Reasoning':     {'target': 100, 'subtopics': ['Seating arrangements', 'Syllogisms', 'Blood relations', 'Coding decoding', 'Input output', 'Critical reasoning']},
    'Verbal Ability':        {'target': 80,  'subtopics': ['Para jumbles', 'Sentence completion', 'Grammar errors', 'Vocabulary', 'Para summary']},
    'Algebra':               {'target': 80,  'subtopics': ['Linear equations', 'Quadratic equations', 'Inequalities', 'Functions and graphs', 'Logarithms']},
    'Arithmetic':            {'target': 80,  'subtopics': ['Percentages', 'Profit and loss', 'Time and work', 'Averages and mixtures', 'Ratio and proportion']},
    'Sequences & Series':    {'target': 60,  'subtopics': ['Arithmetic progression', 'Geometric progression', 'Special series', 'Number patterns']},
    'Probability':           {'target': 60,  'subtopics': ['Basic probability', 'Conditional probability', 'Bayes theorem', 'Permutation combination based']},
    'Geometry':              {'target': 60,  'subtopics': ['Triangles and circles', 'Mensuration area volume', 'Coordinate geometry', 'Trigonometry basics']},
    'Permutations & Combinations': {'target': 60, 'subtopics': ['Basic counting', 'Arrangements', 'Selections', 'Distribution problems']},
    'Mixture & Alligation':  {'target': 50,  'subtopics': ['Alligation rule', 'Mixture problems', 'Replacement problems']},
    'Time & Distance':       {'target': 50,  'subtopics': ['Speed time distance', 'Trains and boats', 'Relative speed', 'Circular tracks']},
    'Simple & Compound Interest': {'target': 50, 'subtopics': ['Simple interest', 'Compound interest', 'Instalments', 'Depreciation']},
}


def _build_prompt(exam: str, topic: str, subtopic: str, difficulty: str, batch_num: int, count: int) -> str:
    slug = topic.lower().replace(' ', '_').replace('&', 'and').replace('/', '_')
    diff_guide = {
        'easy':   'straightforward definitions and basic application',
        'medium': 'moderate reasoning, applying concepts to solve problems',
        'hard':   'complex multi-step reasoning, tricky edge cases, GATE/CAT exam level',
    }[difficulty]

    return f"""Generate {count} {exam} exam MCQs on the subtopic: {subtopic} (under topic: {topic}).
Difficulty: {difficulty} ({diff_guide})

STRICT RULES:
- Each question must be factually 100% correct
- Exactly 4 options; answer must be the exact text of the correct option
- Include a clear explanation (1-3 sentences with reasoning)
- All {count} questions must be completely different from each other
- Questions must be at {exam} competitive exam level

Return ONLY a valid JSON array, no markdown, no text outside array:
[
  {{
    "id": "syn_{exam.lower()}_{slug}_{difficulty}_{batch_num}_0",
    "topic": "{topic}",
    "subtopic": "{subtopic}",
    "difficulty": "{difficulty}",
    "year": "practice",
    "source": "Synthetic",
    "exam_type": "{exam}",
    "question": "question text here",
    "options": ["option A", "option B", "option C", "option D"],
    "answer": "exact text of correct option",
    "explanation": "explanation here"
  }}
]
Generate exactly {count} items."""


def _call_groq(client, prompt: str, retries: int = 3) -> list:
    for attempt in range(retries):
        try:
            resp = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {'role': 'system', 'content': 'You are an expert exam question writer. Respond with valid JSON array only. No markdown.'},
                    {'role': 'user',   'content': prompt},
                ],
                max_tokens=3000,
                temperature=0.7,
            )
            text = resp.choices[0].message.content.strip()
            text = re.sub(r'^```(?:json)?\s*', '', text)
            text = re.sub(r'\s*```$', '', text)
            text = re.sub(r',\s*]', ']', text)
            text = re.sub(r',\s*}', '}', text)

            qs = json.loads(text)
            if not isinstance(qs, list):
                raise ValueError('Not a list')

            valid = []
            for q in qs:
                if not all(k in q for k in ('id','topic','question','options','answer','explanation')):
                    continue
                if len(q['options']) != 4:
                    continue
                if q['answer'] not in q['options']:
                    fix = next((o for o in q['options'] if q['answer'][:25] in o), None)
                    if fix:
                        q['answer'] = fix
                    else:
                        continue
                valid.append(q)
            return valid

        except json.JSONDecodeError as e:
            print(f'      JSON error attempt {attempt+1}: {e}')
            time.sleep(4)
        except Exception as e:
            msg = str(e)
            if '429' in msg or 'rate' in msg.lower():
                wait = 30 * (attempt + 1)
                print(f'      Rate limit — waiting {wait}s...')
                time.sleep(wait)
            else:
                print(f'      API error attempt {attempt+1}: {e}')
                time.sleep(4)
    return []


def _save_to_db(questions: list, existing_ids: set) -> int:
    from app.models.question import Question
    inserted = 0
    for q in questions:
        qid = q.get('id', '')
        if qid in existing_ids:
            qid = qid + f'_r{inserted}'
            q['id'] = qid
        existing_ids.add(qid)

        year_val = q.get('year')
        if isinstance(year_val, str) and not str(year_val).isdigit():
            year_val = None

        try:
            if Question.objects(qid=qid).first():
                continue
            Question(
                qid        = qid,
                topic      = q.get('topic', ''),
                subject    = q.get('subtopic', q.get('topic', '')),
                difficulty = q.get('difficulty', 'medium'),
                year       = int(year_val) if year_val and str(year_val).isdigit() else None,
                source     = q.get('source', 'Synthetic'),
                exam_type  = q.get('exam_type', 'GATE'),
                question   = q.get('question', ''),
                options    = q.get('options', []),
                answer     = q.get('answer', ''),
                explanation= q.get('explanation', ''),
            ).save()
            inserted += 1
        except Exception as e:
            print(f'      DB save error: {e}')
    return inserted


def _get_existing_counts(exam: str) -> dict:
    from app.models.question import Question
    counts = {}
    for doc in Question.objects(exam_type=exam, source='Synthetic'):
        t = doc.topic
        counts[t] = counts.get(t, 0) + 1
    return counts


def generate_for_exam(client, exam: str, topics: dict, existing_ids: set):
    counts = _get_existing_counts(exam)
    print(f'\n{"="*55}')
    print(f'  {exam} — Synthetic Questions')
    print(f'{"="*55}')

    for topic, cfg in topics.items():
        target    = cfg['target']
        subtopics = cfg['subtopics']
        have      = counts.get(topic, 0)
        needed    = max(0, target - have)

        if needed == 0:
            print(f'  ✅  {topic}: {have}/{target} — skip')
            continue

        print(f'\n  → {topic}: have {have}, need {needed} more')

        # Distribute difficulty: 30% easy, 40% medium, 30% hard
        dist = {
            'easy':   max(1, round(needed * 0.30)),
            'medium': max(1, round(needed * 0.40)),
            'hard':   max(1, round(needed * 0.30)),
        }
        dist['medium'] += needed - sum(dist.values())

        total_inserted = 0
        for diff, diff_needed in dist.items():
            collected  = 0
            batch_num  = 0
            sub_idx    = 0   # cycle through subtopics

            while collected < diff_needed:
                count    = min(BATCH_SIZE, diff_needed - collected)
                subtopic = subtopics[sub_idx % len(subtopics)]
                sub_idx += 1

                print(f'    [{exam}] {topic}/{diff} batch {batch_num+1} ({count} Qs on "{subtopic}")...', end=' ', flush=True)

                prompt = _build_prompt(exam, topic, subtopic, diff, batch_num, count)
                qs     = _call_groq(client, prompt)
                saved  = _save_to_db(qs, existing_ids)

                print(f'got {len(qs)}, saved {saved}')
                collected      += saved
                total_inserted += saved
                batch_num      += 1
                time.sleep(DELAY)

        print(f'  ✓ {topic}: {total_inserted} inserted | DB total: {have + total_inserted}/{target}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exam',  choices=['GATE', 'CAT'], default=None)
    parser.add_argument('--wipe',  action='store_true', help='Drop synthetic questions before seeding')
    args = parser.parse_args()

    api_key = os.getenv('GROQ_API_KEY')
    if not api_key:
        raise SystemExit('❌  GROQ_API_KEY not set in .env')

    from groq import Groq
    client = Groq(api_key=api_key)

    with app.app_context():
        from app.models.question import Question

        if args.wipe:
            deleted = Question.objects(source='Synthetic').delete()
            print(f'🗑  Wiped {deleted} synthetic questions')

        # First seed hardcoded questions
        print('\n📥  Seeding hardcoded questions first...')
        from app.services.seed_db import seed_questions, seed_resources
        seed_questions()
        seed_resources()

        # Collect all existing IDs to avoid duplicates
        existing_ids = {q.qid for q in Question.objects.only('qid')}
        print(f'📊  Existing in DB: {len(existing_ids)} questions')

        exams = [args.exam] if args.exam else ['GATE', 'CAT']
        for exam in exams:
            topics = GATE_TOPICS if exam == 'GATE' else CAT_TOPICS
            generate_for_exam(client, exam, topics, existing_ids)

        # Final count
        total = Question.objects.count()
        gate  = Question.objects(exam_type='GATE').count()
        cat   = Question.objects(exam_type='CAT').count()
        print(f'\n✅  Done!')
        print(f'   Total in DB : {total}')
        print(f'   GATE        : {gate}')
        print(f'   CAT         : {cat}')


if __name__ == '__main__':
    main()
