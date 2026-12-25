from flask import Blueprint, request, jsonify
from app.utils.jwt_helper import token_required
from app.services.nlp_service import get_bot_response
from app.models.chat_log import ChatLog
from datetime import datetime

api_chatbot_bp = Blueprint('api_chatbot', __name__, url_prefix='/api/chatbot')


@api_chatbot_bp.route('/message', methods=['POST'])
@token_required
def send_message(current_user):
    data = request.get_json()
    message = data.get('message', '').strip()
    if not message:
        return jsonify({'error': 'Message is required'}), 400

    response = get_bot_response(message, current_user)

    # Save to ChatLog
    log = ChatLog.objects(user=current_user).first()
    if not log:
        log = ChatLog(user=current_user, messages=[])

    log.messages.append({'role': 'user', 'content': message, 'timestamp': datetime.utcnow().isoformat()})
    log.messages.append({'role': 'bot', 'content': response, 'timestamp': datetime.utcnow().isoformat()})
    log.updated_at = datetime.utcnow()

    # Keep last 100 messages
    if len(log.messages) > 100:
        log.messages = log.messages[-100:]
    log.save()

    return jsonify({'response': response}), 200


@api_chatbot_bp.route('/history', methods=['GET'])
@token_required
def get_history(current_user):
    log = ChatLog.objects(user=current_user).first()
    messages = log.messages if log else []
    return jsonify({'messages': messages}), 200
