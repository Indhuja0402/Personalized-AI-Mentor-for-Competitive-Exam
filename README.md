# Personalized AI Mentor for Competitive Exams

A Flask web app for personalized preparation for GATE and CAT. It combines diagnostic assessments, practice, mock exams, study planning, progress analytics, and an AI mentor.

## Features

- User registration, login, and profile
- Diagnostic tests and topic-based practice
- Mock exams
- Personalized study plans and progress analytics
- Chat-based AI mentor
- ML-based learner-level predictions and topic insights
- MongoDB persistence for users, questions, and learning data

## Tech stack

- Python and Flask
- MongoDB with MongoEngine
- scikit-learn and SHAP for learner analytics
- Groq for AI-powered features and generated practice questions

## Requirements

- Python 3
- MongoDB running locally or a MongoDB connection URI
- A Groq API key for AI features and question generation

## Setup on Windows

Run these commands from the project directory:

```cmd
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set your MongoDB URI and API keys:

```env
MONGO_URI=mongodb://localhost:27017/ai_mentor
SECRET_KEY=replace-with-a-long-random-secret
JWT_SECRET_KEY=replace-with-a-different-long-random-secret
GROQ_API_KEY=your-groq-api-key
UPLOAD_FOLDER=uploads
```

Keep `.env` private and do not commit it. Use `.env.example` as a template.

## Run the app

With the virtual environment active and MongoDB running:

```cmd
py run.py
```

Open [http://localhost:5000](http://localhost:5000).

## Populate the question database

Question data is stored in MongoDB. From the project directory, run:

```cmd
py seed_questions_db.py
```

The script seeds built-in questions and resources, then uses Groq to generate additional questions for GATE and CAT. To seed only one exam:

```cmd
py seed_questions_db.py --exam GATE
py seed_questions_db.py --exam CAT
```

The script's `--wipe` option deletes existing synthetic questions before reseeding; use it carefully.

## Main pages

| Page | Route |
| --- | --- |
| Home | `/` |
| Dashboard | `/dashboard` |
| Diagnostic | `/diagnostic` |
| Practice | `/practice` |
| Study plan | `/study-plan` |
| Analytics | `/analytics` |
| AI mentor | `/chatbot` |
| Profile | `/profile` |
| Mock exam | `/mock-exam` |
