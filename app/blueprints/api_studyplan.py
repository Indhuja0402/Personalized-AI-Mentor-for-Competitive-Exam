from flask import Blueprint, request, jsonify
from app.utils.jwt_helper import token_required
from app.services.recommendation_service import generate_study_plan, get_recommended_resources, get_all_resources_by_topic
from app.models.study_plan import StudyPlan
from datetime import datetime

api_studyplan_bp = Blueprint('api_studyplan', __name__, url_prefix='/api/study-plan')


@api_studyplan_bp.route('/', methods=['GET'])
@token_required
def get_study_plan(current_user):
    """
    Change 2: TTL cache removed.
    Study plan is always regenerated fresh from current scores.
    (Plan is also auto-regenerated after every mock/practice submit.)
    """
    plan_data = generate_study_plan(current_user)

    # Save / update in DB
    from datetime import timedelta
    plan_start = datetime.utcnow()
    plan_end   = plan_start + timedelta(days=7)
    existing = StudyPlan.objects(user=current_user).order_by('-generated_at').first()
    if existing:
        existing.weeks          = plan_data['weeks']
        existing.generated_at   = plan_start
        existing.exam_type      = current_user.target_exam
        existing.plan_start_date = plan_start
        existing.plan_end_date   = plan_end
        existing.save()
    else:
        StudyPlan(
            user             = current_user,
            weeks            = plan_data['weeks'],
            exam_type        = current_user.target_exam,
            generated_at     = plan_start,
            plan_start_date  = plan_start,
            plan_end_date    = plan_end,
        ).save()

    plan_data['from_cache'] = False
    return jsonify(plan_data), 200


@api_studyplan_bp.route('/resources', methods=['GET'])
@token_required
def get_resources(current_user):
    top_n = int(request.args.get('top_n', 5))
    recs  = get_recommended_resources(current_user, top_n=top_n)
    all_r = get_all_resources_by_topic(current_user)
    return jsonify({
        'recommended':  recs,
        'all_by_topic': all_r,
    }), 200


@api_studyplan_bp.route('/daily/<int:week>/<int:day>', methods=['GET'])
@token_required
def get_daily_plan(current_user, week, day):
    plan_data = generate_study_plan(current_user)
    weeks     = plan_data['weeks']

    if week < 1 or week > len(weeks):
        return jsonify({'error': f'Week {week} not found. Plan has {len(weeks)} weeks.'}), 404

    week_data = weeks[week - 1]
    days      = week_data.get('days', [])

    if day < 1 or day > len(days):
        return jsonify({'error': f'Day {day} not found in week {week}.'}), 404

    day_data = days[day - 1]

    return jsonify({
        'week':        week,
        'day':         day_data,
        'daily_hours': plan_data.get('daily_hours', 4),
    }), 200
