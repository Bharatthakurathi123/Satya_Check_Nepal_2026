from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

import config
from database import SessionLocal, init_db
from models import User
from security import hash_password

from api.routes import router as api_router
from api.auth_routes import router as auth_router
from api.history_routes import router as history_router
from api.feedback_routes import router as feedback_router
from api.admin_routes import router as admin_router
from api.stats_routes import router as stats_router


def _bootstrap_admin() -> None:
    """Create or promote the configured admin account on startup, if set."""
    if not config.ADMIN_EMAIL or not config.ADMIN_PASSWORD:
        return
    email = config.ADMIN_EMAIL.strip().lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            db.add(
                User(
                    email=email,
                    name="Administrator",
                    password_hash=hash_password(config.ADMIN_PASSWORD),
                    role="admin",
                )
            )
        elif user.role != "admin":
            user.role = "admin"
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _bootstrap_admin()
    yield


app = FastAPI(
    title="SatyaCheck",
    description="Bilingual fact-checking and phishing detection for Nepali and English",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(history_router, prefix="/api")
app.include_router(feedback_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(stats_router, prefix="/api")


@app.get("/")
def root():
    return {
        "message": "SatyaCheck API is running",
        "docs": "/docs",
        "health": "/api/health",
    }
