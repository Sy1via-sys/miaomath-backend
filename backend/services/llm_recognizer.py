import json
import re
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
        )

    async def recognize(self, image_base64: str, model: str = "qwen-vl-max") -> dict:
        if not self.client:
            return {
                "success": False,
                "error": "请先配置 API（端点、密钥、模型名称）",
                "type": "",
                "expressions": [],
                "latex": "",
                "graph_spec": {},
            }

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

            content = response.choices[0].message.content.strip()
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)

            data = json.loads(content)
            return {
                "success": True,
                "type": data.get("type", ""),
                "expressions": data.get("expressions", []),
                "latex": data.get("latex", ""),
                "graph_spec": data.get("graph_spec", {}),
            }

        except json.JSONDecodeError:
            return {
                "success": False,
                "error": "AI 返回格式异常，请重试",
                "type": "",
                "expressions": [],
                "latex": "",
                "graph_spec": {},
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"识别失败: {str(e)}",
                "type": "",
                "expressions": [],
                "latex": "",
                "graph_spec": {},
            }
