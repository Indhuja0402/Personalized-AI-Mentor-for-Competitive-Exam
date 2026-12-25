import os
from flask import Flask
from flask_mongoengine import MongoEngine
from dotenv import load_dotenv

load_dotenv()

db = MongoEngine()


def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')

    # Config
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
    app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'dev-jwt-secret')
    app.config['MONGODB_SETTINGS'] = {
        'host': os.getenv('MONGO_URI', 'mongodb://localhost:27017/ai_mentor')
    }
    app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', 'uploads')
    app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024  # 32MB

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs('ml/models', exist_ok=True)

    # Init DB
    db.init_app(app)

    # Register blueprints
    from app.blueprints.auth import auth_bp
    from app.blueprints.pages import pages_bp
    from app.blueprints.api_auth import api_auth_bp
    from app.blueprints.api_diagnostic import api_diagnostic_bp
    from app.blueprints.api_studyplan import api_studyplan_bp
    from app.blueprints.api_practice import api_practice_bp
    from app.blueprints.api_analytics import api_analytics_bp
    from app.blueprints.api_chatbot import api_chatbot_bp
    from app.blueprints.api_profile import api_profile_bp


    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_auth_bp, url_prefix='/api/auth')
    app.register_blueprint(api_diagnostic_bp, url_prefix='/api/diagnostic')
    app.register_blueprint(api_studyplan_bp, url_prefix='/api/study-plan')
    app.register_blueprint(api_practice_bp, url_prefix='/api/practice')
    app.register_blueprint(api_analytics_bp, url_prefix='/api/analytics')
    app.register_blueprint(api_chatbot_bp, url_prefix='/api/chatbot')
    app.register_blueprint(api_profile_bp, url_prefix='/api/profile')


    # Train ML models on startup
    with app.app_context():
        try:
            from app.services.ml_service import train_models
            print("🤖 Training ML models (this takes ~30-45 seconds)...")
            train_models()
            print("✅ ML models trained and cached.")
        except Exception as e:
            print(f"⚠️ ML training skipped: {e}")

    return app
