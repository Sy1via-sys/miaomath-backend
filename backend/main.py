import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from services.mathpix_client import MathpixClient
from services.sympy_analyzer import SympyAnalyzer
from services.geogebra_generator import GeoGebraGenerator
from services.llm_recognizer import LLMRecognizer
from services.export_generator import ExportGenerator

app = FastAPI(title="Math Solver API v2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

mathpix = MathpixClient(
    api_key=os.getenv("MATHPIX_API_KEY", ""),
    api_url=os.getenv("MATHPIX_API_URL", "https://api.mathpix.com/v3/text"),
)
analyzer = SympyAnalyzer()
geogebra_gen = GeoGebraGenerator()
llm_recognizer = LLMRecognizer()
export_gen = ExportGenerator()


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/recognize")
async def recognize(request: dict):
    image = request.get("image", "")
    endpoint = request.get("endpoint", "")
    api_key = request.get("api_key", "")
    model = request.get("model", "qwen-vl-max")

    if not endpoint or not api_key:
        return {"success": False, "error": "请先配置 API 设置"}

    llm_recognizer.configure(endpoint, api_key)
    result = await llm_recognizer.recognize(image, model)
    return result


@app.post("/api/analyze")
async def analyze(request: dict):
    latex = request.get("latex", "")
    order = request.get("order", 2)
    return analyzer.analyze(latex, order)


@app.post("/api/geogebra")
async def geogebra(request: dict):
    latex = request.get("latex", "")
    order = request.get("order", 2)
    graph_type = request.get("type", "function")
    geometry_elements = request.get("geometry_elements", [])
    return geogebra_gen.generate(latex, order, graph_type, geometry_elements)


@app.post("/api/export")
async def export(request: dict):
    commands = request.get("commands", [])
    format_type = request.get("format", "html")
    title = request.get("title", "Math Graph")
    result = export_gen.generate(commands, format_type, title)

    if result.get("success"):
        return Response(
            content=result["content"],
            media_type=result["mime"],
            headers={"Content-Disposition": f'attachment; filename="{result["filename"]}"'},
        )
    return result


@app.post("/api/ocr")
async def ocr(request: dict):
    image_base64 = request.get("image", "")
    result = await mathpix.recognize(image_base64)
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
