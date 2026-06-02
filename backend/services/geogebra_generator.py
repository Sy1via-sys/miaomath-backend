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

    def generate(self, latex: str, order: int = 2) -> dict:
        ggb_expr = self._latex_to_ggb(latex)
        x = symbols("x", real=True)

        commands = [f"f(x)={ggb_expr}"]

        try:
            expr = sympify(ggb_expr, locals={'x': x})
            current = expr
            labels = ["f", "f'", "f''", "f'''"] + [f"f^({i})" for i in range(4, order + 1)]
            for i in range(1, order + 1):
                current = diff(current, x)
                d_str = str(current)
                d_str = d_str.replace("**", "^")
                d_str = re.sub(r"\\", "", d_str)
                ggb_label = labels[i]
                commands.append(f"{ggb_label}(x)={d_str}")
        except Exception:
            pass

        return {"success": True, "commands": commands}
