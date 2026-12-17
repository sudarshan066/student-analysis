"""FastAPI application entrypoint for Student Performance Analysis System."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import DEPARTMENT_NAME
from app.database import Base, SessionLocal, engine
from app.routers import admin_router, auth_router, professor_router, reports_router, student_router
from app.seed import seed_database

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize relational tables and seed CSE (AI & ML) sample data on startup."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Student Performance Analysis System",
    description=f"Academic Management & Data Science Analytics Platform for {DEPARTMENT_NAME}",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach standard HTTP security headers to all responses."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(auth_router.router)
app.include_router(professor_router.router)
app.include_router(student_router.router)
app.include_router(admin_router.router)
app.include_router(reports_router.router)


@app.get("/api/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "department": DEPARTMENT_NAME}


STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_spa():
    """Serve the single-page web application."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        return {"message": "Frontend not built yet. Visit /docs for API."}
    return FileResponse(str(index_path))
