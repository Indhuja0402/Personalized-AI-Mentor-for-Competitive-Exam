"""
recommendation_service.py
==========================
Change 2: generate_study_plan() now produces a DAILY plan showing ALL topics
          with hours allocated per topic based on score and daily_study_hours.
          Weak topics get more time, strong topics get less — but all appear every day.
          Plan regenerates after every mock submit.
"""

from datetime import datetime, date, timedelta
import math

# ── Topic weights per exam ────────────────────────────────────────────────────
GATE_TOPIC_WEIGHTS = {
    'Algorithms':            10,
    'DBMS':                  10,
    'Computer Networks':      9,
    'Compiler Design':        9,
    'Data Structures':       10,
    'Computer Organization':  8,
    'Verbal Ability':         7,
    'Numerical Ability':      7,
}

CAT_TOPIC_WEIGHTS = {
    'Reading Comprehension':       10,
    'Logical Reasoning':           10,
    'Verbal Ability':               8,
    'Algebra':                      9,
    'Arithmetic':                   9,
    'Sequences & Series':           7,
    'Probability':                  7,
    'Geometry':                     7,
    'Permutations & Combinations':  7,
    'Mixture & Alligation':         6,
    'Time & Distance':              6,
    'Simple & Compound Interest':   6,
}

# ── Resources per topic ───────────────────────────────────────────────────────
GATE_RESOURCES = {
    'Algorithms': [
        {'title': 'CLRS - Introduction to Algorithms',        'url': 'https://mitpress.mit.edu/books/introduction-algorithms',              'type': 'book',    'tags': ['algorithms', 'complexity', 'sorting', 'graphs']},
        {'title': 'Graph Algorithms - Abdul Bari (YouTube)',  'url': 'https://www.youtube.com/watch?v=0jNmHPfA_yE',                         'type': 'video',   'tags': ['graphs', 'BFS', 'DFS', 'shortest path']},
        {'title': 'GeeksForGeeks - Algorithms',               'url': 'https://www.geeksforgeeks.org/fundamentals-of-algorithms/',           'type': 'article', 'tags': ['algorithms', 'practice']},
        {'title': 'Sorting Visualizer - Visualgo',            'url': 'https://visualgo.net/en/sorting',                                     'type': 'tool',    'tags': ['sorting', 'visualization']},
        {'title': 'Dynamic Programming - Aditya Verma',       'url': 'https://www.youtube.com/playlist?list=PL_z_8CaSLPWekqhdCPmFohncHwz8TY5zc', 'type': 'video', 'tags': ['DP', 'dynamic programming', 'recursion']},
    ],
    'DBMS': [
        {'title': 'Database System Concepts - Silberschatz',  'url': 'https://db-book.com/',                                                'type': 'book',    'tags': ['DBMS', 'SQL', 'transactions', 'normalization']},
        {'title': 'SQL Practice - W3Schools',                 'url': 'https://www.w3schools.com/sql/',                                      'type': 'website', 'tags': ['SQL', 'practice', 'queries']},
        {'title': 'DBMS Gate Smashers (YouTube)',             'url': 'https://www.youtube.com/playlist?list=PLxCzCOWd7aiFAN6I8CuViBuCdJgiOkT2Y', 'type': 'video', 'tags': ['DBMS', 'normalization', 'transactions']},
        {'title': 'SQL Normalization - GFG',                  'url': 'https://www.geeksforgeeks.org/normal-forms-in-dbms/',                 'type': 'article', 'tags': ['normalization', '1NF', '2NF', '3NF', 'BCNF']},
        {'title': 'DB Fiddle - SQL Practice',                 'url': 'https://dbfiddle.uk/',                                               'type': 'tool',    'tags': ['SQL', 'practice', 'hands-on']},
    ],
    'Computer Networks': [
        {'title': 'Computer Networks - Tanenbaum',            'url': 'https://www.pearson.com/en-us/subject-catalog/p/computer-networks/P200000003182', 'type': 'book', 'tags': ['networks', 'TCP/IP', 'protocols']},
        {'title': 'Networking - Gate Smashers (YouTube)',     'url': 'https://www.youtube.com/playlist?list=PLxCzCOWd7aiGFBD2-2joCpWOLUrDLvVV_', 'type': 'video', 'tags': ['networking', 'OSI', 'TCP', 'routing']},
        {'title': 'Network Protocols - GFG',                  'url': 'https://www.geeksforgeeks.org/computer-network-tutorials/',           'type': 'article', 'tags': ['protocols', 'TCP', 'UDP', 'IP']},
        {'title': 'Wireshark - Packet Analysis',              'url': 'https://www.wireshark.org/',                                         'type': 'tool',    'tags': ['packets', 'hands-on', 'protocols']},
    ],
    'Compiler Design': [
        {'title': 'Dragon Book - Compilers',                  'url': 'https://www.pearson.com/en-us/subject-catalog/p/compilers-principles-techniques-and-tools/P200000003459', 'type': 'book', 'tags': ['compilers', 'parsing', 'grammars']},
        {'title': 'Compiler Design - Neso Academy',           'url': 'https://www.youtube.com/playlist?list=PLBlnK6fEyqRjT3oJxI4uxrodCs2SEu28b', 'type': 'video', 'tags': ['compiler', 'lexer', 'parser', 'automata']},
        {'title': 'Theory of Computation - GFG',              'url': 'https://www.geeksforgeeks.org/theory-of-computation-automata-tutorials/', 'type': 'article', 'tags': ['automata', 'DFA', 'NFA', 'CFG']},
        {'title': 'Regex101 - Regex Practice',                'url': 'https://regex101.com/',                                              'type': 'tool',    'tags': ['regex', 'regular expressions']},
    ],
    'Data Structures': [
        {'title': 'Visualgo - DS Visualizations',             'url': 'https://visualgo.net/',                                              'type': 'tool',    'tags': ['trees', 'heaps', 'graphs', 'visualization']},
        {'title': 'Data Structures - mycodeschool',           'url': 'https://www.youtube.com/channel/UClEEsT7DkdVO_fkrBamy0Dg',          'type': 'video',   'tags': ['linked list', 'stack', 'queue', 'trees']},
        {'title': 'DSA - GFG',                                'url': 'https://www.geeksforgeeks.org/data-structures/',                     'type': 'article', 'tags': ['DSA', 'practice', 'problems']},
        {'title': 'LeetCode - DS Practice',                   'url': 'https://leetcode.com/',                                              'type': 'website', 'tags': ['practice', 'problems', 'competitive']},
    ],
    'Computer Organization': [
        {'title': 'COA - Gate Smashers (YouTube)',            'url': 'https://www.youtube.com/playlist?list=PLxCzCOWd7aiHMonh3G6QNKq53C6oNXGrX', 'type': 'video', 'tags': ['COA', 'pipeline', 'cache', 'memory']},
        {'title': 'COA - GFG',                                'url': 'https://www.geeksforgeeks.org/computer-organization-and-architecture-tutorials/', 'type': 'article', 'tags': ['pipelining', 'addressing', 'memory']},
        {'title': 'Digital Electronics - Neso Academy',       'url': 'https://www.youtube.com/playlist?list=PLBlnK6fEyqRjMH3mWf6kwqiTbT798eAOm', 'type': 'video', 'tags': ['digital', 'logic gates', 'flip flops']},
    ],
    'Verbal Ability': [
        {'title': 'Word Power Made Easy - Norman Lewis',      'url': 'https://archive.org/details/word-power-made-easy-by-norman-lewis',   'type': 'book',    'tags': ['vocabulary', 'words', 'grammar']},
        {'title': 'English Grammar - GFG',                    'url': 'https://www.geeksforgeeks.org/english-grammar/',                     'type': 'article', 'tags': ['grammar', 'sentence', 'error']},
        {'title': 'IndiaBIX Verbal',                          'url': 'https://www.indiabix.com/verbal-ability/questions-and-answers/',     'type': 'website', 'tags': ['verbal', 'practice', 'aptitude']},
    ],
    'Numerical Ability': [
        {'title': 'Quantitative Aptitude - RS Aggarwal',      'url': 'https://www.geeksforgeeks.org/aptitude-questions-and-answers/',      'type': 'book',    'tags': ['aptitude', 'arithmetic', 'quantitative']},
        {'title': 'IndiaBIX Aptitude',                        'url': 'https://www.indiabix.com/aptitude/questions-and-answers/',           'type': 'website', 'tags': ['aptitude', 'practice', 'numbers']},
        {'title': 'Math Tricks - YouTube',                    'url': 'https://www.youtube.com/results?search_query=aptitude+tricks+gate',  'type': 'video',   'tags': ['tricks', 'shortcuts', 'mental math']},
    ],
}

CAT_RESOURCES = {
    'Reading Comprehension': [
        {'title': 'RC Strategy - 2IIM',             'url': 'https://www.2iim.com/cat-questions/verbal-ability-reading-comprehension/', 'type': 'article', 'tags': ['RC', 'reading', 'comprehension', 'inference']},
        {'title': 'The Hindu - Daily Practice',      'url': 'https://www.thehindu.com/',                                               'type': 'website', 'tags': ['reading', 'editorial', 'vocabulary']},
        {'title': 'CAT RC - Cracku',                 'url': 'https://cracku.in/cat/verbal-ability',                                    'type': 'website', 'tags': ['RC', 'CAT', 'practice']},
    ],
    'Logical Reasoning': [
        {'title': 'CAT DILR - Cracku',              'url': 'https://cracku.in/cat/dilr',                                              'type': 'website', 'tags': ['LR', 'puzzles', 'arrangements']},
        {'title': 'LR Puzzles - 2IIM',              'url': 'https://www.2iim.com/cat-questions/dilr/',                                'type': 'article', 'tags': ['logic', 'reasoning', 'sets']},
        {'title': 'IndiaBIX Logical Reasoning',     'url': 'https://www.indiabix.com/logical-reasoning/questions-and-answers/',       'type': 'website', 'tags': ['logical', 'reasoning', 'syllogisms']},
    ],
    'Algebra':                      [{'title': 'CAT Algebra - 2IIM',    'url': 'https://www.2iim.com/cat-questions/quant-algebra/',                       'type': 'article', 'tags': ['algebra', 'equations', 'functions']}],
    'Arithmetic':                   [{'title': 'CAT Arithmetic - 2IIM', 'url': 'https://www.2iim.com/cat-questions/quant-arithmetic/',                    'type': 'article', 'tags': ['arithmetic', 'percentages', 'profit']}],
    'Probability':                  [{'title': 'Probability - 2IIM',    'url': 'https://www.2iim.com/cat-questions/quant-probability/',                   'type': 'article', 'tags': ['probability', 'combinations']}],
    'Geometry':                     [{'title': 'CAT Geometry - 2IIM',   'url': 'https://www.2iim.com/cat-questions/quant-geometry/',                      'type': 'article', 'tags': ['geometry', 'mensuration', 'circles']}],
    'Sequences & Series':           [{'title': 'Sequences - 2IIM',      'url': 'https://www.2iim.com/cat-questions/quant-progressions/',                  'type': 'article', 'tags': ['AP', 'GP', 'series']}],
    'Permutations & Combinations':  [{'title': 'PnC - 2IIM',            'url': 'https://www.2iim.com/cat-questions/quant-permutation-combination/',       'type': 'article', 'tags': ['permutations', 'combinations', 'counting']}],
    'Mixture & Alligation':         [{'title': 'Mixtures - 2IIM',       'url': 'https://www.2iim.com/cat-questions/quant-ratio-proportion/',              'type': 'article', 'tags': ['mixture', 'alligation', 'ratio']}],
    'Time & Distance':              [{'title': 'TSD - 2IIM',            'url': 'https://www.2iim.com/cat-questions/quant-time-speed-distance/',           'type': 'article', 'tags': ['time', 'distance', 'speed', 'trains']}],
    'Simple & Compound Interest':   [{'title': 'SI/CI - 2IIM',          'url': 'https://www.2iim.com/cat-questions/quant-simple-compound-interest/',      'type': 'article', 'tags': ['SI', 'CI', 'interest']}],
    'Verbal Ability':               [{'title': 'Para Jumbles - 2IIM',   'url': 'https://www.2iim.com/cat-questions/verbal-ability-para-jumbles/',         'type': 'article', 'tags': ['verbal', 'para jumbles', 'grammar']}],
}


# ── Activity labels per day and status ───────────────────────────────────────

DAY_LABELS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

ACTIVITIES = {
    'weak': [
        'Theory Study',
        'Easy Problems',
        'Concept Revision',
        'Easy Practice',
        'Mixed Review',
        'Mock Practice',
        'Light Revision',
    ],
    'moderate': [
        'Medium Problems',
        'GATE PYQs',
        'Timed Practice',
        'Error Analysis',
        'Mixed Practice',
        'Mock Practice',
        'Cross-topic Revision',
    ],
    'strong': [
        'Hard Problems',
        'Speed Drills',
        'Cross-topic Problems',
        'Tricky Variations',
        'Timed Mock',
        'Mock Practice',
        'Weak Point Surgery',
    ],
}


# ── Content-based recommendation ─────────────────────────────────────────────

def _cosine_similarity(vec_a: dict, vec_b: dict) -> float:
    keys  = set(vec_a) | set(vec_b)
    dot   = sum(vec_a.get(k, 0) * vec_b.get(k, 0) for k in keys)
    mag_a = math.sqrt(sum(v**2 for v in vec_a.values()))
    mag_b = math.sqrt(sum(v**2 for v in vec_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def _resource_vector(resource: dict) -> dict:
    vec = {}
    for tag in resource.get('tags', []):
        for word in tag.lower().split():
            vec[word] = vec.get(word, 0) + 1
    return vec


def _user_topic_vector(user, topic: str, score: float) -> dict:
    """Change 5: Enriched user-topic vector using wrong questions, level, and speed signal."""
    weight = max(0.1, (100 - score) / 100)
    vec = {}

    # Topic name words
    for word in topic.lower().split():
        vec[word] = weight

    # Add words from wrong questions for this topic
    wrong_questions = user.wrong_questions or []
    for wq in wrong_questions:
        if wq.get('topic') == topic:
            question_text = wq.get('question', '').lower()
            for word in question_text.split():
                clean = word.strip('.,?()[]')
                if len(clean) > 3:
                    vec[clean] = vec.get(clean, 0) + (weight * 0.5)

    # Add level-based keywords
    level = (user.level or 'Beginner').lower()
    vec[level] = vec.get(level, 0) + 0.3

    # Add speed signal
    topic_time = user.topic_time or {}
    avg_time = topic_time.get(topic, 0)
    if avg_time > 120:
        vec['slow'] = 0.4
    elif avg_time < 30:
        vec['fast'] = 0.2

    return vec


def get_recommended_resources(user, top_n: int = 5) -> list:
    exam         = user.target_exam
    topic_scores = user.topic_scores or {}
    all_resources = GATE_RESOURCES if exam == 'GATE' else CAT_RESOURCES

    recommendations = []
    for topic, resources in all_resources.items():
        score    = topic_scores.get(topic, 30.0)
        user_vec = _user_topic_vector(user, topic, score)  # Change 5: pass user
        for res in resources:
            res_vec         = _resource_vector(res)
            sim             = _cosine_similarity(user_vec, res_vec)
            weakness_boost  = max(1.0, (100 - score) / 50)
            final_score     = sim * weakness_boost
            recommendations.append({
                'topic':       topic,
                'title':       res['title'],
                'url':         res['url'],
                'type':        res['type'],
                'tags':        res.get('tags', []),
                'topic_score': score,
                'relevance':   round(final_score, 4),
                'priority':    'high' if score < 50 else ('medium' if score < 70 else 'low'),
            })

    recommendations.sort(key=lambda x: -x['relevance'])
    return recommendations[:top_n]


def get_all_resources_by_topic(user) -> dict:
    exam         = user.target_exam
    topic_scores = user.topic_scores or {}
    all_resources = GATE_RESOURCES if exam == 'GATE' else CAT_RESOURCES

    result = {}
    for topic, resources in all_resources.items():
        score = topic_scores.get(topic, 30.0)
        result[topic] = {
            'score':     score,
            'status':    'weak' if score < 40 else ('moderate' if score < 70 else 'strong'),
            'resources': resources,
        }
    return result


# ── Study plan generation — Change 2 ──────────────────────────────────────────

def generate_study_plan(user) -> dict:
    """
    Change 2: Daily plan showing ALL topics every day.
    Time per topic is proportional to weakness (weak = more hrs, strong = less hrs).
    Total daily hours = user.daily_study_hours (set at registration).
    Regenerates after every mock submit.
    """
    exam          = user.target_exam
    level         = user.level or 'Beginner'
    topic_scores  = user.topic_scores or {}
    daily_hours   = getattr(user, 'daily_study_hours', None) or 4
    all_resources = GATE_RESOURCES if exam == 'GATE' else CAT_RESOURCES
    topics        = list(all_resources.keys())

    # ── Build per-topic allocation ────────────────────────────────────────────
    topic_allocs = []
    for topic in topics:
        score = topic_scores.get(topic, 50.0)

        # Weight: inverse of score — weak gets more time
        if score < 40:
            weight = 3.0
            status = 'weak'
            focus  = 'theory + easy problems'
        elif score < 70:
            weight = 2.0
            status = 'moderate'
            focus  = 'medium problems + PYQs'
        else:
            weight = 1.0
            status = 'strong'
            focus  = 'hard problems + speed drills'

        topic_allocs.append({
            'topic':  topic,
            'score':  round(score, 1),
            'weight': weight,
            'status': status,
            'focus':  focus,
        })

    # Normalize weights so total = daily_hours
    total_weight = sum(t['weight'] for t in topic_allocs) or 1
    for t in topic_allocs:
        t['hours'] = round((t['weight'] / total_weight) * daily_hours, 1)
        # Ensure minimum 0.1 hr per topic
        if t['hours'] < 0.1:
            t['hours'] = 0.1

    # Sort by score ascending (weakest first in display)
    topic_allocs.sort(key=lambda x: x['score'])

    # ── Change 4b: Only 1 week; Change 4c: Start from today's weekday ──────────
    today           = date.today()
    today_weekday   = today.weekday()  # Monday=0, Sunday=6
    DAY_LABELS_ORDERED = DAY_LABELS[today_weekday:] + DAY_LABELS[:today_weekday]

    # Change 4d: plan dates
    plan_start_date = datetime.combine(today, datetime.min.time())
    plan_end_date   = datetime.combine(today + timedelta(days=7), datetime.min.time())

    # ── Build 1 week × 7 days (Change 4b) ────────────────────────────────────
    weeks = []
    for week_num in range(1, 2):   # Change 4b: was range(1, 5)
        days = []
        for day_idx, day_label in enumerate(DAY_LABELS_ORDERED):   # Change 4c
            # Determine actual calendar date for this day
            day_date = today + timedelta(days=day_idx)
            is_weekend     = day_date.weekday() >= 5
            day_multiplier = 0.6 if is_weekend else 1.0

            day_topics = []
            for t in topic_allocs:
                hrs      = max(0.1, round(t['hours'] * day_multiplier, 1))
                activity = ACTIVITIES[t['status']][day_idx % 7]

                day_topics.append({
                    'topic':    t['topic'],
                    'hours':    hrs,
                    'score':    t['score'],
                    'status':   t['status'],
                    'focus':    t['focus'],
                    'activity': activity,
                    'date':     day_date.strftime('%Y-%m-%d'),
                })

            days.append({
                'day':         day_idx + 1,
                'label':       day_label,
                'date':        day_date.strftime('%Y-%m-%d'),
                'is_weekend':  is_weekend,
                'topics':      day_topics,
                'total_hours': round(sum(d['hours'] for d in day_topics), 1),
            })

        weeks.append({
            'week':             week_num,
            'days':             days,
            'topic_summary':    [{'topic': t['topic'], 'hours': t['hours'], 'score': t['score'], 'status': t['status']} for t in topic_allocs],
            'total_daily_hours': daily_hours,
        })

    weak_count  = len([t for t in topic_allocs if t['score'] < 40])
    overall_avg = round(sum(t['score'] for t in topic_allocs) / len(topic_allocs), 1) if topic_allocs else 0

    # Change 4e: mock reminder
    mock_reminder = f"Your study plan ends on {plan_end_date.strftime('%A, %d %B %Y')}. Take your mock test on that day to get your next week's plan."

    return {
        'weeks':              weeks,
        'exam_type':          exam,
        'level':              level,
        'daily_hours':        daily_hours,
        'topic_allocations':  topic_allocs,
        'generated_at':       datetime.utcnow().isoformat(),
        'total_weeks':        len(weeks),
        'total_weak':         weak_count,
        'overall_avg':        overall_avg,
        'summary':            _plan_summary(exam, level, weak_count, overall_avg, daily_hours),
        'top_resources':      get_recommended_resources(user, top_n=5),
        'plan_start_date':    plan_start_date.isoformat(),   # Change 4d
        'plan_end_date':      plan_end_date.isoformat(),     # Change 4d
        'mock_reminder':      mock_reminder,                  # Change 4e
    }


def _plan_summary(exam, level, weak_count, avg, daily_hours) -> str:
    if weak_count == 0:
        return f"All topics above 70% for {exam}. Your {daily_hours}h/day plan focuses on reaching 80%+ everywhere."
    elif weak_count <= 2:
        return f"{weak_count} topic(s) need focused work. Your {daily_hours}h/day {level}-level plan allocates more time to weak topics automatically."
    else:
        return f"{weak_count} topics need attention. Your {daily_hours}h/day plan distributes time based on your scores — weakest topics get the most hours daily."
