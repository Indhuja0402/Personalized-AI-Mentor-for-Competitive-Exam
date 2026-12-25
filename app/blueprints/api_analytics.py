"""
api_analytics.py
================
Returns full SHAP analysis + NLP explanation + cluster + topic scores.
"""
from flask import Blueprint, jsonify, request
from app.utils.jwt_helper import token_required
from app.services.ml_service import get_shap_values, get_cluster, generate_xai_explanation, CLUSTER_LABELS

api_analytics_bp = Blueprint('api_analytics', __name__, url_prefix='/api/analytics')


@api_analytics_bp.route('/', methods=['GET'])
@token_required
def get_analytics(current_user):
    topic_scores     = current_user.topic_scores or {}
    progress_history = current_user.progress_history or []

    shap_data = get_shap_values(current_user)
    cluster   = get_cluster(current_user)

    # Colour-code topic scores
    colored_scores = {}
    for topic, score in topic_scores.items():
        color = '#ef4444' if score < 50 else '#f59e0b' if score < 70 else '#10b981'
        colored_scores[topic] = {'score': score, 'color': color, 'status': 'weak' if score < 40 else ('moderate' if score < 70 else 'strong')}

    weak_topics   = sorted(topic_scores.items(), key=lambda x: x[1])[:5]
    strong_topics = sorted(topic_scores.items(), key=lambda x: -x[1])[:3]

    return jsonify({
        'topic_scores':     topic_scores,
        'colored_scores':   colored_scores,
        'progress_history': progress_history,
        'shap':             shap_data,
        'cluster':          cluster,
        'cluster_label':    CLUSTER_LABELS.get(cluster, 'Unknown'),
        'weak_topics':      [{'topic': t, 'score': s} for t, s in weak_topics],
        'strong_topics':    [{'topic': t, 'score': s} for t, s in strong_topics],
        'level':            current_user.level or 'Beginner',
        'total_attempted':  current_user.total_attempted or 0,
        'accuracy':         current_user.get_accuracy(),
        'streak_days':      current_user.streak_days or 0,
    }), 200


@api_analytics_bp.route('/explain', methods=['GET'])
@token_required
def get_explanation(current_user):
    """
    Full NLP explanation of why the user is weak/strong in each topic.
    Uses SHAP + Groq API. Cached in user.xai_explanation.
    Pass ?refresh=true to regenerate.
    """
    refresh = request.args.get('refresh', 'false').lower() == 'true'

    import json
    if current_user.xai_explanation and not refresh:
        try:
            cached = json.loads(current_user.xai_explanation)
            return jsonify({'ready': True, 'source': 'cache', **cached}), 200
        except Exception:
            pass

    explanation = generate_xai_explanation(current_user)
    return jsonify(explanation), 200
