from flask import Blueprint, request, jsonify
from app.utils.jwt_helper import token_required
from app.services.question_bank import get_questions_by_topic, get_questions_by_exam
from app.services.irt_service import DEFAULT_A, DEFAULT_B, theta_to_level
from datetime import datetime
import random

api_practice_bp = Blueprint('api_practice', __name__, url_prefix='/api/practice')


# ─────────────────────────────────────────────────────────────
# QUESTIONS
# ─────────────────────────────────────────────────────────────
@api_practice_bp.route('/questions', methods=['GET'])
@token_required
def get_questions(current_user):
    topic = request.args.get('topic')
    count = int(request.args.get('count', 10))

    if topic:
        all_q = get_questions_by_topic(topic, current_user.target_exam, count=100)

        # Fix 2: filter difficulty based on user's performance in THIS topic.
        # Uses topic_theta (IRT) if available, falls back to topic_scores.
        # This is practice-only — mock exam is unaffected.
        topic_theta  = current_user.topic_theta  or {}
        topic_scores = current_user.topic_scores or {}

        theta = topic_theta.get(topic)
        if theta is not None:
            if theta < -0.5:
                target_diff = 'easy'
            elif theta < 0.5:
                target_diff = 'medium'
            else:
                target_diff = 'hard'
        else:
            score = topic_scores.get(topic)
            if score is None:
                target_diff = 'medium'   # no data yet — use medium
            elif score < 50:
                target_diff = 'easy'
            elif score < 75:
                target_diff = 'medium'
            else:
                target_diff = 'hard'

        filtered = [q for q in all_q if q.get('difficulty') == target_diff]
        pool = filtered if filtered else all_q   # fallback: all difficulties
    else:
        pool = get_questions_by_exam(current_user.target_exam, count=100)

    selected = random.sample(pool, min(count, len(pool)))

    safe = [
        {
            'id':         str(q['id']),
            'topic':      q['topic'],
            'question':   q['question'],
            'options':    q['options'],
            'difficulty': q.get('difficulty', 'medium'),
        }
        for q in selected
    ]

    return jsonify({'questions': safe, 'difficulty_used': target_diff if topic else None}), 200


# ─────────────────────────────────────────────────────────────
# SUBMIT  (practice + mock — both go through here)
# ─────────────────────────────────────────────────────────────
@api_practice_bp.route('/submit', methods=['POST'])
@token_required
def submit(current_user):
    from app.services.question_bank import build_answer_map
    from app.services.ml_service import predict_level
    from app.services.irt_service import update_theta as irt_update

    data       = request.get_json()
    answers    = data.get('answers', {})
    time_taken = data.get('time_taken', {})
    mock_qs    = data.get('mock_questions', [])   # sent by mock exam frontend

    if mock_qs:
        q_map = {str(q['id']): q for q in mock_qs}
    else:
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
        q = q_map.get(str(qid))
        if not q:
            continue

        t    = q.get('topic', 'General')
        diff = q.get('difficulty', 'medium')
        sec  = time_taken.get(str(qid), 0)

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
                'qid':      str(qid),
                'topic':    t,
                'question': q['question'],
                'chosen':   selected,
                'correct':  q['answer'],
                'time':     sec,
            })

        answers_detail[str(qid)] = {
            'your_answer':    selected,
            'correct_answer': q['answer'],
            'is_correct':     is_correct,
            'explanation':    q.get('explanation', ''),
            'topic':          t,
            'difficulty':     diff,
        }

    total_q  = len(answers)
    accuracy = round((total_correct / total_q * 100) if total_q > 0 else 0, 1)

    # Per-topic scores
    new_topic_scores = {}
    for t, total in topic_total.items():
        correct = topic_correct.get(t, 0)
        new_topic_scores[t] = round((correct / total) * 100, 1)

    # EMA merge
    current_scores = current_user.topic_scores or {}
    for t, new_score in new_topic_scores.items():
        old_score = current_scores.get(t, new_score)
        current_scores[t] = round(0.60 * old_score + 0.40 * new_score, 1)

    # Level classification
    rule_level = 'Advanced' if accuracy >= 70 else 'Intermediate' if accuracy >= 40 else 'Beginner'
    ml_level   = predict_level(current_user)
    new_level  = ml_level if (current_user.total_attempted or 0) > 30 else rule_level

    # Difficulty breakdown
    diff_accuracy = {}
    for d in ('easy', 'medium', 'hard'):
        tot = diff_total.get(d, 0)
        diff_accuracy[d] = round((diff_correct.get(d, 0) / tot * 100) if tot > 0 else 0, 1)

    # Topic time EMA
    topic_time = current_user.topic_time or {}
    for t, total_sec in topic_time_sum.items():
        avg = total_sec / topic_total[t]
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

    # ── Change 1: Update topic_theta using IRT after every submit ──────────────
    topic_theta = current_user.topic_theta or {}
    for qid_str, detail in answers_detail.items():
        t       = detail['topic']
        diff    = detail['difficulty']
        correct = detail['is_correct']
        b       = DEFAULT_B.get(diff, 0.0)
        old_th  = topic_theta.get(t, 0.0)
        topic_theta[t] = irt_update(old_th, correct, DEFAULT_A, b)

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
    current_user.save()

    # ── Change 4a: Regenerate study plan ONLY after mock submit ───────────────
    if mock_qs:
        try:
            from app.services.recommendation_service import generate_study_plan
            from app.models.study_plan import StudyPlan
            from datetime import date, timedelta
            plan_data     = generate_study_plan(current_user)
            existing_plan = StudyPlan.objects(user=current_user).order_by('-generated_at').first()
            plan_start    = datetime.utcnow()
            plan_end      = datetime.utcnow() + timedelta(days=7)
            if existing_plan:
                existing_plan.weeks          = plan_data['weeks']
                existing_plan.generated_at   = plan_start
                existing_plan.exam_type      = current_user.target_exam
                existing_plan.plan_start_date = plan_start
                existing_plan.plan_end_date   = plan_end
                existing_plan.save()
            else:
                StudyPlan(
                    user             = current_user,
                    weeks            = plan_data['weeks'],
                    exam_type        = current_user.target_exam,
                    generated_at     = plan_start,
                    plan_start_date  = plan_start,
                    plan_end_date    = plan_end,
                ).save()
        except Exception as e:
            print(f"Study plan update error: {e}")

    # ── Change 1: SHAP recalculation after every mock submit ──────────────────
    if mock_qs:
        try:
            from app.services.ml_service import get_shap_values
            get_shap_values(current_user)
        except Exception as e:
            print(f"SHAP recalculation error: {e}")

    weak_topics   = sorted([(t, s) for t, s in new_topic_scores.items() if s < 50],  key=lambda x: x[1])
    strong_topics = sorted([(t, s) for t, s in new_topic_scores.items() if s >= 70], key=lambda x: -x[1])

    return jsonify({
        'total_questions': total_q,
        'correct_answers': total_correct,
        'accuracy':        accuracy,
        'new_level':       new_level,
        'topic_scores':    new_topic_scores,
        'updated_scores':  current_scores,
        'diff_accuracy':   diff_accuracy,
        'answers_detail':  answers_detail,
        'topic_theta':     topic_theta,
        'weak_topics':     [{'topic': t, 'score': s} for t, s in weak_topics],
        'strong_topics':   [{'topic': t, 'score': s} for t, s in strong_topics],
    }), 200


# ─────────────────────────────────────────────────────────────
# HELPER — IRT-based difficulty picker
# ─────────────────────────────────────────────────────────────
def pick_by_difficulty(questions, user_topic_scores, user_topic_theta, total):
    result   = []
    by_topic = {}
    for q in questions:
        by_topic.setdefault(q['topic'], []).append(q)

    for topic, qs in by_topic.items():
        theta = user_topic_theta.get(topic, 0.0)

        if theta < -0.5:
            diff = 'easy'
        elif theta < 0.5:
            diff = 'medium'
        else:
            diff = 'hard'

        filtered = [q for q in qs if q.get('difficulty') == diff]
        if not filtered:
            filtered = qs   # fallback
        result.extend(random.sample(filtered, min(2, len(filtered))))

    remaining = total - len(result)
    leftover  = [q for q in questions if q not in result]
    if remaining > 0 and leftover:
        result += random.sample(leftover, min(remaining, len(leftover)))

    return result[:total]


# ─────────────────────────────────────────────────────────────
# MOCK EXAM QUESTIONS
# ─────────────────────────────────────────────────────────────
@api_practice_bp.route('/mock/questions', methods=['GET'])
@token_required
def mock_exam_questions(current_user):
    from app.services.question_bank import ALL_GATE_QUESTIONS, ALL_CAT_QUESTIONS

    exam        = current_user.target_exam
    user_scores = current_user.topic_scores or {}
    user_theta  = current_user.topic_theta  or {}   # Change 1

    if exam == 'GATE':
        apt_keywords = ['verbal', 'numerical', 'aptitude']

        def is_apt(q):
            return any(k in q['topic'].lower() for k in apt_keywords)

        apt  = [q for q in ALL_GATE_QUESTIONS if is_apt(q)]
        core = [q for q in ALL_GATE_QUESTIONS if not is_apt(q)]

        selected = pick_by_difficulty(apt,  user_scores, user_theta, 10) + \
                   pick_by_difficulty(core, user_scores, user_theta, 55)
    else:
        selected = pick_by_difficulty(ALL_CAT_QUESTIONS, user_scores, user_theta, 66)

    safe = [{
        'id':         str(q['id']),
        'topic':      q['topic'],
        'question':   q['question'],
        'options':    q['options'],
        'difficulty': q.get('difficulty', 'medium'),
        'answer':     q['answer'],
    } for q in selected]

    return jsonify({'questions': safe}), 200


# ─────────────────────────────────────────────────────────────
# ADAPTIVE PRACTICE QUESTIONS
# ─────────────────────────────────────────────────────────────
@api_practice_bp.route('/adaptive', methods=['GET'])
@token_required
def adaptive_questions(current_user):
    from app.services.question_bank import ALL_GATE_QUESTIONS, ALL_CAT_QUESTIONS

    count       = int(request.args.get('count', 10))
    user_scores = current_user.topic_scores or {}
    user_theta  = current_user.topic_theta  or {}
    pool        = ALL_GATE_QUESTIONS if current_user.target_exam == 'GATE' else ALL_CAT_QUESTIONS

    by_topic = {}
    for q in pool:
        by_topic.setdefault(q['topic'], []).append(q)

    selected = []
    for topic, qs in by_topic.items():
        theta = user_theta.get(topic, 0.0)
        if theta < -0.5:
            diff = 'easy'
        elif theta < 0.5:
            diff = 'medium'
        else:
            diff = 'hard'

        filtered = [q for q in qs if q.get('difficulty') == diff] or qs
        selected.extend(random.sample(filtered, min(2, len(filtered))))

    random.shuffle(selected)
    selected = selected[:count]

    safe = [{
        'id':         str(q['id']),
        'topic':      q['topic'],
        'question':   q['question'],
        'options':    q['options'],
        'difficulty': q.get('difficulty', 'medium'),
    } for q in selected]

    return jsonify({'questions': safe}), 200


# ─────────────────────────────────────────────────────────────
# IRT ADAPTIVE — next question based on theta
# ─────────────────────────────────────────────────────────────
@api_practice_bp.route('/irt/next', methods=['POST'])
@token_required
def irt_next_question(current_user):
    from app.services.irt_service import update_theta, pick_next_question
    from app.services.question_bank import ALL_GATE_QUESTIONS, ALL_CAT_QUESTIONS

    data        = request.get_json()
    topic       = data.get('topic')
    answered    = set(data.get('answered', []))
    last_answer = data.get('last_answer')

    topic_theta = current_user.topic_theta or {}
    theta       = topic_theta.get(topic, 0.0)

    if last_answer:
        b     = DEFAULT_B.get(last_answer.get('difficulty', 'medium'), 0.0)
        theta = update_theta(theta, last_answer['correct'], DEFAULT_A, b)
        topic_theta[topic]       = theta
        current_user.topic_theta = topic_theta
        current_user.save()

    pool       = ALL_GATE_QUESTIONS if current_user.target_exam == 'GATE' else ALL_CAT_QUESTIONS
    topic_pool = [q for q in pool if q['topic'] == topic] if topic else pool

    next_q = pick_next_question(theta, topic_pool, answered)
    if not next_q:
        return jsonify({'done': True, 'theta': theta}), 200

    return jsonify({
        'question': {
            'id':         str(next_q['id']),
            'topic':      next_q['topic'],
            'question':   next_q['question'],
            'options':    next_q['options'],
            'difficulty': next_q.get('difficulty', 'medium'),
        },
        'theta': theta,
        'level': theta_to_level(theta),
        'done':  False,
    }), 200
