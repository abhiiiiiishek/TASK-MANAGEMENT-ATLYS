from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.database import Base, engine, SessionLocal
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User
from app.routers import auth, users, tasks, analytics

app = FastAPI(title="Task Management API", version="0.1.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create tables
Base.metadata.create_all(bind=engine)

# Bootstrap admin user
def init_admin():
    db: Session = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == settings.admin_email).first()
        if not existing:
            user = User(email=settings.admin_email, full_name="Admin", role="admin", hashed_password=get_password_hash(settings.admin_password))
            db.add(user)
            db.commit()
    finally:
        db.close()

init_admin()

@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
