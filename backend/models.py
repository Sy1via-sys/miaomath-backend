import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class HistoryRecord(Base):
    __tablename__ = "history_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    problem_type = Column(String(32), default="")
    latex = Column(String(2000), default="")
    expressions = Column(JSON, default=list)
    image_base64 = Column(Text, nullable=True)
    graph_spec = Column(JSON, nullable=True)
    analysis_result = Column(JSON, nullable=True)
    geogebra_commands = Column(JSON, nullable=True)
    solution_steps = Column(JSON, nullable=True)
    title = Column(String(200), default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow, index=True)

    user = relationship("User")
