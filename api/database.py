from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# 1. The Database URL (Using a local SQLite file for now)
# When we move to Docker, we will change this to "postgresql://user:password@db/rag_db"
SQLALCHEMY_DATABASE_URL = "sqlite:///./rag_app.db"

# 2. Create the Engine (The core interface to the database)
# connect_args={"check_same_thread": False} is only needed for SQLite in FastAPI
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

# 3. Create a SessionLocal class (Each request will get its own session)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Create the Base class (Our models will inherit from this)
Base = declarative_base()

# 5. Dependency to get the DB session in our API routes
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()