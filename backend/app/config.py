"""
Application Configuration
"""

import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI-Powered 3D Digital Twin for Predictive EV Maintenance"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "ev_digital_twin.db"
        )
    )

    # Simulation Defaults
    DEFAULT_SIM_SPEED: float = 1.0
    SIMULATION_TICK_RATE_HZ: float = 1.0  # 1 tick per second real-time at 1x

    # CORS
    CORS_ORIGINS: list[str] = ["*"]

    class Config:
        env_file = ".env"
        extra = "allow"

settings = Settings()
