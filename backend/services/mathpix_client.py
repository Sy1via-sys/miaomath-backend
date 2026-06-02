import base64
import re
from io import BytesIO
from PIL import Image
import httpx


class MathpixClient:
    def __init__(self, api_key: str, api_url: str):
        self.api_key = api_key
        self.api_url = api_url

    def _preprocess_image(self, image_base64: str) -> str:
        image_data = base64.b64decode(image_base64)
        img = Image.open(BytesIO(image_data))

        max_dim = 1024
        if max(img.size) > max_dim:
            ratio = max_dim / max(img.size)
            new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
            img = img.resize(new_size, Image.LANCZOS)

        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    async def recognize(self, image_base64: str) -> dict:
        try:
            processed = self._preprocess_image(image_base64)

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.api_url,
                    json={"src": f"data:image/jpeg;base64,{processed}"},
                    headers={
                        "app_id": "math_solver_v1",
                        "app_key": self.api_key,
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()
                data = response.json()

            latex = data.get("text", "").strip()
            latex = re.sub(r"\$", "", latex)

            if not latex:
                return {
                    "success": False,
                    "error": "未检测到数学表达式，请重新拍照",
                    "latex": "",
                }

            return {"success": True, "latex": latex}

        except httpx.TimeoutException:
            return {
                "success": False,
                "error": "识别服务繁忙，请稍后重试",
                "latex": "",
            }
        except httpx.HTTPStatusError as e:
            return {
                "success": False,
                "error": f"识别服务错误: {e.response.status_code}",
                "latex": "",
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"识别失败: {str(e)}",
                "latex": "",
            }
