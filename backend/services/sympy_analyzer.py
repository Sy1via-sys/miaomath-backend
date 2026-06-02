from sympy import sympify, diff, solve, symbols, oo, Symbol, limit
from sympy.calculus.util import stationary_points
import re


class SympyAnalyzer:
    def _latex_to_sympy(self, latex: str) -> tuple:
        x = symbols("x", real=True)

        expr_str = latex.strip()
        expr_str = re.sub(r"\\left", "", expr_str)
        expr_str = re.sub(r"\\right", "", expr_str)
        expr_str = re.sub(r"\\cdot", "*", expr_str)
        expr_str = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"(\1)/(\2)", expr_str)
        expr_str = re.sub(r"\^\{([^}]*)\}", r"**(\1)", expr_str)
        expr_str = re.sub(r"\\sqrt\{([^}]*)\}", r"sqrt(\1)", expr_str)
        expr_str = re.sub(r"\\sin", "sin", expr_str)
        expr_str = re.sub(r"\\cos", "cos", expr_str)
        expr_str = re.sub(r"\\tan", "tan", expr_str)
        expr_str = re.sub(r"\\ln", "ln", expr_str)
        expr_str = re.sub(r"\\log", "log", expr_str)
        expr_str = re.sub(r"\\exp", "exp", expr_str)
        expr_str = re.sub(r"\\pi", "pi", expr_str)
        expr_str = re.sub(r"\\infty", "oo", expr_str)
        expr_str = re.sub(r"\\cdot", "*", expr_str)

        try:
            expr = sympify(expr_str, locals={'x': x})
            return expr, x, None
        except Exception as e:
            return None, x, str(e)

    def analyze(self, latex: str, order: int = 2) -> dict:
        expr, x, error = self._latex_to_sympy(latex)
        if error:
            return {"success": False, "error": f"表达式语法错误: {error}"}

        if not expr.has(x):
            return {
                "success": True,
                "derivatives": [],
                "extrema": [],
                "zeros": [],
                "inflection_points": [],
                "monotonic_increasing": [],
                "monotonic_decreasing": [],
                "concave_up": [],
                "concave_down": [],
                "domain": "R",
                "asymptotes": [],
            }

        result = {
            "success": True,
            "derivatives": [],
            "extrema": [],
            "zeros": [],
            "inflection_points": [],
            "monotonic_increasing": [],
            "monotonic_decreasing": [],
            "concave_up": [],
            "concave_down": [],
            "asymptotes": [],
        }

        # Derivatives 1st through Nth order
        current = expr
        for i in range(1, order + 1):
            try:
                current = diff(current, x)
                result["derivatives"].append({
                    "order": i,
                    "expression": str(current).replace("**", "^"),
                })
            except Exception:
                break

        # Zeros
        try:
            zeros = solve(expr, x)
            result["zeros"] = [
                float(z.evalf()) if z.is_real else None
                for z in zeros
                if z.is_real and z.is_finite
            ]
            result["zeros"] = [z for z in result["zeros"] if z is not None]
        except Exception:
            pass

        # Extrema (stationary points where first derivative = 0)
        try:
            first_deriv = diff(expr, x)
            second_deriv = diff(first_deriv, x)
            stat_pts = solve(first_deriv, x)
            for pt in stat_pts:
                if pt.is_real and pt.is_finite:
                    val = float(second_deriv.subs(x, pt).evalf())
                    pt_val = float(pt.evalf())
                    if abs(val) < 1e-10:
                        continue
                    elif val > 0:
                        result["extrema"].append({"point": round(pt_val, 4), "type": "极小值"})
                    else:
                        result["extrema"].append({"point": round(pt_val, 4), "type": "极大值"})
        except Exception:
            pass

        # Inflection points (second derivative = 0)
        try:
            if order >= 2:
                second_deriv = diff(expr, x, 2)
                inflection = solve(second_deriv, x)
                for pt in inflection:
                    if pt.is_real and pt.is_finite:
                        result["inflection_points"].append(round(float(pt.evalf()), 4))
        except Exception:
            pass

        return result
