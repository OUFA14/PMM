from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import get_settings

url=get_settings().database_url
engine=create_engine(url, connect_args={"check_same_thread":False} if url.startswith("sqlite") else {})
SessionLocal=sessionmaker(bind=engine, autoflush=False, autocommit=False)

def get_db():
    db=SessionLocal()
    try: yield db
    finally: db.close()
