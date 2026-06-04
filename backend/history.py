from typing import Optional
from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from auth import get_db, get_current_user
from models import User, HistoryRecord


class SaveHistoryRequest(BaseModel):
    problem_type: str = ""
    latex: str = ""
    expressions: list = []
    image_base64: Optional[str] = None
    graph_spec: Optional[dict] = None
    analysis_result: Optional[dict] = None
    geogebra_commands: list = []
    solution_steps: list = []
    title: str = ""


def get_history_list(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 20,
):
    if getattr(user, "is_guest", False):
        return {"success": True, "records": [], "total": 0}
    records = (
        db.query(HistoryRecord)
        .filter(HistoryRecord.user_id == user.id)
        .order_by(HistoryRecord.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    total = db.query(HistoryRecord).filter(HistoryRecord.user_id == user.id).count()
    return {
        "success": True,
        "records": [
            {
                "id": r.id,
                "title": r.title,
                "problem_type": r.problem_type,
                "latex": r.latex,
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in records
        ],
        "total": total,
    }


def get_history_detail(
    record_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if getattr(user, "is_guest", False):
        raise HTTPException(status_code=403, detail="游客模式下不支持历史记录")
    record = (
        db.query(HistoryRecord)
        .filter(HistoryRecord.id == record_id, HistoryRecord.user_id == user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {
        "success": True,
        "record": {
            "id": record.id,
            "title": record.title,
            "problem_type": record.problem_type,
            "latex": record.latex,
            "expressions": record.expressions,
            "graph_spec": record.graph_spec,
            "analysis_result": record.analysis_result,
            "geogebra_commands": record.geogebra_commands,
            "solution_steps": record.solution_steps,
            "created_at": record.created_at.isoformat() if record.created_at else "",
        },
    }


def save_history(req: SaveHistoryRequest, user: User):
    from database import SessionLocal
    db = SessionLocal()
    try:
        record = HistoryRecord(
            user_id=user.id,
            problem_type=req.problem_type,
            latex=req.latex,
            expressions=req.expressions,
            image_base64=req.image_base64,
            graph_spec=req.graph_spec,
            analysis_result=req.analysis_result,
            geogebra_commands=req.geogebra_commands,
            solution_steps=req.solution_steps,
            title=req.title or f"{req.problem_type or '未知'} - {req.latex[:60]}",
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {"success": True, "id": record.id}
    finally:
        db.close()


def delete_history(record_id: int, user: User):
    from database import SessionLocal
    db = SessionLocal()
    try:
        record = (
            db.query(HistoryRecord)
            .filter(HistoryRecord.id == record_id, HistoryRecord.user_id == user.id)
            .first()
        )
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")
        db.delete(record)
        db.commit()
        return {"success": True}
    finally:
        db.close()
