from sympy import sympify, diff, solve, symbols, oo, Symbol, limit, sqrt as sympy_sqrt
from sympy.calculus.util import stationary_points
import re
import math


class SympyAnalyzer:
    def _latex_to_sympy(self, latex: str) -> tuple:
        x = symbols("x", real=True)

        expr_str = latex.strip()
        expr_str = re.sub(r"^[a-zA-Z]\(x\)\s*=\s*", "", expr_str)
        expr_str = re.sub(r"^y\s*=\s*", "", expr_str)

        # Remove LaTeX formatting
        expr_str = re.sub(r"\\left", "", expr_str)
        expr_str = re.sub(r"\\right", "", expr_str)
        expr_str = re.sub(r"\\cdot", "*", expr_str)
        expr_str = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"(\1)/(\2)", expr_str)
        expr_str = re.sub(r"\^\{([^}]*)\}", r"**(\1)", expr_str)
        # Also handle bare ^ (e.g. x^2, x^(a+b))
        expr_str = re.sub(r"\^\(([^)]*)\)", r"**(\1)", expr_str)
        expr_str = re.sub(r"\^(\d+)", r"**(\1)", expr_str)
        expr_str = re.sub(r"\^([a-zA-Z])", r"**(\1)", expr_str)
        expr_str = re.sub(r"\\sqrt\{([^}]*)\}", r"sqrt(\1)", expr_str)

        # Convert LaTeX functions to SymPy equivalents
        expr_str = re.sub(r"\\sin", "sin", expr_str)
        expr_str = re.sub(r"\\cos", "cos", expr_str)
        expr_str = re.sub(r"\\tan", "tan", expr_str)
        expr_str = re.sub(r"\\ln", "log", expr_str)
        expr_str = re.sub(r"\\log", "log", expr_str)
        expr_str = re.sub(r"\\exp", "exp", expr_str)
        expr_str = re.sub(r"\\pi", "pi", expr_str)
        expr_str = re.sub(r"\\infty", "oo", expr_str)
        expr_str = re.sub(r"\bln\b", "log", expr_str)

        # Strip all spaces (SymPy doesn't need them)
        expr_str = re.sub(r"\s+", "", expr_str)

        # Protect known function names from implicit multiplication
        funcs = ["sin", "cos", "tan", "log", "exp", "sqrt", "pi", "oo"]
        placeholders = {}
        for i, fn in enumerate(funcs):
            ph = f"__{i}__"
            expr_str = expr_str.replace(fn, ph)
            placeholders[ph] = fn

        # Implicit multiplication: digit+letter, )+number/letter, letter+letter
        for _ in range(3):
            expr_str = re.sub(r"(\d)([a-zA-Z])", r"\1*\2", expr_str)
            expr_str = re.sub(r"\)([a-zA-Z\d])", r")*\1", expr_str)
            expr_str = re.sub(r"([a-zA-Z])([a-zA-Z])", r"\1*\2", expr_str)

        # Restore function names
        for ph, fn in placeholders.items():
            expr_str = expr_str.replace(ph, fn)

        try:
            expr = sympify(expr_str, locals={'x': x})
            return expr, x, None
        except Exception as e:
            return None, x, str(e)

    def _is_conic_equation(self, latex: str) -> bool:
        """Check if a LaTeX string likely represents a conic section equation."""
        clean = latex.strip()
        clean = re.sub(r"\\left", "", clean)
        clean = re.sub(r"\\right", "", clean)
        clean = re.sub(r"\\cdot", "*", clean)
        clean = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"(\1)/(\2)", clean)
        clean = re.sub(r"\^\{([^}]*)\}", r"^\1", clean)
        clean = re.sub(r"\\[a-zA-Z]+", "", clean)
        clean = re.sub(r"\s+", "", clean)
        if "=" not in clean:
            return False
        # Must involve both x and y (conic equations relate two variables)
        return "x" in clean and "y" in clean

    def _analyze_conic(self, latex: str) -> dict:
        """Analyze conic section properties from LaTeX equation."""
        result = {
            "success": True,
            "conic_type": "unknown",
            "standard_form": "",
            "parameters": {},
            "center": [0, 0],
            "foci": [],
            "eccentricity": None,
            "asymptotes": [],
            "directrix": None,
            "derivatives": [],
            "extrema": [],
            "zeros": [],
            "inflection_points": [],
        }

        # Clean the equation
        eq = latex.strip()
        eq = re.sub(r"\\left", "", eq)
        eq = re.sub(r"\\right", "", eq)
        eq = re.sub(r"\\cdot", "*", eq)
        eq = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"(\1)/(\2)", eq)
        eq = re.sub(r"\^\{([^}]*)\}", r"^\1", eq)
        eq = re.sub(r"\s+", "", eq)

        # Implicit multiplication for SymPy parsing
        for _ in range(3):
            eq = re.sub(r"(\d)([a-zA-Z])", r"\1*\2", eq)
            eq = re.sub(r"\)([a-zA-Z\d])", r")*\1", eq)
            eq = re.sub(r"([a-zA-Z])([a-zA-Z])", r"\1*\2", eq)

        # Split into LHS and RHS
        parts = eq.split("=", 1)
        if len(parts) != 2:
            return result
        lhs, rhs = parts

        # Try to parse with SymPy as implicit equation in x and y
        try:
            x, y = symbols("x y", real=True)
            # Move everything to LHS
            lhs_expr = sympify(lhs, locals={'x': x, 'y': y})
            rhs_expr = sympify(rhs, locals={'x': x, 'y': y})
            implicit_expr = lhs_expr - rhs_expr
        except Exception:
            return result

        # Detect conic type by checking x^2 and y^2 coefficients
        try:
            # Collect coefficients for x^2, y^2, xy, x, y, constant
            from sympy import Poly
            poly = Poly(implicit_expr, x, y)
            coeffs = poly.as_dict()

            # Extract coefficients
            x2_coeff = coeffs.get((2, 0), 0)
            y2_coeff = coeffs.get((0, 2), 0)
            xy_coeff = coeffs.get((1, 1), 0)
            x_coeff = coeffs.get((1, 0), 0)
            y_coeff = coeffs.get((0, 1), 0)
            const = coeffs.get((0, 0), 0)

            # Move constant to RHS: Ax^2 + Bxy + Cy^2 + Dx + Ey = -F
            # Handle both numeric and symbolic coefficients
            def _to_float(v):
                try:
                    return float(v) if v else 0.0
                except (TypeError, ValueError):
                    return None

            A = _to_float(x2_coeff)
            B = _to_float(xy_coeff)
            C = _to_float(y2_coeff)
            D = _to_float(x_coeff)
            E = _to_float(y_coeff)
            F = _to_float(const)

            has_symbolic = any(v is None for v in [A, B, C, D, E, F])

            if has_symbolic:
                # Symbolic coefficients: detect conic type from term structure
                has_x2 = x2_coeff is not None and x2_coeff != 0
                has_y2 = y2_coeff is not None and y2_coeff != 0
                has_xy = xy_coeff is not None and xy_coeff != 0
                if has_x2 and has_y2 and not has_xy:
                    result["conic_type"] = "ellipse"
                    result["standard_form"] = eq
                elif has_x2 ^ has_y2:
                    result["conic_type"] = "parabola"
                    result["standard_form"] = eq
                else:
                    result["conic_type"] = "conic"
                    result["standard_form"] = eq
                return result

            A = A or 0.0
            B = B or 0.0
            C = C or 0.0
            D = D or 0.0
            E = E or 0.0
            F = F or 0.0

            discriminant = B**2 - 4 * A * C

            if A == 0 and C == 0:
                return result  # Not a conic

            # Remove rotation (B ≠ 0) - too complex, skip for now
            if abs(B) > 1e-10:
                result["conic_type"] = "rotated_conic"
                result["standard_form"] = eq
                return result

            # Determine conic type by discriminant
            if discriminant < 0:
                # Ellipse (or circle if A == C)
                if abs(A) < 1e-10 or abs(C) < 1e-10:
                    result["conic_type"] = "degenerate"
                    return result

                # Normalize to x^2/a^2 + y^2/b^2 = 1
                # Complete the square for x and y
                h = -D / (2 * A) if abs(A) > 1e-10 else 0
                k = -E / (2 * C) if abs(C) > 1e-10 else 0

                # RHS after moving constant
                rhs_val = -F + A * h**2 + C * k**2
                if rhs_val <= 0:
                    result["conic_type"] = "degenerate"
                    return result

                a_sq = rhs_val / A
                b_sq = rhs_val / C

                if a_sq <= 0 or b_sq <= 0:
                    result["conic_type"] = "degenerate"
                    return result

                a = math.sqrt(a_sq)
                b = math.sqrt(b_sq)
                result["center"] = [round(h, 4) or 0.0, round(k, 4) or 0.0]

                if abs(A - C) < 1e-10:
                    result["conic_type"] = "circle"
                    result["parameters"] = {"radius": round(a, 4)}
                    if abs(h) < 1e-10 and abs(k) < 1e-10:
                        result["standard_form"] = f"x^2 + y^2 = {self._fmt(a**2)}"
                    else:
                        result["standard_form"] = f"{self._shift('x', h)}^2 + {self._shift('y', k)}^2 = {self._fmt(a**2)}"
                else:
                    result["conic_type"] = "ellipse"
                    result["parameters"] = {"a": round(max(a, b), 4), "b": round(min(a, b), 4)}
                    if abs(h) < 1e-10 and abs(k) < 1e-10:
                        result["standard_form"] = f"{self._tex_frac('x^2', self._fmt(a_sq))} + {self._tex_frac('y^2', self._fmt(b_sq))} = 1"
                    else:
                        result["standard_form"] = f"{self._tex_frac_sq('x', h, self._fmt(a_sq))} + {self._tex_frac_sq('y', k, self._fmt(b_sq))} = 1"

                    # Foci
                    c = math.sqrt(abs(a_sq - b_sq))
                    if a_sq > b_sq:
                        result["foci"] = [
                            [round(h - c, 4) or 0.0, round(k, 4) or 0.0],
                            [round(h + c, 4) or 0.0, round(k, 4) or 0.0],
                        ]
                    else:
                        result["foci"] = [
                            [round(h, 4) or 0.0, round(k - c, 4) or 0.0],
                            [round(h, 4) or 0.0, round(k + c, 4) or 0.0],
                        ]
                    result["eccentricity"] = round(c / max(a, b), 4)

            elif discriminant > 0:
                # Hyperbola
                if abs(A) < 1e-10 or abs(C) < 1e-10:
                    result["conic_type"] = "degenerate"
                    return result

                h = -D / (2 * A) if abs(A) > 1e-10 else 0
                k = -E / (2 * C) if abs(C) > 1e-10 else 0

                rhs_val = -F + A * h**2 + C * k**2

                # x^2/a^2 - y^2/b^2 = 1 or y^2/a^2 - x^2/b^2 = 1
                transverse_horizontal = True  # Default
                if A > 0 and C < 0:
                    # Horizontal hyperbola: x^2/a^2 - y^2/b^2 = 1
                    if rhs_val <= 0:
                        result["conic_type"] = "degenerate"
                        return result
                    a_sq = rhs_val / A
                    b_sq = -rhs_val / C  # C is negative
                elif A < 0 and C > 0:
                    # Vertical hyperbola: y^2/a^2 - x^2/b^2 = 1
                    if rhs_val <= 0:
                        result["conic_type"] = "degenerate"
                        return result
                    a_sq = rhs_val / C
                    b_sq = -rhs_val / A
                    transverse_horizontal = False
                else:
                    result["conic_type"] = "degenerate"
                    return result

                if a_sq <= 0 or b_sq <= 0:
                    result["conic_type"] = "degenerate"
                    return result

                a = math.sqrt(a_sq)
                b = math.sqrt(b_sq)
                c = math.sqrt(a_sq + b_sq)
                result["center"] = [round(h, 4) or 0.0, round(k, 4) or 0.0]
                result["conic_type"] = "hyperbola"
                result["parameters"] = {"a": round(a, 4), "b": round(b, 4), "c": round(c, 4)}
                if abs(h) < 1e-10 and abs(k) < 1e-10:
                    if transverse_horizontal:
                        result["standard_form"] = f"{self._tex_frac('x^2', self._fmt(a_sq))} - {self._tex_frac('y^2', self._fmt(b_sq))} = 1"
                    else:
                        result["standard_form"] = f"{self._tex_frac('y^2', self._fmt(a_sq))} - {self._tex_frac('x^2', self._fmt(b_sq))} = 1"
                else:
                    if transverse_horizontal:
                        result["standard_form"] = f"{self._tex_frac_sq('x', h, self._fmt(a_sq))} - {self._tex_frac_sq('y', k, self._fmt(b_sq))} = 1"
                    else:
                        result["standard_form"] = f"{self._tex_frac_sq('y', k, self._fmt(a_sq))} - {self._tex_frac_sq('x', h, self._fmt(b_sq))} = 1"
                if transverse_horizontal:
                    result["foci"] = [
                        [round(h - c, 4) or 0.0, round(k, 4) or 0.0],
                        [round(h + c, 4) or 0.0, round(k, 4) or 0.0],
                    ]
                    slope = b / a
                else:
                    result["foci"] = [
                        [round(h, 4) or 0.0, round(k - c, 4) or 0.0],
                        [round(h, 4) or 0.0, round(k + c, 4) or 0.0],
                    ]
                    slope = a / b
                result["eccentricity"] = round(c / a, 4)
                y_int_1 = k - slope * h
                y_int_2 = k + slope * h
                def _asymp_line(sl, yi):
                    sl_str = self._fmt(sl)
                    if abs(yi) < 1e-10:
                        return f"y = {sl_str}x"
                    sign = "+" if yi > 0 else "-"
                    return f"y = {sl_str}x {sign} {self._fmt(abs(yi))}"
                result["asymptotes"] = [
                    _asymp_line(slope, y_int_1),
                    _asymp_line(-slope, y_int_2),
                ]

            else:
                # Parabola (discriminant == 0)
                if abs(A) < 1e-10 and abs(C) > 1e-10:
                    # Horizontal parabola: y^2 = 4px  (A=0, C≠0)
                    result["conic_type"] = "parabola"
                    k = -E / (2 * C)
                    h = (C * k**2 + F) / (-D) if abs(D) > 1e-10 else 0
                    p = abs(D / (4 * C))
                    if abs(h) < 1e-10 and abs(k) < 1e-10:
                        result["standard_form"] = f"y^2 = {self._fmt(4*p)}x"
                    else:
                        result["standard_form"] = f"{self._shift('y', k)}^2 = {self._fmt(4*p)}{self._shift('x', h)}"
                    result["parameters"] = {"p": round(p, 4)}
                    result["focus"] = [round(h + p, 4) or 0.0, round(k, 4) or 0.0]
                    result["directrix"] = f"x = {self._fmt(h - p)}"
                elif abs(C) < 1e-10 and abs(A) > 1e-10:
                    # Vertical parabola: x^2 = 4py  (C=0, A≠0)
                    result["conic_type"] = "parabola"
                    h = -D / (2 * A)
                    k = (A * h**2 + F) / (-E) if abs(E) > 1e-10 else 0
                    p = abs(E / (4 * A))
                    if abs(h) < 1e-10 and abs(k) < 1e-10:
                        result["standard_form"] = f"x^2 = {self._fmt(4*p)}y"
                    else:
                        result["standard_form"] = f"{self._shift('x', h)}^2 = {self._fmt(4*p)}{self._shift('y', k)}"
                    result["parameters"] = {"p": round(p, 4)}
                    result["focus"] = [round(h, 4) or 0.0, round(k + p, 4) or 0.0]
                    result["directrix"] = f"y = {self._fmt(k - p)}"
                else:
                    result["conic_type"] = "parabola_rotated"

        except Exception:
            # Fallback: simple regex pattern matching for standard forms
            result.update(self._fallback_conic_analysis(eq))

        return result

    def _fallback_conic_analysis(self, eq: str) -> dict:
        """Simple regex-based conic analysis for standard forms."""
        result = {}

        # Circle: x^2 + y^2 = r^2
        circle_match = re.match(r"x\^2\s*\+\s*y\^2\s*=\s*([\d.]+)", eq)
        if circle_match:
            r_sq = float(circle_match.group(1))
            r = math.sqrt(r_sq)
            result["conic_type"] = "circle"
            result["standard_form"] = f"x^2 + y^2 = {round(r_sq,4)}"
            result["parameters"] = {"radius": round(r, 4)}
            result["center"] = [0, 0]
            return result

        # Ellipse: x^2/a^2 + y^2/b^2 = 1
        ellipse_match = re.match(
            r"x\^2/([\d.]+)\s*\+\s*y\^2/([\d.]+)\s*=\s*1", eq
        )
        if not ellipse_match:
            ellipse_match = re.match(
                r"y\^2/([\d.]+)\s*\+\s*x\^2/([\d.]+)\s*=\s*1", eq
            )
        if ellipse_match:
            a_sq = float(ellipse_match.group(1))
            b_sq = float(ellipse_match.group(2))
            a = math.sqrt(a_sq)
            b = math.sqrt(b_sq)
            result["conic_type"] = "ellipse"
            result["parameters"] = {"a": round(max(a, b), 4), "b": round(min(a, b), 4)}
            result["standard_form"] = f"{self._tex_frac('x^2', str(round(a_sq,4)))} + {self._tex_frac('y^2', str(round(b_sq,4)))} = 1"
            result["center"] = [0, 0]
            c = math.sqrt(abs(a_sq - b_sq))
            if a_sq > b_sq:
                result["foci"] = [[round(-c, 4), 0], [round(c, 4), 0]]
            else:
                result["foci"] = [[0, round(-c, 4)], [0, round(c, 4)]]
            result["eccentricity"] = round(c / max(a, b), 4)
            return result

        # Hyperbola: x^2/a^2 - y^2/b^2 = 1
        hyper_match = re.match(
            r"x\^2/([\d.]+)\s*-\s*y\^2/([\d.]+)\s*=\s*1", eq
        )
        if hyper_match:
            a_sq = float(hyper_match.group(1))
            b_sq = float(hyper_match.group(2))
            a = math.sqrt(a_sq)
            b = math.sqrt(b_sq)
            c = math.sqrt(a_sq + b_sq)
            result["conic_type"] = "hyperbola"
            result["parameters"] = {"a": round(a, 4), "b": round(b, 4), "c": round(c, 4)}
            result["standard_form"] = f"{self._tex_frac('x^2', str(round(a_sq,4)))} - {self._tex_frac('y^2', str(round(b_sq,4)))} = 1"
            result["center"] = [0, 0]
            result["foci"] = [[round(-c, 4), 0], [round(c, 4), 0]]
            result["eccentricity"] = round(c / a, 4)
            result["asymptotes"] = [
                f"y = {round(b/a, 4)}x",
                f"y = -{round(b/a, 4)}x",
            ]
            return result

        # Parabola: y^2 = 4px (or y^2 = 2px, y^2 = kx)
        para_match = re.match(r"y\^2\s*=\s*([\d.]+)\s*\*?\s*x", eq)
        if para_match:
            coeff = float(para_match.group(1))
            p = coeff / 4  # Standard form: y^2 = 4px
            result["conic_type"] = "parabola"
            result["standard_form"] = f"y^2 = {round(coeff,4)}x"
            result["parameters"] = {"p": round(p, 4)}
            result["focus"] = [round(p, 4), 0]
            result["directrix"] = f"x = {round(-p, 4)}"
            return result

        # Parabola: x^2 = 4py
        para_match = re.match(r"x\^2\s*=\s*([\d.]+)\s*\*?\s*y", eq)
        if para_match:
            coeff = float(para_match.group(1))
            p = coeff / 4
            result["conic_type"] = "parabola"
            result["standard_form"] = f"x^2 = {round(coeff,4)}y"
            result["parameters"] = {"p": round(p, 4)}
            result["focus"] = [0, round(p, 4)]
            result["directrix"] = f"y = {round(-p, 4)}"
            return result

        return result

    @staticmethod
    def _clean_display(expr_str: str) -> str:
        """Remove unnecessary * and convert to KaTeX-compatible LaTeX notation."""
        s = re.sub(r'(\d)\*([a-zA-Z])', r'\1\2', expr_str)
        s = re.sub(r'\)\*([a-zA-Z\d])', r')\1', s)
        s = re.sub(r'(\d)\*\(', r'\1(', s)
        # Remove * between a letter and a digit (x*2 → x2, but use \cdot for clarity)
        s = re.sub(r'([a-zA-Z])\*(\d)', r'\1\\cdot\2', s)

        # Convert SymPy function names to LaTeX commands for KaTeX rendering
        s = re.sub(r'\barcsin\b', r'\\arcsin', s)
        s = re.sub(r'\barccos\b', r'\\arccos', s)
        s = re.sub(r'\barctan\b', r'\\arctan', s)
        s = re.sub(r'\basin\b', r'\\arcsin', s)
        s = re.sub(r'\bacos\b', r'\\arccos', s)
        s = re.sub(r'\batan\b', r'\\arctan', s)
        s = re.sub(r'\bsinh\b', r'\\sinh', s)
        s = re.sub(r'\bcosh\b', r'\\cosh', s)
        s = re.sub(r'\btanh\b', r'\\tanh', s)
        s = re.sub(r'\bcot\b', r'\\cot', s)
        s = re.sub(r'\bsec\b', r'\\sec', s)
        s = re.sub(r'\bcsc\b', r'\\csc', s)
        s = re.sub(r'\bsin\b', r'\\sin', s)
        s = re.sub(r'\bcos\b', r'\\cos', s)
        s = re.sub(r'\btan\b', r'\\tan', s)
        s = re.sub(r'\bpi\b', r'\\pi', s)
        s = re.sub(r'\blog\b', r'\\ln', s)  # SymPy log = natural log = ln
        s = re.sub(r'\bexp\b', r'\\exp', s)
        s = re.sub(r'\boo\b', r'\\infty', s)
        # E (Euler's number) → e
        s = re.sub(r'\bE\b', r'e', s)
        # Abs(x) → |x|
        s = re.sub(r'Abs\(([^()]*(?:\([^()]*\)[^()]*)*)\)', r'|\1|', s)
        # Remove * before LaTeX commands (2x*\sin → 2x\sin)
        s = re.sub(r'\*\\([a-zA-Z]+)', r'\\\1', s)
        # Remove remaining * between letters (x*y → xy)
        s = re.sub(r'([a-zA-Z])\*([a-zA-Z])', r'\1\2', s)
        return s

    @staticmethod
    def _fmt(n, decimals=4):
        """Format a number: strip trailing zeros, handle -0.0 → 0."""
        if abs(n) < 1e-10:
            return "0"
        s = f"{n:.{decimals}f}".rstrip('0').rstrip('.')
        return s

    def _shift(self, var, val):
        """Format (var - val) or (var + val) or just var when val is 0."""
        if abs(val) < 1e-10:
            return var
        if val < 0:
            return f"({var}+{self._fmt(-val)})"
        return f"({var}-{self._fmt(val)})"

    def _tex_frac(self, num, den):
        """Format a LaTeX fraction: \\frac{num}{den}."""
        return f"\\frac{{{num}}}{{{den}}}"

    def _tex_frac_sq(self, var, val, den):
        """Format a shifted squared variable over denominator, e.g. \\frac{(x-2)^2}{4}."""
        shifted = self._shift(var, val)
        return self._tex_frac(f"{shifted}^2", den)

    def analyze(self, latex: str, order: int = 2) -> dict:
        # Check if this is a conic section equation
        if self._is_conic_equation(latex):
            return self._analyze_conic(latex)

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
                    "expression": self._clean_display(str(current).replace("**", "^")),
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
