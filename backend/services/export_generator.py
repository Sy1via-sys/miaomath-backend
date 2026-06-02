import base64
import json


class ExportGenerator:
    def generate_html(self, commands: list, title: str = "Math Graph") -> str:
        cmd_json = json.dumps(commands, ensure_ascii=False)
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif; background: #f8fafc; }}
  .header {{ background: #fff; padding: 12px 20px; border-bottom: 1px solid #e2e8f0; display: flex; align-items: center; gap: 8px; }}
  .header h1 {{ font-size: 16px; color: #1e293b; }}
  .container {{ display: flex; flex-wrap: wrap; gap: 8px; padding: 16px; }}
  .graph {{ flex: 1; min-width: 400px; height: 400px; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; overflow: hidden; }}
  .graph iframe {{ width: 100%; height: 100%; border: none; }}
</style>
</head>
<body>
<div class="header"><span style="font-size:20px">∑</span><h1>{title}</h1></div>
<div class="container" id="container"></div>
<script>
  const commands = {cmd_json};
  const container = document.getElementById("container");
  commands.forEach(function(cmd) {{
    const div = document.createElement("div");
    div.className = "graph";
    const iframe = document.createElement("iframe");
    iframe.src = "https://www.geogebra.org/graphing?appName=graphing&showToolBar=false&showAlgebraInput=false&showMenuBar=false&language=zh&width=" + div.clientWidth + "&height=400";
    div.appendChild(iframe);
    container.appendChild(div);
    iframe.onload = function() {{
      setTimeout(function() {{
        iframe.contentWindow.postMessage({{command: "eval", value: cmd}}, "https://www.geogebra.org");
      }}, 1000);
    }};
  }});
</script>
</body>
</html>"""

    def generate_ggb(self, commands: list) -> str:
        lines = []
        for cmd in commands:
            lines.append(cmd)
        return "\n".join(lines)

    def generate(self, commands: list, format_type: str, title: str = "Math Graph") -> dict:
        if format_type == "html":
            content = self.generate_html(commands, title)
            return {
                "success": True,
                "format": "html",
                "content": content,
                "filename": "math-graph.html",
                "mime": "text/html",
            }
        elif format_type == "ggb":
            content = self.generate_ggb(commands)
            return {
                "success": True,
                "format": "ggb",
                "content": content,
                "filename": "math-graph.ggb",
                "mime": "application/vnd.geogebra.file",
            }
        else:
            return {"success": False, "error": f"Unsupported format: {format_type}"}
