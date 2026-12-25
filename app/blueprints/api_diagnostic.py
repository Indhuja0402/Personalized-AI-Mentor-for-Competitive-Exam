"""
api_diagnostic.py
=================
Diagnostic test: 65 questions (20 easy / 32 medium / 13 hard)
Prioritises real exam questions (GATE 2020-2025, CAT 2025).
Classifies user as Beginner / Intermediate / Advanced after submission.

Change 1: After submit, initializes topic_theta from scores for IRT.
Change 4: Sets diagnostic_done = True after first submit.
"""

from flask import Blueprint, request, jsonify
from app.utils.jwt_helper import token_required
from app.services.question_bank import ALL_GATE_QUESTIONS, ALL_CAT_QUESTIONS, build_answer_map
from app.services.ml_service import predict_level
from app.models.diagnostic import DiagnosticResult
from datetime import datetime
import random

api_diagnostic_bp = Blueprint('api_diagnostic', __name__, url_prefix='/api/diagnostic')

TOTAL_QUESTIONS = 65
DISTRIBUTION    = {'easy': 20, 'medium': 32, 'hard': 13}


def _pick_diagnostic_questions(exam_type: str) -> list:
    pool = ALL_GATE_QUESTIONS if exam_type == 'GATE' else ALL_CAT_QUESTIONS

    def is_real(q):
        src = q.get('source', '')
        return any(str(y) in src for y in range(2018, 2026))

    result = []
    for diff, count in DISTRIBUTION.items():
        by_diff = [q for q in pool if q.get('difficulty') == diff]
        real    = [q for q in by_diff if is_real(q)]
        others  = [q for q in by_diff if not is_real(q)]

        picked  = random.sample(real, min(count, len(real)))
        remaining = count - len(picked)
        if remaining > 0:
            picked += random.sample(others, min(remaining, len(others)))
        result.extend(picked)

    random.shuffle(result)
    return result


def _classify_level(accuracy: float, topic_scores: dict) -> str:
    if accuracy >= 70:
        return 'Advanced'
    elif accuracy >= 40:
        return 'Intermediate'
    return 'Beginner'


# ── Routes ─────────────────────────────────────────────────────────────────────

@api_diagnostic_bp.route('/questions', methods=['GET'])
@token_required
def get_questions(current_user):
    questions = _pick_diagnostic_questions(current_user.target_exam)

    safe = [{
        'id':         q['id'],
        'topic':      q['topic'],
        'question':   q['question'],
        'options':    q['options'],
        'difficulty': q.get('difficulty', 'medium'),
        'source':     q.get('source', ''),
        'year':       q.get('year', ''),
    } for q in questions]

    return jsonify({
        'questions':    safe,
        'total':        len(safe),
        'distribution': DISTRIBUTION,
        'exam_type':    current_user.target_exam,
    }), 200


@api_diagnostic_bp.route('/submit', methods=['POST'])
@token_required
def submit(current_user):
    data       = request.get_json()
    answers    = data.get('answers', {})
    time_taken = data.get('time_taken', {})

    q_map = build_answer_map(current_user.target_exam)

    topic_correct  = {}
    topic_total    = {}
    topic_time_sum = {}
    wrong_entries  = []
    answers_detail = {}
    total_correct  = 0

    diff_correct = {'easy': 0, 'medium': 0, 'hard': 0}
    diff_total   = {'easy': 0, 'medium': 0, 'hard': 0}

    for qid, selected in answers.items():
        q = q_map.get(qid)
        if not q:
            continue

        t    = q['topic']
        diff = q.get('difficulty', 'medium')
        sec  = time_taken.get(qid, 0)

        topic_total[t]    = topic_total.get(t, 0) + 1
        topic_time_sum[t] = topic_time_sum.get(t, 0) + sec
        diff_total[diff]  = diff_total.get(diff, 0) + 1

        is_correct = (selected == q['answer'])
        if is_correct:
            total_correct += 1
            topic_correct[t]   = topic_correct.get(t, 0) + 1
            diff_correct[diff] = diff_correct.get(diff, 0) + 1
        else:
            wrong_entries.append({
                'qid':      qid,
                'topic':    t,
                'question': q['question'],
                'chosen':   selected,
                'correct':  q['answer'],
                'time':     sec,
            })

        answers_detail[qid] = {
            'your_answer':    selected,
            'correct_answer': q['answer'],
            'is_correct':     is_correct,
            'explanation':    q.get('explanation', ''),
            'topic':          t,
            'difficulty':     diff,
        }

    total_q  = len(answers)
    accuracy = round((total_correct / total_q * 100) if total_q > 0 else 0, 1)

    new_topic_scores = {}
    for t, total in topic_total.items():
        correct = topic_correct.get(t, 0)
        new_topic_scores[t] = round((correct / total) * 100, 1)

    current_scores = current_user.topic_scores or {}
    for t, new_score in new_topic_scores.items():
        old_score = current_scores.get(t, new_score)
        current_scores[t] = round(0.60 * old_score + 0.40 * new_score, 1)

    ml_level   = predict_level(current_user)
    rule_level = _classify_level(accuracy, new_topic_scores)
    new_level  = ml_level if (current_user.total_attempted or 0) > 30 else rule_level

    diff_accuracy = {}
    for d in ('easy', 'medium', 'hard'):
        tot = diff_total.get(d, 0)
        diff_accuracy[d] = round((diff_correct.get(d, 0) / tot * 100) if tot > 0 else 0, 1)

    topic_time = current_user.topic_time or {}
    for t, total_sec in topic_time_sum.items():
        cnt = topic_total[t]
        avg = total_sec / cnt
        old = topic_time.get(t, avg)
        topic_time[t] = round(0.7 * old + 0.3 * avg, 1)

    topic_attempted = current_user.topic_attempted or {}
    for t, cnt in topic_total.items():
        topic_attempted[t] = topic_attempted.get(t, 0) + cnt

    topic_wrong = current_user.topic_wrong or {}
    for t, cnt in topic_total.items():
        wrong_cnt = cnt - topic_correct.get(t, 0)
        topic_wrong[t] = topic_wrong.get(t, 0) + wrong_cnt

    option_patterns = current_user.option_patterns or {}
    for entry in wrong_entries:
        c = entry['chosen']
        if c:
            safe_key = str(c)[:20].replace('.', '').replace(' ', '_').replace('$', '').strip('_') or 'unknown'
            option_patterns[safe_key] = option_patterns.get(safe_key, 0) + 1

    history = current_user.progress_history or []
    history.append({
        'date':         datetime.utcnow().isoformat(),
        'accuracy':     accuracy,
        'topic_scores': dict(current_scores),
    })

    all_wrong = (current_user.wrong_questions or []) + wrong_entries

    # ── Change 1: Initialize topic_theta from diagnostic scores ────────────────
    topic_theta = current_user.topic_theta or {}
    for t, score in new_topic_scores.items():
        if score < 40:
            topic_theta[t] = -1.0   # weak   → easy zone
        elif score < 70:
            topic_theta[t] = 0.0    # moderate → medium zone
        else:
            topic_theta[t] = 1.0    # strong → hard zone

    # ── Change 4: Mark diagnostic as done ─────────────────────────────────────
    current_user.topic_scores     = current_scores
    current_user.total_attempted  = (current_user.total_attempted or 0) + total_q
    current_user.total_correct    = (current_user.total_correct or 0) + total_correct
    current_user.level            = new_level
    current_user.topic_attempted  = topic_attempted
    current_user.topic_wrong      = topic_wrong
    current_user.topic_time       = topic_time
    current_user.wrong_questions  = all_wrong[-100:]
    current_user.option_patterns  = option_patterns
    current_user.progress_history = history[-30:]
    current_user.topic_theta      = topic_theta   # Change 1
    current_user.diagnostic_done  = True           # Change 4
    current_user.save()

    # Change 4a: Study plan is NOT generated after diagnostic — only after mock submit.

    DiagnosticResult(
        user            = current_user,
        topic_scores    = new_topic_scores,
        total_questions = total_q,
        correct_answers = total_correct,
        accuracy        = accuracy,
        predicted_level = new_level,
        taken_at        = datetime.utcnow(),
    ).save()

    weak_topics   = sorted([(t, s) for t, s in new_topic_scores.items() if s < 50],  key=lambda x: x[1])
    strong_topics = sorted([(t, s) for t, s in new_topic_scores.items() if s >= 70], key=lambda x: -x[1])

    return jsonify({
        'total_questions':  total_q,
        'correct_answers':  total_correct,
        'accuracy':         accuracy,
        'new_level':        new_level,
        'topic_scores':     new_topic_scores,
        'updated_scores':   current_scores,
        'diff_accuracy':    diff_accuracy,
        'weak_topics':      [{'topic': t, 'score': s} for t, s in weak_topics],
        'strong_topics':    [{'topic': t, 'score': s} for t, s in strong_topics],
        'answers_detail':   answers_detail,
        'topic_theta':      topic_theta,
        'classification': {
            'level':    new_level,
            'accuracy': accuracy,
            'message':  _level_message(new_level, accuracy),
        }
    }), 200


def _level_message(level: str, accuracy: float) -> str:
    msgs = {
        'Beginner':     f'You scored {accuracy}%. Focus on building fundamentals — the study plan will start from basics.',
        'Intermediate': f'You scored {accuracy}%. Good foundation! The plan will strengthen weak areas and introduce harder topics.',
        'Advanced':     f'Excellent! {accuracy}% accuracy. The plan will focus on hard GATE-level problems and exam strategy.',
    }
    return msgs.get(level, '')
