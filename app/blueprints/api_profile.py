from flask import Blueprint, request, jsonify
import bcrypt
from app.utils.jwt_helper import token_required

api_profile_bp = Blueprint('api_profile', __name__, url_prefix='/api/profile')


@api_profile_bp.route('/update', methods=['PUT'])
@token_required
def update_profile(current_user):
    data = request.get_json()

    if 'name' in data and data['name'].strip():
        current_user.name = data['name'].strip()

    if 'target_exam' in data and data['target_exam'] in ['GATE', 'CAT']:
        current_user.target_exam = data['target_exam']

    # Support updating password via this route too (with current_password + new_password)
    cur_pw  = data.get('current_password', '')
    new_pw  = data.get('new_password', '')
    if cur_pw and new_pw:
        if not bcrypt.checkpw(cur_pw.encode(), current_user.password_hash.encode()):
            return jsonify({'error': 'Current password is incorrect'}), 400
        if len(new_pw) < 6:
            return jsonify({'error': 'New password must be at least 6 characters'}), 400
        current_user.password_hash = bcrypt.hashpw(new_pw.encode(), bcrypt.gensalt()).decode()

    # Legacy: plain 'password' field (no current_password check)
    elif 'password' in data and data['password'] and not cur_pw:
        if len(data['password']) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        current_user.password_hash = bcrypt.hashpw(
            data['password'].encode(), bcrypt.gensalt()
        ).decode()

    current_user.save()
    return jsonify({'message': 'Profile updated', 'user': current_user.to_dict()}), 200


@api_profile_bp.route('/reset-scores', methods=['POST'])
@token_required
def reset_scores(current_user):
    current_user.topic_scores = {}
    current_user.total_attempted = 0
    current_user.total_correct = 0
    current_user.level = 'Beginner'
    current_user.progress_history = []
    current_user.save()
    return jsonify({'message': 'Scores reset successfully'}), 200
