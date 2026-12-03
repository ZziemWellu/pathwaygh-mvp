"""
Learning Hotspot - Main Application Entry Point
Version: 3.0.0 - Fixed Import Paths
"""

import sys
import os

# Windows' default console codepage (cp1252) can't encode the emoji used in
# startup logging below; force UTF-8 so this runs the same on Windows/Linux.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Add the current directory to Python path so "modules" can be found
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
import logging

from core.rate_limit import limiter

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Learning Hotspot API",
    description="AI-Powered Learning Platform",
    version="3.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# CORS Configuration
# FRONTEND_URL may list several comma-separated addresses (see core/frontend_urls.py).
from core.frontend_urls import frontend_urls
ALLOWED_ORIGINS = frontend_urls() + ["http://localhost:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting - in-memory, correct for the current single-instance
# deployment (see core/rate_limit.py). Specific limits are applied via
# @limiter.limit(...) on individual auth-adjacent endpoints.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# ============================================
# HEALTH & ROOT ENDPOINTS
# ============================================

@app.get("/")
def root():
    return {
        "name": "Learning Hotspot API",
        "version": "3.0.0",
        "status": "running",
        "endpoints": {
            "docs": "/api/docs",
            "health": "/health",
            "liveness": "/livez",
            "auth": "/api/auth",
            "learn": "/api/learn",
            "practice": "/api/practice",
            "parent": "/api/parent",
            "school": "/api/school",
            "payment": "/api/payment",
            "profile": "/api/profile",
            "dashboard": "/api/dashboard",
            "tutor": "/api/tutor",
            "admin": "/api/admin",
            "content": "/api/content",
            "public": "/api/public"
        }
    }

@app.get("/livez")
@limiter.exempt
def livez():
    # Liveness only - deliberately does NOT touch the database. Render's
    # healthCheckPath points here: it polls every few seconds, and when it
    # polled /health (which queries the DB) Neon could never scale to zero,
    # so the database billed as always-on. Database outages are still
    # caught by /health, which the monitor-health workflow checks every
    # 15 minutes.
    return {"status": "alive"}


@app.get("/health")
def health():
    # Readiness, including the database. The monitor-health workflow and
    # the VPS deploy script hit this -
    # previously it was a static response, so it reported "healthy" even
    # with the database unreachable, hiding exactly the kind of outage a
    # health check exists to catch.
    from sqlalchemy import text

    from core.database import SessionLocal

    db_status = "ok"
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
    except Exception:
        db_status = "unreachable"

    body = {
        "status": "healthy" if db_status == "ok" else "degraded",
        "service": "pathway-ai-ecosystem",
        "version": "3.0.0",
        "database": db_status,
    }
    if db_status != "ok":
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=503, content=body)
    return body

# ============================================
# REGISTER ALL ROUTERS
# ============================================

print("=" * 60)
print("🚀 Learning Hotspot - Loading Modules")
print("=" * 60)

# Learning-only modules. Explore, Plan, Community, School Selection
# (school_choice), Q&A, live sessions, Impact and the never-built stubs
# (paths, recommendations, knowledge_graph, activity, analytics) were removed
# in the learning-only rebuild; their database tables are kept for one term
# and dropped by a later migration. No route under /api/explore, /api/plan,
# /api/community, /api/school-choice, /api/qa, /api/live, /api/impact (or the
# stubs' prefixes) is served any more.
modules = [
    ("auth", "modules.auth.router", "/api/auth"),
    ("learn", "modules.learn.router", "/api/learn"),
    ("assignments", "modules.assignments.router", "/api/learn"),
    ("practice", "modules.practice.router", "/api/practice"),
    ("profile", "modules.profile.router", "/api/profile"),
    ("parent", "modules.parent.router", "/api/parent"),
    ("school", "modules.school.router", "/api/school"),
    ("payment", "modules.payment.router", "/api/payment"),
    ("practice_sms", "modules.practice_sms.router", "/api/practice-sms"),
    ("gamification", "modules.gamification.router", "/api/gamification"),
    ("vocabulary", "modules.vocabulary.router", "/api/vocabulary"),
    ("flashcards", "modules.flashcards.router", "/api/flashcards"),
    ("ai_questions", "modules.ai_questions.router", "/api/ai-questions"),
    ("dashboard", "modules.dashboard.router", "/api/dashboard"),
    ("tutor", "modules.tutor.router", "/api/tutor"),
    ("admin", "modules.admin.router", "/api/admin"),
    ("content", "modules.content.router", "/api/content"),
    ("public", "modules.public.router", "/api/public"),
]

loaded = []
failed = []

for module_name, import_path, prefix in modules:
    try:
        module = __import__(import_path, fromlist=["router"])
        router = module.router
        app.include_router(router, prefix=prefix, tags=[module_name.capitalize()])
        loaded.append(module_name)
        print(f"  ✅ {module_name.capitalize()} loaded at {prefix}")
    except ImportError as e:
        failed.append(f"{module_name}: {str(e)}")
        print(f"  ❌ Could not import {module_name}: {e}")
    except AttributeError as e:
        failed.append(f"{module_name}: {str(e)}")
        print(f"  ❌ {module_name} router not found: {e}")
    except Exception as e:
        failed.append(f"{module_name}: {str(e)}")
        print(f"  ❌ Error loading {module_name}: {e}")

# ============================================
# STARTUP SUMMARY
# ============================================

print("=" * 60)
print("📊 MODULE LOADING SUMMARY")
print("=" * 60)
print(f"  ✅ Loaded: {', '.join(loaded) if loaded else 'None'}")
if failed:
    print(f"  ❌ Failed: {', '.join(failed)}")
print("=" * 60)
print("🌐 Server running on http://localhost:8001")
print("📚 API Docs: http://localhost:8001/api/docs")
print("=" * 60)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,
        reload=True
    )

# ============================================================
# Serve Uploaded Files
# ============================================================
from fastapi.staticfiles import StaticFiles
import os

# Mount uploads directory for serving
uploads_path = os.path.join(os.path.dirname(__file__), "uploads")
if os.path.exists(uploads_path):
    app.mount("/uploads", StaticFiles(directory=uploads_path), name="uploads")
    print("✅ Uploads directory mounted at /uploads")
