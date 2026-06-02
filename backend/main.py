import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from services.mathpix_client import MathpixClient
from services.sympy_analyzer import SympyAnalyzer
from services.geogebra_generator import GeoGebraGenerator

app = FastAPI(title="Math Solver API")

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


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/ocr")
async def ocr(request: dict):
    image_base64 = request.get("image", "")
    result = await mathpix.recognize(image_base64)
    return result


@app.post("/api/analyze")
async def analyze(request: dict):
    latex = request.get("latex", "")
    order = request.get("order", 2)
    result = analyzer.analyze(latex, order)
    return result


@app.post("/api/geogebra")
async def geogebra(request: dict):
    latex = request.get("latex", "")
    order = request.get("order", 2)
    result = geogebra_gen.generate(latex, order)
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
