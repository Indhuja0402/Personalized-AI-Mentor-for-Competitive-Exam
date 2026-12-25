"""
irt_service.py
==============
Item Response Theory (IRT) - 2 Parameter Logistic Model (2PL)
- Each question has: difficulty (b), discrimination (a)
- Each user has: ability (theta θ)
- After every answer, theta is updated using Bayesian update
- Next question is picked closest to current theta
"""

import math

# ── Default IRT parameters if not set on question ─────────────
DEFAULT_A = 1.0   # discrimination
DEFAULT_B = {     # difficulty mapped to theta scale
    'easy':   -1.0,
    'medium':  0.0,
    'hard':    1.0,
}

def probability_correct(theta: float, a: float, b: float) -> float:
    """
    2PL IRT formula:
    P(correct) = 1 / (1 + e^(-a*(theta - b)))
    """
    return 1.0 / (1.0 + math.exp(-a * (theta - b)))


def update_theta(theta: float, correct: bool, a: float, b: float) -> float:
    """
    Bayesian theta update after one answer.
    correct=True  → theta moves up
    correct=False → theta moves down
    Step size depends on how surprising the answer was.
    """
    p = probability_correct(theta, a, b)
    if correct:
        delta = a * (1 - p)   # surprised if correct on hard → big jump
    else:
        delta = -a * p        # surprised if wrong on easy → big drop
    
    new_theta = theta + 0.3 * delta   # 0.3 = learning rate
    return round(max(-3.0, min(3.0, new_theta)), 4)  # clamp to [-3, 3]


def get_question_b(question: dict) -> float:
    """Get b (difficulty) parameter for a question."""
    return DEFAULT_B.get(question.get('difficulty', 'medium'), 0.0)


def get_question_a(question: dict) -> float:
    """Get a (discrimination) parameter — use 1.0 for all for now."""
    return DEFAULT_A


def pick_next_question(theta: float, questions: list, answered_ids: set) -> dict:
    """
    Pick the question whose difficulty (b) is closest to user's theta.
    Skips already answered questions.
    """
    unanswered = [q for q in questions if str(q['id']) not in answered_ids]
    if not unanswered:
        return None

    best = min(unanswered, key=lambda q: abs(get_question_b(q) - theta))
    return best


def theta_to_level(theta: float) -> str:
    """Convert theta to Beginner/Intermediate/Advanced."""
    if theta < -0.5:
        return 'Beginner'
    elif theta < 0.5:
        return 'Intermediate'
    else:
        return 'Advanced'