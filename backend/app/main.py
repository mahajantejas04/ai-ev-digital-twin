"""
FastAPI Application Entry Point
===============================
Configures CORS, lifespan startup, SQLite initialization, API routers,
and static frontend serving.
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.db.database import engine, Base, SessionLocal
from app.db.seed_data import seed_database_if_empty
from app.api import fleet, vehicles, simulation, maintenance, ml
from app.digital_twin.twin_manager import get_twin_manager
from app.digital_twin.simulation_engine import get_simulation_engine
from app.ml.predictor import get_ml_predictor

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize SQLite Database Tables
    Base.metadata.create_all(bind=engine)

    # 2. Seed Database with initial fleet and historical telemetry if empty
    db = SessionLocal()
    try:
        seed_database_if_empty(db)
    finally:
        db.close()

    # 3. Initialize ML Predictor and Digital Twin Manager
    predictor = get_ml_predictor()
    twin_manager = get_twin_manager()
    sim_engine = get_simulation_engine()
    print("AI-Powered EV Digital Twin System Initialized successfully.")

    yield

    # Clean shutdown
    sim_engine.pause()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="AI-Powered 3D Digital Twin for Predictive EV Maintenance",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(fleet.router, prefix=settings.API_PREFIX)
app.include_router(vehicles.router, prefix=settings.API_PREFIX)
app.include_router(simulation.router, prefix=settings.API_PREFIX)
app.include_router(maintenance.router, prefix=settings.API_PREFIX)
app.include_router(ml.router, prefix=settings.API_PREFIX)

@app.get("/health")
def health_check():
    """
    Service health check endpoint for cloud monitoring and deployment.
    """
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "simulation": get_simulation_engine().get_status()
    }

# Mount static frontend directory
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
frontend_dir = os.path.join(project_root, "frontend")

if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")
    app.mount("/css", StaticFiles(directory=os.path.join(frontend_dir, "css")), name="css")
    app.mount("/js", StaticFiles(directory=os.path.join(frontend_dir, "js")), name="js")

    @app.get("/")
    def serve_frontend_index():
        return FileResponse(os.path.join(frontend_dir, "index.html"))

