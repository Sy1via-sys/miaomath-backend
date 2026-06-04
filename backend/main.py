import os
import time
from collections import defaultdict
from dotenv import load_dotenv

from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from database import init_db
from auth import (
    AuthRequest, AuthResponse, UserInfo, GUEST_USER,
    get_db, get_current_user, hash_password, verify_password, create_token, create_guest_token,
)
from models import User
from history import (
    SaveHistoryRequest,
    get_history_list, get_history_detail, save_history, delete_history,
)
from services.mathpix_client import MathpixClient
from services.sympy_analyzer import SympyAnalyzer
from services.geogebra_generator import GeoGebraGenerator
from services.llm_recognizer import LLMRecognizer
from services.export_generator import ExportGenerator

load_dotenv()

# --- Allowed origins ---
ALLOWED_ORIGINS = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173"
).split(",")]

app = FastAPI(title="MiaoMath API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

# --- Rate limiting ---
RATE_LIMIT_WINDOW = 60  # seconds
RATE_LIMIT_MAX = 30     # requests per window
_rate_counts: dict[str, list] = defaultdict(list)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window_start = now - RATE_LIMIT_WINDOW
    _rate_counts[client_ip] = [t for t in _rate_counts[client_ip] if t > window_start]
    if len(_rate_counts[client_ip]) >= RATE_LIMIT_MAX:
        return JSONResponse({"success": False, "error": "请求过于频繁，请稍后再试"}, status_code=429)
    _rate_counts[client_ip].append(now)
    return await call_next(request)


# --- Services ---
mathpix = MathpixClient(
    api_key=os.getenv("MATHPIX_API_KEY", ""),
    api_url=os.getenv("MATHPIX_API_URL", "https://api.mathpix.com/v3/text"),
)
analyzer = SympyAnalyzer()
geogebra_gen = GeoGebraGenerator()
llm_recognizer = LLMRecognizer()
export_gen = ExportGenerator()

# API keys from env
VISION_ENDPOINT = os.getenv("VISION_LLM_ENDPOINT", "")
VISION_API_KEY = os.getenv("VISION_LLM_API_KEY", "")
VISION_MODEL = os.getenv("VISION_LLM_MODEL", "qwen-vl-max")
SOLUTION_ENDPOINT = os.getenv("SOLUTION_LLM_ENDPOINT", "")
SOLUTION_API_KEY = os.getenv("SOLUTION_LLM_API_KEY", "")
SOLUTION_MODEL = os.getenv("SOLUTION_LLM_MODEL", "deepseek-chat")

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10MB


def _decode_image(image_b64: str) -> bytes:
    """Decode base64 image and check size."""
    import base64
    raw = base64.b64decode(image_b64)
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("图片过大，最大支持 10MB")
    return raw


# ====== Pydantic Models ======

class RecognizeRequest(BaseModel):
    image: str = Field(..., min_length=1, max_length=MAX_IMAGE_BYTES * 2)
    endpoint: str = ""
    api_key: str = ""
    model: str = ""
    mime: str = "image/jpeg"


class SolutionRequest(BaseModel):
    type: str = ""
    expressions: list = []
    latex: str = ""
    endpoint: str = ""
    api_key: str = ""
    model: str = ""
    graph_spec: dict = {}


class AnalyzeRequest(BaseModel):
    latex: str = Field(..., min_length=1, max_length=2000)
    order: int = Field(default=2, ge=1, le=10)


class GeoGebraRequest(BaseModel):
    latex: str = ""
    order: int = Field(default=2, ge=1, le=5)
    type: str = "function"
    geometry_elements: list = []
    graph_spec: dict | None = None


class ExportRequest(BaseModel):
    commands: list = []
    format: str = "html"
    title: str = "Math Graph"


class OcrRequest(BaseModel):
    image: str = Field(..., min_length=1)


# ====== Database init ======

@app.on_event("startup")
def on_startup():
    init_db()


# ====== Auth Endpoints ======

@app.post("/api/auth/register")
def register(req: AuthRequest, db=Depends(get_db)):
    if len(req.username) < 3:
        return {"success": False, "token": "", "username": "", "error": "用户名至少 3 个字符"}
    if len(req.password) < 6:
        return {"success": False, "token": "", "username": "", "error": "密码至少 6 个字符"}
    existing = db.query(User).filter(User.username == req.username).first()
    if existing:
        return {"success": False, "token": "", "username": "", "error": "用户名已存在"}
    user = User(username=req.username, password_hash=hash_password(req.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_token(user.id)
    return {"success": True, "token": token, "username": user.username, "error": ""}


@app.post("/api/auth/login")
def login(req: AuthRequest, db=Depends(get_db)):
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        return {"success": False, "token": "", "username": "", "error": "用户名或密码错误"}
    token = create_token(user.id)
    return {"success": True, "token": token, "username": user.username, "error": ""}


@app.post("/api/auth/guest")
def guest_login():
    token = create_guest_token()
    return {"success": True, "token": token, "username": "游客", "error": ""}


@app.get("/api/auth/me")
def me(user=Depends(get_current_user)):
    return {"success": True, "user": {"id": user.id, "username": user.username}}


# ====== History Endpoints ======

@app.get("/api/history")
def list_history(result=Depends(get_history_list)):
    return result


@app.get("/api/history/{record_id}")
def detail_history(result=Depends(get_history_detail)):
    return result


@app.post("/api/history")
def create_history(req: SaveHistoryRequest, user=Depends(get_current_user)):
    if getattr(user, "is_guest", False):
        return {"success": False, "error": "游客模式下不支持历史记录"}
    return save_history(req, user)


@app.delete("/api/history/{record_id}")
def remove_history(record_id: int, user=Depends(get_current_user)):
    if getattr(user, "is_guest", False):
        return {"success": False, "error": "游客模式下不支持历史记录"}
    return delete_history(record_id, user)


# ====== Math Endpoints (protected) ======

@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/recognize")
async def recognize(req: RecognizeRequest, _user: User = Depends(get_current_user)):
    try:
        _decode_image(req.image)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    vision_endpoint = req.endpoint or VISION_ENDPOINT
    vision_key = req.api_key or VISION_API_KEY
    vision_model = req.model or VISION_MODEL

    if not vision_endpoint or not vision_key:
        return {"success": False, "error": "服务未配置，请联系管理员"}

    # Single-stage: Qwen vision directly outputs JSON (most accurate — sees the graph)
    llm_recognizer.configure(vision_endpoint, vision_key)
    result = await llm_recognizer.recognize(req.image, vision_model, req.mime)

    if result.get("success"):
        return result

    # Fallback: two-stage (Qwen text extraction → DeepSeek analysis)
    text_result = await llm_recognizer.extract_text(req.image, vision_model, req.mime)
    if not text_result.get("success"):
        return {"success": False, "error": text_result.get("error", "AI 识别失败")}

    problem_text = text_result.get("text", "").strip()
    if not problem_text:
        return {"success": False, "error": "图片中未识别到文字，请确认图片清晰度"}

    text_endpoint = SOLUTION_ENDPOINT
    text_key = SOLUTION_API_KEY
    text_model = SOLUTION_MODEL

    if not text_endpoint or not text_key:
        return {"success": False, "error": "服务未配置，请联系管理员"}

    return await llm_recognizer.analyze_text(problem_text, text_endpoint, text_key, text_model)


@app.post("/api/solution")
async def generate_solution(req: SolutionRequest, _user: User = Depends(get_current_user)):
    endpoint = req.endpoint or SOLUTION_ENDPOINT
    api_key = req.api_key or SOLUTION_API_KEY
    model = req.model or SOLUTION_MODEL

    if not endpoint or not api_key:
        return {"success": False, "solution": [], "error": "服务未配置，请联系管理员"}

    llm_recognizer.configure(endpoint, api_key)
    return await llm_recognizer.generate_solution(
        req.type, req.expressions, req.latex, endpoint, api_key, model, req.graph_spec
    )


@app.post("/api/analyze")
async def analyze(req: AnalyzeRequest, _user: User = Depends(get_current_user)):
    return analyzer.analyze(req.latex, req.order)


@app.post("/api/geogebra")
async def geogebra(req: GeoGebraRequest, _user: User = Depends(get_current_user)):
    return geogebra_gen.generate(
        req.latex, req.order, req.type, req.geometry_elements, req.graph_spec
    )


@app.post("/api/export")
async def export(req: ExportRequest, _user: User = Depends(get_current_user)):
    result = export_gen.generate(req.commands, req.format, req.title)
    if result.get("success"):
        return Response(
            content=result["content"],
            media_type=result["mime"],
            headers={"Content-Disposition": f'attachment; filename="{result["filename"]}"'},
        )
    return result


@app.post("/api/ocr")
async def ocr(req: OcrRequest, _user: User = Depends(get_current_user)):
    try:
        _decode_image(req.image)
    except ValueError as e:
        return {"success": False, "error": str(e)}
    return await mathpix.recognize(req.image)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
