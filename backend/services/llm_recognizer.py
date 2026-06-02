import json
import re
import httpx
from openai import AsyncOpenAI


SYSTEM_PROMPT = """你是一个数学题目分析助手。用户会上传一张数学题目的图片，你需要：

1. 判断题目类型：function(函数)、plane_geometry(平面几何)、solid_geometry(立体几何)、analytic_geometry(解析几何)
2. 提取所有数学表达式（LaTeX 格式）
3. 提取关键的图形描述信息

请严格以 JSON 格式返回，不要包含其他内容：
{
  "type": "function",
  "expressions": ["f(x)=x^2+2x+1"],
  "latex": "x^2+2x+1",
  "graph_spec": {
    "graph_type": "function",
    "labels": ["原函数", "一阶导数"],
    "geometry_elements": []
  }
}

对于几何题：
{
  "type": "plane_geometry",
  "expressions": [],
  "latex": "",
  "graph_spec": {
    "graph_type": "geometry",
    "labels": ["几何图形"],
    "geometry_elements": [
      {"type": "circle", "params": {"center": [0,0], "radius": 5}},
      {"type": "triangle", "params": {"vertices": [[0,0], [3,0], [0,4]]}}
    ]
  }
}
"""


class LLMRecognizer:
    def __init__(self):
        self.client = None
        self._endpoint = None
        self._key = None

    def configure(self, endpoint: str, api_key: str):
        self._endpoint = endpoint.rstrip("/")
        self._key = api_key
        self.client = AsyncOpenAI(
            base_url=self._endpoint + "/v1",
            api_key=api_key,
            timeout=httpx.Timeout(30.0, connect=10.0),
        )

    def _error_response(self, msg: str) -> dict:
        return {
            "success": False,
            "error": msg,
            "type": "",
            "expressions": [],
            "latex": "",
            "graph_spec": {},
        }

    async def recognize(self, image_base64: str, model: str = "qwen-vl-max") -> dict:
        if not self.client:
            return self._error_response("请先配置 API（端点、密钥、模型名称）")

        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_base64}"
                                },
                            },
                            {
                                "type": "text",
                                "text": "请分析这张数学题目图片，返回 JSON。",
                            },
                        ],
                    },
                ],
                max_tokens=1024,
                temperature=0.1,
            )

            allowed_types = {"function", "plane_geometry", "solid_geometry", "analytic_geometry"}
            content = response.choices[0].message.content.strip()
            content = re.sub(r"```(?:json)?\s*", "", content, flags=re.DOTALL).strip()

            data = json.loads(content)
            problem_type = data.get("type", "")
            if problem_type not in allowed_types:
                problem_type = ""
            return {
                "success": True,
                "type": problem_type,
                "expressions": data.get("expressions", []),
                "latex": data.get("latex", ""),
                "graph_spec": data.get("graph_spec", {}),
            }

        except json.JSONDecodeError:
            return self._error_response("AI 返回格式异常，请重试")
        except Exception:
            return self._error_response("识别失败，请检查 API 配置或重试")
