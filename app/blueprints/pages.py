from flask import Blueprint, render_template, redirect, url_for

pages_bp = Blueprint('pages', __name__)

@pages_bp.route('/')
def index():
    return render_template('landing.html')

@pages_bp.route('/dashboard')
def dashboard():
    return render_template('dashboard/index.html')

@pages_bp.route('/diagnostic')
def diagnostic():
    return render_template('diagnostic/index.html')

@pages_bp.route('/practice')
def practice():
    return render_template('practice/index.html')

@pages_bp.route('/study-plan')
def study_plan():
    return render_template('study_plan/index.html')

@pages_bp.route('/analytics')
def analytics():
    return render_template('analytics/index.html')

@pages_bp.route('/chatbot')
def chatbot():
    return render_template('chatbot/index.html')

@pages_bp.route('/profile')
def profile():
    return render_template('profile/index.html')


@pages_bp.route('/mock-exam')
def mock_exam():
    return render_template('mock_exam/index.html')

@pages_bp.route('/mock-exam/test')
def mock_exam_test():
    return render_template('mock_exam/test.html')
