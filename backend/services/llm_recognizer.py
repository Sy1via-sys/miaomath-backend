import json
import re
import httpx
import traceback
import base64
from io import BytesIO
from PIL import Image


IMAGE_TO_TEXT_PROMPT = r"""请仔细识别这张数学题目图片中的所有内容。你需要输出两大部分：

## 一、题目文字（原样输出）
包括题目描述、所有子问题、标注文字。

## 二、图形信息（极其重要，必须精确）
1. **坐标系**：x轴范围、y轴范围、刻度
2. **函数/曲线**：方程表达式（LaTeX 格式），开口方向，与坐标轴交点
3. **标记点**：每个标注字母对应的精确坐标，如 A(-1,0)、B(3,0)、C(0,3)
4. **几何图形**：线段、三角形、多边形等，说明哪些点连在一起
5. **动点**：哪个点在什么曲线上运动，轨迹说明
6. **辅助线**：虚线、垂线、平行线等

### 输出格式示例：
```
题目：在平面直角坐标系中，抛物线 y=-x^2+2x+3 与 x 轴交于 A、B...

图形分析：
- 坐标系：x轴 -2 到 5，y轴 -2 到 5
- 抛物线：y=-x^2+2x+3，开口向下，顶点(1,4)
- 点A(-1,0) 在x轴左侧
- 点B(3,0) 在x轴右侧
- 点C(0,3) 在y轴上
- 动点P在抛物线上AC段上方运动
- 线段：连接AC、PH⊥x轴等
```

务必精确读取图中所有坐标数值，不要遗漏任何标记点。"""

SYSTEM_PROMPT = r"""你是一个数学题目分析助手。根据数学题目（图片或文字），输出 LaTeX 表达式和 GeoGebra 绘图命令。

---

## GeoGebra 命令语法参考

**函数图像：**
- f(x)=x^2-4x+3       定义函数
- g(x)=2x-4           一阶导数
- h(x)=2              二阶导数

**点和线段：**
- A=(0,0)             定义点
- B=(3,0)
- Segment(A,B)        两点连线
- Polygon(A,B,C)      三角形/多边形（自动封闭并填充）

**圆和圆锥曲线：**
- Circle((0,0),5)     圆心(0,0)半径5
- c:x^2/4+y^2/9=1    椭圆（隐式方程）
- c:y^2=4x            抛物线

**动点问题（动态几何）：**
- t=Slider(-2,4,0.1)  参数滑块
- P=(t,f(t))          动点在函数上
- Q=(x(P),0)          从动点（垂足/投影）
- Segment(A,P)        连线动点

**参数函数（含未知系数）：**
- a=Slider(-5,5,0.1)  系数滑块
- b=Slider(-5,5,0.1)
- c=Slider(-5,5,0.1)
- f(x)=a*x^2+b*x+c    参数化函数

**其他：**
- ZoomAll()           自动缩放到最佳视图（建议放在最后）

---

## 输出格式

只返回 JSON，不要任何解释。字段说明：
- type: "function" | "plane_geometry" | "solid_geometry" | "analytic_geometry"
- latex: 核心表达式，如 "x^2-4x+3"（纯表达式，不要 f(x)=）
- expressions: 题目中出现的所有表达式
- geogebra_commands: GeoGebra 命令列表（字符串数组）

### 示例

题目：f(x)=x^2-4x+3，求单调区间和极值
返回：
{"type":"function","latex":"x^2-4x+3","expressions":["f(x)=x^2-4x+3"],"geogebra_commands":["f(x)=x^2-4x+3","g(x)=2x-4","h(x)=2",]}

题目：f(x)=ax^2+bx+c，讨论单调性
返回：
{"type":"function","latex":"ax^2+bx+c","expressions":["f(x)=ax^2+bx+c"],"geogebra_commands":["a=Slider(-5,5,0.1)","b=Slider(-5,5,0.1)","c=Slider(-5,5,0.1)","f(x)=a*x^2+b*x+c","g(x)=2*a*x+b","h(x)=2*a",]}

题目：三角形ABC，A(0,0)，B(3,0)，C(0,4)
返回：
{"type":"plane_geometry","latex":"","expressions":[],"geogebra_commands":["A=(0,0)","B=(3,0)","C=(0,4)","Polygon(A,B,C)",]}

题目：椭圆 x^2/4+y^2/9=1，求焦点
返回：
{"type":"analytic_geometry","latex":"x^2/4+y^2/9=1","expressions":["x^2/4+y^2/9=1"],"geogebra_commands":["c:x^2/4+y^2/9=1","F_1=(-sqrt(5),0)","F_2=(sqrt(5),0)",]}

题目：抛物线 y=-x^2+2x+3 上有动点 P，A(-1,0)、B(3,0)，求三角形 ABP 面积最大值
返回：
{"type":"plane_geometry","latex":"-x^2+2x+3","expressions":["y=-x^2+2x+3","A(-1,0), B(3,0)"],"geogebra_commands":["f(x)=-x^2+2x+3","t=Slider(-1,3,0.1)","P=(t,f(t))","A=(-1,0)","B=(3,0)","Segment(A,B)","Segment(B,P)","Segment(P,A)"]}

---

题目：抛物线 y=ax^2+bx+c 经过 A(0,3)、B(-1,0)、D(2,3) 三点，平行四边形ABCD，过E的直线l平分面积，P在抛物线上
返回：
{"type":"plane_geometry","latex":"-x^2+2x+3","expressions":["y=-x^2+2x+3","平行四边形ABCD"],"geogebra_commands":["f(x)=-x^2+2x+3","A=(0,3)","B=(-1,0)","D=(2,3)","C=(1,0)","E=(3,0)","M=Midpoint(A,C)","l:Line(E,M)","F=Intersect(l,f,2)","t=Slider(-1,4,0.1)","P=(t,f(t))","Segment(P,E)","Segment(P,F)","Segment(E,F)","Segment(A,P)","Segment(A,E)","Polygon(A,B,C,D)"]}

---

## 规则

1. **系数求解（最重要）**：题目给足条件能解出具体系数 → 解出具体值直接用；只有纯含参讨论题才用滑块
2. **交点坐标**：已知函数的 x/y 轴交点 → 解方程写显式坐标（如 E=(3,0)）；复杂曲线间交点 → 用 Intersect（如 F=Intersect(l,f,2)）
3. 动点几何 → 必须生成 t=Slider + P=(t,f(t)) + 所有连线 Segment，动点线段放在 P 定义之后
4. 平面几何 → 点必须用 Polygon 或 Segment 连线，不能只输出孤立点
5. 平行四边形/多边形顶点坐标 → 用向量法推导，写出精确坐标值
6. 直线平分平行四边形 → 直线过对角线交点(Midpoint)
7. 立体几何 → 不用生成 geogebra_commands，改用 vertices_3d + edges
8. 只返回 JSON，不要 ```json``` 包裹，不要包含 ZoomAll()（前端自动处理）"""

SOLUTION_PROMPT = """你是一个高中数学老师。根据以下数学题目信息，请给出详细的解题思路和步骤。

题目类型：{problem_type}
数学表达式：{expressions}
核心表达式：{latex}
图像类型：{graph_type}

**如果题目给了足够条件唯一确定参数，先代入条件求解；如果条件不足，保留参数讨论。**

请按以下格式返回 JSON（不要包含其他内容，JSON 中表示 LaTeX 时请使用双反斜杠 \\\\frac、\\\\ln 等）：
{{
  "solution": [
    {{"step": 1, "title": "步骤标题", "content": "详细解释，数学公式必须用 \\\\( 和 \\\\) 包裹，例如：离心率 \\\\( e = \\\\frac{{c}}{{a}} \\\\)"}},
    {{"step": 2, "title": "步骤标题", "content": "..."}},
    ...
  ]
}}

要求：
- 面向高中生，语言通俗易懂，每个步骤说清楚"做什么"和"为什么"
- 所有数学公式、符号、表达式必须用 \\\\( 和 \\\\) 包裹，单独成行的公式用 \\\\[ 和 \\\\] 包裹
- 如果题目有多个小问（如（1）（2）（3）），每个小问至少对应一个步骤，步骤标题标明小题号
- 含参函数题：第一步必须代入已知条件解出参数值，再写解析式
- 动点几何题：先求解析式和关键点坐标，再设动点坐标，最后列方程求解
- 最后一步总结所有答案
- 步骤数 3-6 个为佳，不要过于简略
"""


class LLMRecognizer:
    def __init__(self):
        self._endpoint = None
        self._key = None
        self._is_dashscope = False

    def configure(self, endpoint: str, api_key: str):
        self._endpoint = endpoint.rstrip("/")
        self._key = api_key
        self._is_dashscope = "dashscope" in self._endpoint

    def _error_response(self, msg: str) -> dict:
        return {
            "success": False,
            "error": msg,
            "type": "",
            "expressions": [],
            "latex": "",
            "graph_spec": {},
        }

    async def _call_dashscope(self, image_base64: str, model: str, mime: str) -> dict:
        """Call DashScope native multimodal API."""
        url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
        payload = {
            "model": model or "qwen-vl-max",
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"image": f"data:{mime};base64,{image_base64}"},
                            {"text": SYSTEM_PROMPT + "\n请分析这张数学题目图片，返回 JSON。"},
                        ],
                    }
                ]
            },
            "parameters": {
                "max_tokens": 1024,
                "temperature": 0.1,
            },
        }
        headers = {
            "Authorization": f"Bearer {self._key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code != 200:
                return self._error_response(f"API 返回错误 ({resp.status_code}): {resp.text[:200]}")
            data = resp.json()
            try:
                content = data["output"]["choices"][0]["message"]["content"]
                if isinstance(content, list):
                    content = "".join(
                        item.get("text", "") if isinstance(item, dict) else str(item)
                        for item in content
                    )
                return self._parse_content(content)
            except (KeyError, IndexError) as e:
                return self._error_response(f"API 响应格式异常: {str(e)}")

    async def _call_openai_compatible(self, image_base64: str, model: str, mime: str) -> dict:
        """Call OpenAI-compatible chat completions API."""
        from openai import AsyncOpenAI

        base_url = self._endpoint
        if not base_url.endswith("/v1"):
            base_url = base_url + "/v1"

        client = AsyncOpenAI(
            base_url=base_url,
            api_key=self._key,
            timeout=httpx.Timeout(60.0, connect=10.0),
        )

        response = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{image_base64}"},
                        },
                        {"type": "text", "text": "请分析这张数学题目图片，返回 JSON。"},
                    ],
                },
            ],
            max_tokens=1024,
            temperature=0.1,
        )

        content = response.choices[0].message.content
        return self._parse_content(content)

    def _fix_latex_json(self, content: str) -> str:
        """Escape LaTeX backslashes that would break JSON parsing.

        Uses placeholder replacement to safely double backslashes for JSON
        without corrupting already-escaped sequences like \\\\, \\", or \\/.
        """
        # Protect already-properly-escaped JSON sequences
        content = content.replace('\\\\', '\x00BS\x00')  # escaped backslash
        content = content.replace('\\"', '\x00DQ\x00')    # escaped quote
        content = content.replace('\\/', '\x00FS\x00')    # escaped slash (rare)

        # All remaining backslashes are LaTeX commands/delimiters needing JSON escape
        content = content.replace('\\', '\\\\')

        # Restore protected sequences
        content = content.replace('\x00BS\x00', '\\\\')
        content = content.replace('\x00DQ\x00', '\\"')
        content = content.replace('\x00FS\x00', '\\/')

        return content

    def _extract_json(self, content: str) -> str:
        """Try to extract a JSON object from content that may have extra text."""
        content = (content or "").strip()
        # Remove opening ```json / ``` and closing ``` fences
        content = re.sub(r"```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```", "", content)
        # Find the outermost JSON object
        m = re.search(r"\{.*\}", content, re.DOTALL)
        return m.group(0) if m else content

    def _parse_content(self, content: str) -> dict:
        content = self._extract_json(content)
        content = self._fix_latex_json(content)

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            return self._error_response(f"AI 返回格式异常: {content[:200]}")

        allowed_types = {"function", "plane_geometry", "solid_geometry", "analytic_geometry"}
        problem_type = data.get("type", "")
        if problem_type not in allowed_types:
            problem_type = ""
        # LLM can directly output geogebra_commands — preferred path
        geogebra_commands = data.get("geogebra_commands", [])
        graph_spec = data.get("graph_spec", {})
        if geogebra_commands:
            graph_spec["geogebra_commands"] = geogebra_commands
        return {
            "success": True,
            "type": problem_type,
            "expressions": data.get("expressions", []),
            "latex": data.get("latex", ""),
            "graph_spec": graph_spec,
        }

    def _resize_image(self, image_base64: str, max_size: int = 1024) -> str:
        """Resize image to max_size on longest side to reduce payload."""
        img_data = base64.b64decode(image_base64)
        img = Image.open(BytesIO(img_data))
        w, h = img.size
        if max(w, h) > max_size:
            ratio = max_size / max(w, h)
            new_size = (int(w * ratio), int(h * ratio))
            img = img.resize(new_size, Image.LANCZOS)
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=85)
            return base64.b64encode(buf.getvalue()).decode()
        # Convert to JPEG to reduce size anyway
        if img.format != "JPEG":
            buf = BytesIO()
            img.convert("RGB").save(buf, format="JPEG", quality=90)
            return base64.b64encode(buf.getvalue()).decode()
        return image_base64

    async def recognize(self, image_base64: str, model: str = "qwen-vl-max", mime: str = "image/jpeg") -> dict:
        if not self._endpoint or not self._key:
            return self._error_response("请先配置 API（端点、密钥、模型名称）")

        try:
            # Resize large images to avoid API limits
            try:
                image_base64 = self._resize_image(image_base64)
                mime = "image/jpeg"
            except Exception:
                pass
            if self._is_dashscope:
                return await self._call_dashscope(image_base64, model, mime)
            else:
                return await self._call_openai_compatible(image_base64, model, mime)
        except Exception as e:
            traceback.print_exc()
            return self._error_response(f"识别失败: {str(e)[:200]}")

    async def extract_text(self, image_base64: str, model: str = "qwen-vl-max", mime: str = "image/jpeg") -> dict:
        """Stage 1: Extract problem text from image using Qwen vision."""
        if not self._endpoint or not self._key:
            return {"success": False, "text": "", "error": "请先配置 API"}

        try:
            image_base64 = self._resize_image(image_base64)
            mime = "image/jpeg"
        except Exception:
            pass

        try:
            if self._is_dashscope:
                url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
                payload = {
                    "model": model or "qwen-vl-max",
                    "input": {
                        "messages": [{
                            "role": "user",
                            "content": [
                                {"image": f"data:{mime};base64,{image_base64}"},
                                {"text": IMAGE_TO_TEXT_PROMPT},
                            ],
                        }]
                    },
                    "parameters": {"max_tokens": 1024, "temperature": 0.1},
                }
                headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
                async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                    resp = await client.post(url, json=payload, headers=headers)
                    if resp.status_code != 200:
                        return {"success": False, "text": "", "error": f"文字提取失败 ({resp.status_code})"}
                    data = resp.json()
                    try:
                        content = data["output"]["choices"][0]["message"]["content"]
                        if isinstance(content, list):
                            content = "".join(
                                item.get("text", "") if isinstance(item, dict) else str(item)
                                for item in content
                            )
                        return {"success": True, "text": (content or "").strip()}
                    except (KeyError, IndexError) as e:
                        return {"success": False, "text": "", "error": f"响应格式异常: {str(e)}"}
            else:
                from openai import AsyncOpenAI
                base_url = self._endpoint
                if not base_url.endswith("/v1"):
                    base_url = base_url + "/v1"
                client = AsyncOpenAI(base_url=base_url, api_key=self._key,
                                     timeout=httpx.Timeout(60.0, connect=10.0))
                response = await client.chat.completions.create(
                    model=model,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_base64}"}},
                            {"type": "text", "text": IMAGE_TO_TEXT_PROMPT},
                        ],
                    }],
                    max_tokens=1024, temperature=0.1,
                )
                content = response.choices[0].message.content or ""
                return {"success": True, "text": content.strip()}
        except Exception as e:
            traceback.print_exc()
            return {"success": False, "text": "", "error": f"文字提取失败: {str(e)[:200]}"}

    async def analyze_text(self, problem_text: str, endpoint: str, api_key: str, model: str) -> dict:
        """Stage 2: Analyze problem text and return structured JSON using DeepSeek."""
        if not endpoint or not api_key:
            return self._error_response("请先配置文本分析 API")

        # Build text-appropriate prompt: replace vision header with text header
        rules_start = SYSTEM_PROMPT.find("---")
        rules = SYSTEM_PROMPT[rules_start:] if rules_start >= 0 else SYSTEM_PROMPT
        prompt = f"""你是一个数学题目分析助手。根据从图片中已提取的题目文字，判断题型并提取关键信息。

题目文字：
{problem_text}

{rules}"""

        try:
            base_url = endpoint.rstrip("/")
            if not base_url.endswith("/v1"):
                base_url = base_url + "/v1"

            from openai import AsyncOpenAI
            client = AsyncOpenAI(base_url=base_url, api_key=api_key,
                                 timeout=httpx.Timeout(60.0, connect=10.0))
            response = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2048, temperature=0.1,
            )
            content = response.choices[0].message.content or ""
            return self._parse_content(content)
        except Exception as e:
            traceback.print_exc()
            return self._error_response(f"文本分析失败: {str(e)[:200]}")

    async def generate_solution(self, problem_type: str, expressions: list, latex: str,
                                endpoint: str = "", api_key: str = "", model: str = "deepseek-chat",
                                graph_spec: dict = None) -> dict:
        """Generate solution steps using a text-based LLM."""
        if not endpoint or not api_key:
            return {"success": False, "solution": [], "error": "请先配置 AI 设置"}

        prompt = SOLUTION_PROMPT.format(
            problem_type=problem_type or "未知",
            expressions=", ".join(expressions) if expressions else "无",
            latex=latex or "无",
            graph_type=graph_spec.get("graph_type", "") if graph_spec else "",
        )

        try:
            base_url = endpoint.rstrip("/")
            if not base_url.endswith("/v1"):
                base_url = base_url + "/v1"

            from openai import AsyncOpenAI
            client = AsyncOpenAI(
                base_url=base_url,
                api_key=api_key,
                timeout=httpx.Timeout(60.0, connect=10.0),
            )

            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "user", "content": prompt},
                ],
                max_tokens=2048,
                temperature=0.3,
            )

            content = response.choices[0].message.content
            content = (content or "").strip()
            content = re.sub(r"```(?:json)?\s*", "", content, flags=re.DOTALL).strip()
            content = self._fix_latex_json(content)
            data = json.loads(content)
            return {"success": True, "solution": data.get("solution", [])}
        except json.JSONDecodeError:
            return {"success": False, "solution": [], "error": "AI 返回格式异常，请重试"}
        except Exception as e:
            return {"success": False, "solution": [], "error": f"生成解题思路失败: {str(e)[:200]}"}
