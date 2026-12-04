import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.pool import StaticPool

load_dotenv()

url = os.getenv("ATLAS_DATABASE_URL") or URL.create(
    "postgresql+psycopg2",
    username=os.getenv("POSTGRES_USER", "postgres"),
    password=os.getenv("POSTGRES_PASSWORD"),
    host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
    port=int(os.getenv("POSTGRES_PORT", "5432")),
    database=os.getenv("POSTGRES_DB", "atlas"),
)
options = {"pool_pre_ping": True}
if url == "sqlite://":
    options.update(poolclass=StaticPool, connect_args={"check_same_thread": False})
engine = create_engine(url, **options)
