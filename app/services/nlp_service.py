"""
AI Chatbot Service — powered by Groq API
=========================================
Uses Groq (llama-3.1-8b-instant) for intelligent, context-aware responses.
Falls back to rule-based answers if API is unavailable.
"""

import os
import re
import json

GREETINGS = ['hello', 'hi', 'hey', 'good morning', 'good evening', 'namaste']
FAREWELLS  = ['bye', 'goodbye', 'see you', 'thanks', 'thank you']


# ─────────────────────────────────────────────
# PUBLIC ENTRY POINT  (called by api_chatbot.py)
# ─────────────────────────────────────────────

def get_bot_response(message: str, user=None) -> str:
    msg = message.lower().strip()

    # Greetings
    if any(g in msg for g in GREETINGS):
        name = user.name.split()[0] if user else 'there'
        exam = user.target_exam if user else 'GATE'
        return f"Hello {name}! 👋 I'm your AI mentor for {exam} prep."

    # Farewell
    if any(f in msg for f in FAREWELLS):
        return "Best of luck with your prep! 🎯"

    # Try Groq
    groq_key = os.getenv('GROQ_API_KEY')
    if groq_key:
        try:
            return _groq_response(message, user, groq_key)
        except Exception as e:
            print(f"Groq error: {e}")

    # Final fallback
    return _rule_based_response(message, user)


# ─────────────────────────────────────────────
# GROQ AI RESPONSE
# ─────────────────────────────────────────────

def _build_student_context(user) -> str:
    """Build a compact student profile string for the prompt."""
    if not user:
        return "Student is preparing for GATE CS exam."

    topic_scores = user.topic_scores or {}
    weak_topics  = [t for t, s in topic_scores.items() if s < 50]
    strong_topics = [t for t, s in topic_scores.items() if s >= 70]

    lines = [
        f"Exam: {user.target_exam}",
        f"Level: {user.level}",
        f"Total questions attempted: {user.total_attempted}",
        f"Overall accuracy: {user.get_accuracy()}%",
    ]
    if weak_topics:
        lines.append(f"Weak topics (score < 50%): {', '.join(weak_topics[:5])}")
    if strong_topics:
        lines.append(f"Strong topics (score ≥ 70%): {', '.join(strong_topics[:5])}")

    return '\n'.join(lines)


def _groq_response(message: str, user, api_key: str) -> str:
    from groq import Groq
    client = Groq(api_key=api_key)
    exam = user.target_exam if user else 'GATE'
    ctx  = _build_student_context(user)

    system_prompt = f"""You are an expert AI mentor helping a student prepare for the {exam} competitive exam.

Student Profile:
{ctx}

Guidelines:
- Give concise, accurate answers focused on {exam} exam content
- When explaining concepts, include time/space complexity, common exam traps, and tips
- If asked about the student's weak topics, reference their actual weak topics above
- For study advice, be specific and actionable
- Use bullet points and **bold** for key terms
- Keep responses under 300 words unless a deep explanation is needed
- If the question is unrelated to exam prep, politely redirect
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": message}
        ],
        max_tokens=400
    )
    return response.choices[0].message.content.strip()

