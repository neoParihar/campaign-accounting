import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    # DB settings from .env
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_HOST = os.getenv("DB_HOST")
    DATABASE = os.getenv("DATABASE")

    # Your existing URI – keep whatever you have working here
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}/{DATABASE}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")

    # 🔥 Azure-optimized SQLAlchemy engine options
    SQLALCHEMY_ENGINE_OPTIONS = {
        # Keep a small, warm pool of connections ready
        "pool_size": 10,          # number of persistent connections
        "max_overflow": 20,       # extra connections beyond pool_size
        "pool_recycle": 1800,     # recycle connections every 30 minutes
        "pool_pre_ping": True,    # check if connection is alive before using

        # Avoid very long hangs on bad connections
        "connect_args": {
            "connection_timeout": 10,  # seconds
        },
    }


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_map = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}