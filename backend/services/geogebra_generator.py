import re
from sympy import sympify, diff, symbols


class GeoGebraGenerator:
    def _latex_to_ggb(self, latex: str) -> str:
        expr_str = latex.strip()
        expr_str = re.sub(r"\\left", "", expr_str)
        expr_str = re.sub(r"\\right", "", expr_str)
        expr_str = re.sub(r"\\cdot", "*", expr_str)
        expr_str = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"((\1)/(\2))", expr_str)
        expr_str = re.sub(r"\^\{([^}]*)\}", r"^(\1)", expr_str)
        expr_str = re.sub(r"\\sqrt\{([^}]*)\}", r"sqrt(\1)", expr_str)
        expr_str = re.sub(r"\\sin", "sin", expr_str)
        expr_str = re.sub(r"\\cos", "cos", expr_str)
        expr_str = re.sub(r"\\tan", "tan", expr_str)
        expr_str = re.sub(r"\\ln", "ln", expr_str)
        expr_str = re.sub(r"\\log", "log", expr_str)
        expr_str = re.sub(r"\\exp", "exp", expr_str)
        expr_str = re.sub(r"\\pi", "pi", expr_str)
        return expr_str

    def _generate_geometry_commands(self, elements: list) -> list:
        commands = []
        for el in elements:
            el_type = el.get("type", "")
            params = el.get("params", {})
            if el_type == "point":
                p = params.get("coordinates", [0, 0])
                name = params.get("name", "A")
                commands.append(f'{name}=({p[0]},{p[1]})')
            elif el_type == "circle":
                c = params.get("center", [0, 0])
                r = params.get("radius", 1)
                name = params.get("name", "c")
                commands.append(f'{name}=Circle(({c[0]},{c[1]}),{r})')
            elif el_type == "triangle":
                v = params.get("vertices", [[0, 0], [3, 0], [0, 4]])
                for i, (vx, vy) in enumerate(v):
                    commands.append(f'{chr(65+i)}=({vx},{vy})')
                names = [chr(65+i) for i in range(len(v))]
                commands.append(f'Polygon({"".join(names)})')
            elif el_type == "segment":
                a = params.get("from", [0, 0])
                b = params.get("to", [3, 0])
                commands.append(f'Segment(({a[0]},{a[1]}),({b[0]},{b[1]}))')
            elif el_type == "line":
                a = params.get("point1", [0, 0])
                b = params.get("point2", [1, 1])
                commands.append(f'Line(({a[0]},{a[1]}),({b[0]},{b[1]}))')
            elif el_type == "angle":
                a = params.get("a", [1, 0])
                b = params.get("b", [0, 0])
                c = params.get("c", [0, 1])
                commands.append(f'Angle(({a[0]},{a[1]}),({b[0]},{b[1]}),({c[0]},{c[1]}))')
        return commands

    def generate(self, latex: str = "", order: int = 2, graph_type: str = "function",
                 geometry_elements: list = None) -> dict:
        if graph_type == "geometry" and geometry_elements:
            commands = self._generate_geometry_commands(geometry_elements)
            return {"success": True, "commands": commands, "type": "geometry"}

        if not latex:
            return {"success": False, "commands": [], "type": "function", "error": "No expression"}

        ggb_expr = self._latex_to_ggb(latex)
        x = symbols("x", real=True)
        commands = [f"f(x)={ggb_expr}"]

        try:
            expr = sympify(ggb_expr, locals={'x': x})
            current = expr
            labels = ["f", "f'", "f''", "f'''"] + [f"f^({i})" for i in range(4, order + 1)]
            for i in range(1, order + 1):
                current = diff(current, x)
                d_str = str(current).replace("**", "^")
                d_str = re.sub(r"\\", "", d_str)
                commands.append(f"{labels[i]}(x)={d_str}")
        except Exception:
            pass

        return {"success": True, "commands": commands, "type": "function"}
