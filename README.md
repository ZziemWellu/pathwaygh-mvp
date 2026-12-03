# PathwayGH - AI-Powered Education & Career Ecosystem for Ghanaian Students

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-green.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-blue.svg)](https://reactjs.org)

**PathwayGH** helps Ghanaian students discover career paths, take courses with video lessons, practice with quizzes, and plan their studies based on their interests, subjects, and WASSCE grades.

## Quick Start

```bash
# Clone and setup
git clone https://github.com/ZziemWellu/pathwaygh-mvp.git
cd pathwaygh-mvp

# Backend (Python 3.11)
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux
pip install -r requirements.txt

# Set DATABASE_URL (Postgres) in backend/.env, then run migrations:
alembic upgrade head
python -m uvicorn main:app --reload --port 8001

# Frontend (React - new terminal)
cd frontend
npm install
npm run dev
```
Visit: http://localhost:5173

## Features

Learning Hotspot is learning-only.

- 🎬 **Learn** - Courses with video lessons (YouTube/Vimeo) and progress tracking
- 📝 **Practice** - Subject quizzes with scored history
- 🃏 **Flashcards and Word of the Day**
- 📈 **Progress** - XP, streaks and achievements
- 👤 **Profile**
- 🏫 **School Admin** - Self-service school creation, join-code enrollment, roster and completion reporting, AI tutor consent and flags
- 🤖 **AI Tutor** - opened from a lesson or practice question ("Stuck? Ask for a hint"). Hint-first, grounded in course content, with deterministic maths checking. Off for a pupil until their school records parental consent; conversations are stored for the pupil's school staff, and risky messages are flagged (red flags never reach the AI provider). The provider is a setting: `AI_PROVIDER=gemini|anthropic`, `AI_MODEL` (see `backend/core/ai.py`). While the provider is Gemini, pupils never reach the tutor, its hints or AI practice questions (Google's Gemini API terms don't allow services aimed at under-18s); staff accounts can still use them for testing.
- 💬 **WhatsApp Digests** - Scheduled progress summaries sent to parents/guardians and school admins
- 🎓 **Demo school** - `python scripts/seed_demo_school.py` (from `backend/`) creates "Demo Academy", a school of sample pupils for showing the app. Its users see draft courses, every country's content and a "Demo school" strip on every page; they never appear in real schools' data, digests or totals. The script prints the logins; set `DEMO_SCHOOL_PASSWORD` to choose the password.

## Architecture

- **Backend**: FastAPI + SQLAlchemy + Alembic + Postgres, JWT auth (`backend/`)
- **Frontend**: React 19 + Vite + react-router-dom (`frontend/`)
- Feature modules live under `backend/modules/` and are listed in `backend/main.py`. Explore, Plan, Community, School Selection, Q&A, live sessions and Impact were removed in the learning-only rebuild; their database tables stay for one term and are dropped by a later migration.

## License
MIT
