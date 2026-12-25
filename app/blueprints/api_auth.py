from flask import Blueprint, request, jsonify
import bcrypt
from app.models.user import User
from app.utils.jwt_helper import generate_token, token_required

api_auth_bp = Blueprint('api_auth', __name__, url_prefix='/api/auth')


@api_auth_bp.route('/register', methods=['POST'])
def register():
    data        = request.get_json()
    name        = data.get('name', '').strip()
    email       = data.get('email', '').strip().lower()
    password    = data.get('password', '')
    target_exam = data.get('target_exam', 'GATE')
    study_hours = int(data.get('study_hours', 4))   # Change 3

    if not name or not email or not password:
        return jsonify({'error': 'All fields are required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    if target_exam not in ['GATE', 'CAT']:
        return jsonify({'error': 'target_exam must be GATE or CAT'}), 400
    if study_hours < 1:
        study_hours = 1
    if study_hours > 12:
        study_hours = 12

    if User.objects(email=email).first():
        return jsonify({'error': 'Email already registered'}), 409

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    user = User(
        name              = name,
        email             = email,
        password_hash     = pw_hash,
        target_exam       = target_exam,
        daily_study_hours = study_hours,   # Change 3
        diagnostic_done   = False,         # Change 4
    )
    user.save()

    token = generate_token(str(user.id))
    return jsonify({'token': token, 'user': user.to_dict()}), 201


@api_auth_bp.route('/login', methods=['POST'])
def login():
    data     = request.get_json()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    user = User.objects(email=email).first()
    if not user or not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        return jsonify({'error': 'Invalid email or password'}), 401

    from datetime import datetime, date
    today = date.today()
    if user.last_active:
        last  = user.last_active.date() if hasattr(user.last_active, 'date') else user.last_active
        delta = (today - last).days
        if delta == 1:
            user.streak_days = (user.streak_days or 0) + 1
        elif delta > 1:
            user.streak_days = 1
    else:
        user.streak_days = 1
    user.last_active = datetime.utcnow()
    user.save()

    token = generate_token(str(user.id))
    return jsonify({'token': token, 'user': user.to_dict()}), 200


@api_auth_bp.route('/me', methods=['GET'])
@token_required
def me(current_user):
    return jsonify({'user': current_user.to_dict()}), 200
