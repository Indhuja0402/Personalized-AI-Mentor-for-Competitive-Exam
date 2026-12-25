"""
ML Service: RandomForest + KMeans + SHAP
Trains on synthetic data scaled to 0-1 (topic scores stored as 0-100 are divided by 100).
"""
import os
import numpy as np
import joblib
import random
from pathlib import Path

MODEL_DIR       = Path('ml/models')
RF_PATH_GATE    = MODEL_DIR / 'rf_gate.pkl'
SCALER_PATH_GATE= MODEL_DIR / 'scaler_gate.pkl'
KMEANS_PATH_GATE= MODEL_DIR / 'kmeans_gate.pkl'
RF_PATH_CAT     = MODEL_DIR / 'rf_cat.pkl'
SCALER_PATH_CAT = MODEL_DIR / 'scaler_cat.pkl'
KMEANS_PATH_CAT = MODEL_DIR / 'kmeans_cat.pkl'

GATE_TOPICS = [
    'Algorithms', 'DBMS', 'Computer Networks', 'Compiler Design',
    'Data Structures', 'Computer Organization', 'Verbal Ability', 'Numerical Ability'
]

CAT_TOPICS = [
    'Reading Comprehension', 'Logical Reasoning', 'Verbal Ability',
    'Algebra', 'Sequences & Series', 'Arithmetic', 'Probability',
    'Geometry', 'Permutations & Combinations', 'Mixture & Alligation',
    'Time & Distance', 'Simple & Compound Interest'
]

LEVEL_MAP     = {0: 'Beginner', 1: 'Intermediate', 2: 'Advanced'}
LEVEL_REVERSE = {'Beginner': 0, 'Intermediate': 1, 'Advanced': 2}

CLUSTER_LABELS = {0: 'Consistent Learner', 1: 'Sporadic Learner', 2: 'High Performer'}


def _generate_data(n=2000, topics=None):
    if topics is None:
        topics = GATE_TOPICS
    n_topics = len(topics)
    rng = np.random.RandomState(42)
    X_list, y_list = [], []

    for label, (alpha, beta, att_lo, att_hi, acc_a, acc_b, spd_lo, spd_hi) in enumerate([
        (1.5, 5, 5, 80,   2, 5, 0.3, 0.9),   # Beginner
        (3,   3, 50, 200, 4, 4, 0.5, 1.2),   # Intermediate
        (5,   2, 150,500, 6, 2, 0.8, 1.5),   # Advanced
    ]):
        n_class = n // 3 if label < 2 else n - 2 * (n // 3)
        ts       = rng.beta(alpha, beta, size=(n_class, n_topics))
        attempts = rng.randint(att_lo, att_hi, size=n_class)
        accuracy = rng.beta(acc_a, acc_b, size=n_class)
        speed    = rng.uniform(spd_lo, spd_hi, size=n_class)
        labels   = np.full(n_class, label, dtype=int)
        # 5% noise
        noise_idx = rng.choice(n_class, size=int(0.05 * n_class), replace=False)
        labels[noise_idx] = rng.choice([x for x in range(3) if x != label], size=len(noise_idx))
        X_list.append(np.column_stack([ts, attempts, accuracy, speed]))
        y_list.append(labels)

    X = np.vstack(X_list)
    y = np.concatenate(y_list)
    idx = np.random.permutation(len(y))
    return X[idx], y[idx]


def train_models():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    if all(p.exists() for p in [RF_PATH_GATE, SCALER_PATH_GATE, KMEANS_PATH_GATE,
                                  RF_PATH_CAT,  SCALER_PATH_CAT,  KMEANS_PATH_CAT]):
        print("   ML models already cached.")
        return

    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    print("   Generating training data...")

    for exam, topics, rf_path, sc_path, km_path, n in [
        ('GATE', GATE_TOPICS, RF_PATH_GATE, SCALER_PATH_GATE, KMEANS_PATH_GATE, 2000),
        ('CAT',  CAT_TOPICS,  RF_PATH_CAT,  SCALER_PATH_CAT,  KMEANS_PATH_CAT,  1000),
    ]:
        X, y   = _generate_data(n=n, topics=topics)
        scaler = StandardScaler()
        Xs     = scaler.fit_transform(X)
        rf     = RandomForestClassifier(n_estimators=150, max_depth=10, random_state=42,
                                         class_weight='balanced', min_samples_leaf=3)

        if exam == 'GATE':
            cv     = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
            scores = cross_val_score(rf, Xs, y, cv=cv, scoring='accuracy')
            print(f"   {exam} RF CV: {scores.mean():.3f} ± {scores.std():.3f}")

        rf.fit(Xs, y)
        kmeans = KMeans(n_clusters=3, random_state=42, n_init=10)
        kmeans.fit(Xs)

        joblib.dump(rf,     rf_path)
        joblib.dump(scaler, sc_path)
        joblib.dump(kmeans, km_path)

    print("   ✅ All models trained and saved.")


def _build_features(user, topics):
    """Convert user data to model feature vector. topic_scores are 0-100 → divide by 100."""
    scores   = [user.topic_scores.get(t, 30.0) / 100.0 for t in topics]
    attempted = user.total_attempted or 0
    accuracy  = (user.get_accuracy() or 0) / 100.0
    speed     = min(1.5, attempted / 100.0)
    return np.array(scores + [attempted, accuracy, speed]).reshape(1, -1)


def predict_level(user) -> str:
    try:
        exam     = user.target_exam
        topics   = GATE_TOPICS if exam == 'GATE' else CAT_TOPICS
        rf_path  = RF_PATH_GATE if exam == 'GATE' else RF_PATH_CAT
        sc_path  = SCALER_PATH_GATE if exam == 'GATE' else SCALER_PATH_CAT

        if not rf_path.exists():
            train_models()

        rf     = joblib.load(rf_path)
        scaler = joblib.load(sc_path)
        feat   = _build_features(user, topics)
        pred   = rf.predict(scaler.transform(feat))[0]
        return LEVEL_MAP[pred]
    except Exception as e:
        print(f"predict_level error: {e}")
        return _rule_based_level(user)


def _rule_based_level(user) -> str:
    acc = user.get_accuracy()
    if acc >= 70 and (user.total_attempted or 0) >= 50:
        return 'Advanced'
    elif acc >= 40 and (user.total_attempted or 0) >= 20:
        return 'Intermediate'
    return 'Beginner'


def get_shap_values(user) -> dict:
    """SHAP feature importance with STRONG fallback using feature_importances_."""
    try:
        exam     = user.target_exam
        topics   = GATE_TOPICS if exam == 'GATE' else CAT_TOPICS
        rf_path  = RF_PATH_GATE if exam == 'GATE' else RF_PATH_CAT
        sc_path  = SCALER_PATH_GATE if exam == 'GATE' else SCALER_PATH_CAT

        if not rf_path.exists():
            return {}

        rf      = joblib.load(rf_path)
        scaler  = joblib.load(sc_path)
        feat    = _build_features(user, topics)
        feat_s  = scaler.transform(feat)
        feature_names = topics + ['Total Attempted', 'Accuracy', 'Speed']

        try:
            import shap
            explainer   = shap.TreeExplainer(rf)
            shap_values = explainer.shap_values(feat_s)
            pred_class  = int(rf.predict(feat_s)[0])
            sv = shap_values[pred_class][0] if isinstance(shap_values, list) else shap_values[0]
            raw = {name: float(val) for name, val in zip(feature_names, sv)}
        except ImportError:
            # Fallback: global feature importances personalised by user's scores
            fi   = rf.feature_importances_
            raw  = {}
            for i, name in enumerate(feature_names):
                base = float(fi[i])
                if name in topics:
                    score = user.topic_scores.get(name, 30.0) / 100.0
                    # Amplify importance for weak topics (model cares more about gaps)
                    raw[name] = base * (1 + (1 - score))
                else:
                    raw[name] = base

        # Separate topic SHAP from non-topic
        topic_shap = {k: abs(v) for k, v in raw.items() if k in topics}
        meta_shap  = {k: abs(v) for k, v in raw.items() if k not in topics}

        # Normalise topic shap to 0-100 scale
        t_total = sum(topic_shap.values()) or 1
        topic_shap_pct = {k: round(v / t_total * 100, 1) for k, v in topic_shap.items()}

        # Sort both by descending importance
        topic_shap_pct = dict(sorted(topic_shap_pct.items(), key=lambda x: -x[1]))
        m_total = sum(meta_shap.values()) or 1
        meta_shap_pct  = {k: round(v / m_total * 100, 1) for k, v in meta_shap.items()}

        return {
            'topic_importance':  topic_shap_pct,
            'meta_importance':   meta_shap_pct,
            'predicted_level':   LEVEL_MAP.get(int(rf.predict(feat_s)[0]), 'Unknown'),
        }
    except Exception as e:
        print(f"SHAP error: {e}")
        return {}


def get_cluster(user) -> int:
    try:
        exam    = user.target_exam
        topics  = GATE_TOPICS if exam == 'GATE' else CAT_TOPICS
        sc_path = SCALER_PATH_GATE if exam == 'GATE' else SCALER_PATH_CAT
        km_path = KMEANS_PATH_GATE if exam == 'GATE' else KMEANS_PATH_CAT

        if not km_path.exists():
            return 0

        scaler  = joblib.load(sc_path)
        kmeans  = joblib.load(km_path)
        feat    = _build_features(user, topics)
        feat_s  = scaler.transform(feat)
        return int(kmeans.predict(feat_s)[0])
    except Exception as e:
        return 0


def generate_xai_explanation(user) -> dict:
    """
    Generate a detailed, personalised NLP explanation of the user's performance
    using SHAP values + Groq API. Falls back to rule-based if no API key.
    """
    import json, re, os

    topic_scores    = user.topic_scores or {}
    topic_time      = user.topic_time or {}
    topic_wrong     = user.topic_wrong or {}
    topic_attempted = user.topic_attempted or {}
    wrong_questions = user.wrong_questions or []
    option_patterns = user.option_patterns or {}

    if not topic_scores:
        return {'ready': False, 'message': 'Complete the diagnostic test first to see your AI analysis.'}

    shap_data = get_shap_values(user)
    cluster   = get_cluster(user)

    topic_importance = shap_data.get('topic_importance', {})
    meta_importance  = shap_data.get('meta_importance', {})

    # Build rich per-topic stats
    topic_details = []
    for topic, score in sorted(topic_scores.items(), key=lambda x: x[1]):
        attempted   = topic_attempted.get(topic, 0)
        wrong       = topic_wrong.get(topic, 0)
        correct     = attempted - wrong
        avg_time    = round(topic_time.get(topic, 0), 1)
        ml_impact   = topic_importance.get(topic, 0.0)

        recent_wrong = [
            {'question': w['question'][:80], 'chosen': w['chosen'], 'correct': w['correct']}
            for w in wrong_questions if w.get('topic') == topic
        ][:2]

        topic_details.append({
            'topic':          topic,
            'score':          score,
            'attempted':      attempted,
            'correct':        correct,
            'wrong':          wrong,
            'avg_time_sec':   avg_time,
            'ml_impact_pct':  round(ml_impact, 1),
            'recent_wrong':   recent_wrong,
        })

    top_wrong_option = ''
    if option_patterns:
        top = max(option_patterns.items(), key=lambda x: x[1], default=None)
        if top and top[1] > 1:
            top_wrong_option = f"Option '{top[0]}' (chosen wrongly {top[1]} times)"

    learner_type = CLUSTER_LABELS.get(cluster, 'Developing Learner')

    # ── Change 3: Plain English mentor-tone prompt ─────────────────────────────
    student_name = user.name.split()[0] if user.name else 'there'

    # Rank topics by impact for natural language ordering
    sorted_by_impact = sorted(topic_importance.items(), key=lambda x: -x[1])
    impact_rank_desc = ['biggest drag', 'second biggest drag', 'third biggest drag',
                        'fourth biggest drag', 'fifth biggest drag']
    impact_labels = {}
    for i, (t, _) in enumerate(sorted_by_impact):
        impact_labels[t] = impact_rank_desc[i] if i < len(impact_rank_desc) else 'also affecting your level'

    prompt = f"""You are a friendly personal exam mentor talking directly to a student named {student_name}.
Write in plain, warm, conversational English — like a knowledgeable friend explaining things clearly.

Use ZERO technical terms. Do NOT say: "SHAP value", "feature contribution", "theta", "IRT", "ML model", "cluster", "vector", "coefficient", or any data-science jargon.

Student: {student_name}
Exam: {user.target_exam}
Current Level: {user.level}
Total Questions Attempted: {user.total_attempted}
Overall Accuracy: {user.get_accuracy()}%
Most frequent wrong-answer pattern: {top_wrong_option or 'No clear pattern yet'}

Topic-by-topic breakdown (sorted weakest to strongest):
{json.dumps(topic_details, indent=2)}

How much each topic is dragging down or boosting their level (higher % = bigger effect):
{json.dumps(topic_importance, indent=2)}

Impact rank mapping: {json.dumps(impact_labels)}

Generate a JSON report with this EXACT structure (fill every field with plain English sentences — NO jargon):
{{
  "headline": "One punchy, friendly sentence naming the student and their current situation",
  "learner_type_explanation": "2 sentences describing what kind of learner {student_name} is right now, based on their pattern — use words like 'consistent', 'sporadic', 'high-performing', 'building momentum'",
  "summary": "3-4 plain-English sentences: what level they are, what their biggest strength is (name the topic and score), what is pulling them back the most (name the topic and score), and one key observation",
  "strengths": [
    {{"topic": "...", "reason": "Plain English: e.g. You're getting 8 out of 10 right here — this is the main reason you're not still at Beginner level"}}
  ],
  "weaknesses": [
    {{
      "topic": "...",
      "score": 0,
      "ml_impact": "Plain English describing HOW MUCH this topic is hurting their level, e.g. 'This is your {impact_labels.get(sorted_by_impact[0][0] if sorted_by_impact else '', 'biggest drag')} — fixing this one topic alone could push you to the next level'",
      "root_cause": "Plain English cause: too many wrong answers? running out of time? making careless mistakes on easy questions?",
      "specific_action": "ONE very specific action — name the exact concept, e.g. 'Spend 30 min every day on B+ tree problems and SQL transaction questions — these are where most of your wrong answers are coming from'"
    }}
  ],
  "pattern_insight": "2 sentences about the student's mistake patterns — use actual numbers and topic names, mention time issues if avg_time > 90s",
  "this_week_focus": "The single most important thing for THIS WEEK — be very specific: name the topic, the concept, and how many hours",
  "motivational_note": "A short, genuine encouragement using the student's actual name and real data — acknowledge what they've done well"
}}

Key rules:
- Address the student directly as '{student_name}' in headline and motivational note
- In ml_impact: say things like 'This is dragging your level down the most' or 'This is the second biggest reason you haven't reached Advanced yet' — never say 'SHAP' or 'feature importance'
- If avg_time_sec > 90 for a topic: say 'You're spending too long on each question here — work on speed'
- Strengths: only topics with score >= 60
- Weaknesses: all topics with score < 60, ordered by impact (biggest impact first)
- Return ONLY the JSON — no markdown, no preamble, no extra text"""

    groq_key = os.getenv('GROQ_API_KEY')
    if not groq_key:
        return _rule_based_fallback(topic_details, topic_importance, user, learner_type)

    try:
        from groq import Groq
        client   = Groq(api_key=groq_key)
        response = client.chat.completions.create(
            model='llama-3.3-70b-versatile',
            messages=[
                {'role': 'system', 'content': 'You are a friendly personal exam mentor. Write in plain English like a knowledgeable friend. Use zero technical jargon. Respond with valid JSON only — no markdown, no extra text.'},
                {'role': 'user',   'content': prompt},
            ],
            max_tokens=2000,
            temperature=0.3,
        )
        text = response.choices[0].message.content.strip()
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text).strip()

        result = json.loads(text)
        user.xai_explanation = json.dumps(result)
        user.save()
        return {'ready': True, 'source': 'groq', **result}

    except Exception as e:
        print(f"Groq XAI error: {e}")
        return _rule_based_fallback(topic_details, topic_importance, user, learner_type)


def _rule_based_fallback(topic_details, topic_importance, user, learner_type) -> dict:
    """Fallback rule-based XAI when Groq is unavailable."""
    weak     = [t for t in topic_details if t['score'] < 60]
    strong   = [t for t in topic_details if t['score'] >= 70]
    worst    = weak[0] if weak else None
    best     = strong[-1] if strong else None

    weaknesses = []
    for t in weak[:4]:
        impact = topic_importance.get(t['topic'], 0)
        time_note = ' You are also spending too long per question on this topic.' if t['avg_time_sec'] > 90 else ''
        weaknesses.append({
            'topic':           t['topic'],
            'score':           t['score'],
            'ml_impact':       f"This topic has {impact:.1f}% influence on your level prediction.",
            'root_cause':      f"You got {t['correct']}/{t['attempted']} correct ({t['score']}%).{time_note}",
            'specific_action': f"Dedicate one week to {t['topic']}: 2 hours theory + 15 practice problems daily.",
        })

    strengths = [{'topic': t['topic'], 'reason': f"Score: {t['score']}% with {t['correct']}/{t['attempted']} correct."} for t in strong[:2]]

    return {
        'ready':                  True,
        'source':                 'fallback',
        'headline':               f"You're a {user.level} — {user.get_accuracy()}% overall accuracy.",
        'learner_type_explanation': f"You are classified as a {learner_type}. Focus on consistency.",
        'summary':                (
            f"Level: {user.level} with {user.get_accuracy()}% accuracy across {user.total_attempted} questions. "
            f"{'Strongest topic: ' + best['topic'] + '.' if best else ''} "
            f"{'Biggest weakness: ' + worst['topic'] + ' at ' + str(worst['score']) + '%.' if worst else ''}"
        ),
        'strengths':              strengths,
        'weaknesses':             weaknesses,
        'pattern_insight':        'Complete more practice to reveal detailed mistake patterns.',
        'this_week_focus':        f"Focus on {worst['topic']} this week." if worst else 'Maintain your current pace.',
        'motivational_note':      f"You've attempted {user.total_attempted} questions — keep going!",
    }
