import re
import math
from sympy import sympify, diff, symbols


class GeoGebraGenerator:
    def _latex_to_ggb(self, latex: str) -> str:
        expr_str = latex.strip()
        expr_str = re.sub(r"^[a-zA-Z]\(x\)\s*=\s*", "", expr_str)
        expr_str = re.sub(r"^y\s*=\s*", "", expr_str)
        expr_str = re.sub(r"\\left", "", expr_str)
        expr_str = re.sub(r"\\right", "", expr_str)
        expr_str = re.sub(r"(\d)([a-zA-Z])", r"\1*\2", expr_str)
        expr_str = re.sub(r"\)([a-zA-Z])", r")*\1", expr_str)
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
        expr_str = re.sub(r"\\infty", "infinity", expr_str)
        expr_str = re.sub(r"\\times", "*", expr_str)
        expr_str = re.sub(r"\\div", "/", expr_str)
        expr_str = re.sub(r"\\pm", "+-", expr_str)
        expr_str = re.sub(r"(\d)([a-zA-Z])", r"\1*\2", expr_str)
        expr_str = re.sub(r"\)([a-zA-Z])", r")*\1", expr_str)
        return expr_str

    def _generate_geometry_commands(self, elements: list) -> list:
        # Sort: sliders first, then points, then segments/lines (dependencies)
        order = {"slider": 0, "point": 1, "segment": 2, "line": 2, "circle": 2, "triangle": 2, "angle": 2}
        sorted_elements = sorted(elements, key=lambda e: order.get(e.get("type", ""), 99))
        commands = []
        for el in sorted_elements:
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
                a_str = a if isinstance(a, str) else f'({a[0]},{a[1]})'
                b_str = b if isinstance(b, str) else f'({b[0]},{b[1]})'
                commands.append(f'Segment({a_str},{b_str})')
            elif el_type == "line":
                a = params.get("point1", [0, 0])
                b = params.get("point2", [1, 1])
                a_str = a if isinstance(a, str) else f'({a[0]},{a[1]})'
                b_str = b if isinstance(b, str) else f'({b[0]},{b[1]})'
                commands.append(f'Line({a_str},{b_str})')
            elif el_type == "angle":
                a = params.get("a", [1, 0])
                b = params.get("b", [0, 0])
                c = params.get("c", [0, 1])
                commands.append(f'Angle(({a[0]},{a[1]}),({b[0]},{b[1]}),({c[0]},{c[1]}))')
            elif el_type == "slider":
                name = params.get("name", "k")
                min_val = params.get("min", -5)
                max_val = params.get("max", 5)
                step = params.get("step", 0.1)
                commands.append(f'{name}=Slider({min_val},{max_val},{step})')

        return commands

    def _clean_equation(self, eq: str) -> str:
        """Clean an equation string for GeoGebra evalCommand."""
        eq = re.sub(r"\\left", "", eq)
        eq = re.sub(r"\\right", "", eq)
        eq = re.sub(r"\\cdot", "*", eq)
        eq = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"(\1)/(\2)", eq)
        eq = re.sub(r"\^\{([^}]*)\}", r"^(\1)", eq)
        eq = re.sub(r"\\times", "*", eq)
        eq = re.sub(r"\\div", "/", eq)
        eq = re.sub(r"\s+", "", eq)
        return eq

    def _detect_conic_params(self, eq: str) -> list:
        """Detect parameter letters in conic equations for slider creation."""
        # Find single-letter variables that aren't x, y, e
        params = set(re.findall(r'(?<![a-zA-Z])[a-df-wz](?![a-zA-Z(])', eq))
        return sorted(params)

    def _generate_conic_commands(self, graph_spec: dict) -> list:
        """Generate GeoGebra commands for conic sections (ellipse, hyperbola, parabola)."""
        commands = []

        conic_eq = graph_spec.get("conic_equation", "")
        if not conic_eq:
            return commands

        eq_clean = self._clean_equation(conic_eq)

        # Detect and create sliders for parameters (e.g. a, b, p in x^2/a^2 + y^2/b^2 = 1)
        param_letters = self._detect_conic_params(eq_clean)
        for v in param_letters:
            commands.append(f"{v}=Slider(-5,5)")

        # GeoGebra can parse implicit conic equations directly
        # c: x^2/4 + y^2/9 = 1  creates the conic automatically
        commands.append(f"c:{eq_clean}")

        # Add focus points if we can detect conic type
        eq_no_spaces = re.sub(r"\s+", "", eq_clean)
        if "=" in eq_no_spaces:
            lhs, rhs = eq_no_spaces.split("=", 1)
            # Move everything to LHS: lhs - rhs = 0
            commands.append("ZoomIn(-8,-6,8,6)")

        return commands

    def _generate_dynamic_geometry_commands(self, graph_spec: dict) -> list:
        """Generate GeoGebra commands for dynamic point geometry problems.

        Uses slider-controlled moving point for precise adjustment:
        - t=Slider(-5,5) + P=(t,f(t)) for functions
        - P=Point(c) for implicit curves
        - Explicit Segment commands for visible triangle edges
        """
        commands = []

        func_expr = graph_spec.get("function_expr", "")
        curve_expr = graph_spec.get("curve_expr", "")
        fixed_points = graph_spec.get("fixed_points", [])
        moving_point = graph_spec.get("moving_point", {})
        polygon_vertices = graph_spec.get("polygon", [])

        mp_name = moving_point.get("name", "P")

        if func_expr:
            # Explicit function with slider-controlled point
            func_clean = self._clean_equation(func_expr)
            commands.append(f"f(x)={func_clean}")
            commands.append("t=Slider(-5,5,0.1)")
            commands.append(f"{mp_name}=(t,f(t))")
        elif curve_expr:
            # Implicit curve with draggable point
            curve_clean = self._clean_equation(curve_expr)
            commands.append(f"c:{curve_clean}")
            commands.append(f"{mp_name}=Point(c)")
        else:
            return commands

        # Fixed points
        for pt in fixed_points:
            name = pt.get("name", "A")
            coords = pt.get("coordinates", [0, 0])
            commands.append(f"{name}=({coords[0]},{coords[1]})")

        # Auxiliary points (dependent points like foot of perpendicular, projection, etc.)
        for ap in graph_spec.get("auxiliary_points", []):
            name = ap.get("name", "")
            definition = ap.get("definition", "")
            if name and definition:
                commands.append(f"{name}={definition}")

        # Ensure moving point is included in polygon vertices
        if mp_name and polygon_vertices and mp_name not in polygon_vertices:
            polygon_vertices = list(polygon_vertices) + [mp_name]

        # Explicit Segment commands for visible edges (instead of Polygon which may hide edges)
        if polygon_vertices and len(polygon_vertices) >= 2:
            n = len(polygon_vertices)
            for i in range(n):
                a = polygon_vertices[i]
                b = polygon_vertices[(i + 1) % n]
                commands.append(f"Segment({a},{b})")

        # Set slider range to match fixed points' x-range
        if func_expr:
            all_xs = [pt["coordinates"][0] for pt in fixed_points if pt.get("coordinates")]
            if all_xs:
                x_min, x_max = min(all_xs) - 2, max(all_xs) + 2
                for i, c in enumerate(commands):
                    if c.startswith("t=Slider"):
                        commands[i] = f"t=Slider({x_min},{x_max},0.1)"
                        break

        commands.append("ZoomAll()")
        return commands

    def _generate_solid_geometry_commands(self, graph_spec: dict) -> list:
        """Generate GeoGebra commands for solid geometry (3D projected to 2D).

        Uses isometric projection to display 3D vertices and edges in 2D.
        Hidden edges are drawn as dashed segments.
        """
        vertices_3d = graph_spec.get("vertices_3d", [])
        edges = graph_spec.get("edges", [])
        hidden_edges = graph_spec.get("hidden_edges", [])
        sphere = graph_spec.get("sphere", None)

        if not vertices_3d:
            return []

        commands = []

        # Isometric projection constants
        cos_a = math.cos(math.radians(30))  # ≈ 0.866
        sin_a = math.sin(math.radians(30))  # ≈ 0.5

        # Scale factor
        scale = graph_spec.get("projection_scale", 1.0)

        # Map vertex name → GeoGebra-safe point name, and project 3D → 2D
        for v in vertices_3d:
            name = v.get("name", "")
            coords = v.get("coordinates", [0, 0, 0])
            x3, y3, z3 = coords[0], coords[1], coords[2]

            # Isometric projection: z is up
            sx = (x3 - y3) * cos_a * scale
            sy = (x3 + y3) * sin_a * scale - z3 * scale

            commands.append(f'{name}=({round(sx, 2)},{round(sy, 2)})')

        # Draw visible edges
        for edge in edges:
            if len(edge) >= 2:
                a, b = edge[0], edge[1]
                commands.append(f'Segment({a},{b})')

        # Draw hidden edges as dashed (different segment names for styling)
        for i, edge in enumerate(hidden_edges):
            if len(edge) >= 2:
                a, b = edge[0], edge[1]
                # Create segment then set dashed style
                seg_name = f"hd_{i}"
                commands.append(f'{seg_name}=Segment({a},{b})')
                commands.append(f'SetLineStyle({seg_name},2)')

        # Draw sphere if present (as a circle in projection + great circle)
        if sphere:
            cx, cy, cz = sphere.get("center", [0, 0, 0])
            scx = (cx - cy) * cos_a * scale
            scy = (cx + cy) * sin_a * scale - cz * scale
            sr = sphere.get("radius", 1) * scale
            commands.append(f'Circle(({round(scx, 2)},{round(scy, 2)}),{round(sr, 2)})')
            # Ellipse for 3D effect - horizontal great circle (equator)
            commands.append(f'eq:Ellipse(({round(scx, 2)},{round(scy, 2)}),'
                          f'({round(scx + sr, 2)},{round(scy, 2)}),'
                          f'({round(scx, 2)},{round(scy - sr * 0.4, 2)}))')

        commands.append("ZoomAll()")
        return commands

    def _generate_function_commands(self, latex: str, ggb_expr: str, order: int) -> list:
        """Generate GeoGebra commands for explicit function y=f(x) with derivatives."""
        x = symbols("x", real=True)
        commands = []

        try:
            sympy_expr = re.sub(r"\bln\b", "log", ggb_expr)

            funcs = ["sin", "cos", "tan", "log", "exp", "sqrt", "pi", "oo"]
            placeholders = {}
            for i, fn in enumerate(funcs):
                ph = f"__{i}__"
                sympy_expr = sympy_expr.replace(fn, ph)
                placeholders[ph] = fn

            for _ in range(3):
                sympy_expr = re.sub(r"(\d)([a-zA-Z])", r"\1*\2", sympy_expr)
                sympy_expr = re.sub(r"\)([a-zA-Z\d])", r")*\1", sympy_expr)
                sympy_expr = re.sub(r"([a-zA-Z])([a-zA-Z])", r"\1*\2", sympy_expr)

            for ph, fn in placeholders.items():
                sympy_expr = sympy_expr.replace(ph, fn)

            expr = sympify(sympy_expr, locals={'x': x})

            # Parameter sliders
            free_syms = [s for s in expr.free_symbols if s.name != 'x']
            for sym in sorted(free_syms, key=lambda s: s.name):
                commands.append(f"{sym.name}=Slider(-5,5)")

            current = expr
            labels = ["f", "g", "h", "p"] + [f"d{i}" for i in range(4, order + 1)]
            commands.append(f"f(x)={ggb_expr}")
            for i in range(1, order + 1):
                current = diff(current, x)
                d_str = str(current).replace("**", "^")
                d_str = re.sub(r"\\", "", d_str)
                d_str = re.sub(r"\s+", "", d_str)
                d_str = d_str.replace("log", "ln")
                commands.append(f"{labels[i]}(x)={d_str}")
        except Exception:
            # Fallback: regex-based parameter detection
            # Find single letters that aren't 'x', 'y', 'e' (Euler's number)
            # Handle implicit multiplication: ax^2 → a, bx → b
            # First insert explicit * between letter-letter for detection
            detect_expr = re.sub(r'([a-df-wz])(x)', r'\1*\2', ggb_expr)
            detect_expr = re.sub(r'([a-df-wz])(y)', r'\1*\2', detect_expr)
            # Now find standalone single-letter variables (not part of function names)
            var_letters = set(re.findall(r'(?<![a-zA-Z])[a-df-wy-z](?![a-zA-Z(])', detect_expr))
            for v in sorted(var_letters):
                commands.append(f"{v}=Slider(-5,5)")
            commands.append(f"f(x)={ggb_expr}")

        return commands

    def generate(self, latex: str = "", order: int = 2, graph_type: str = "function",
                 geometry_elements: list = None, graph_spec: dict = None) -> dict:
        commands = []
        result_type = "function"

        # 1. Graph from graph_spec (LLM recognition result)
        if graph_spec:
            # Prefer LLM-generated GeoGebra commands directly (bypass Python generation)
            llm_commands = graph_spec.get("geogebra_commands", [])
            if llm_commands:
                return {"success": True, "commands": llm_commands, "type": graph_spec.get("graph_type", "function")}

            gtype = graph_spec.get("graph_type", "")
            if gtype == "conic":
                commands = self._generate_conic_commands(graph_spec)
                result_type = "conic"
            elif gtype == "dynamic_geometry":
                commands = self._generate_dynamic_geometry_commands(graph_spec)
                result_type = "dynamic_geometry"
            elif gtype == "solid_geometry":
                commands = self._generate_solid_geometry_commands(graph_spec)
                result_type = "solid_geometry"
            elif gtype == "geometry" and graph_spec.get("geometry_elements"):
                commands = self._generate_geometry_commands(graph_spec["geometry_elements"])
                result_type = "geometry"

        # 2. Append manual geometry elements (don't overwrite problem geometry)
        if geometry_elements:
            manual_cmds = self._generate_geometry_commands(geometry_elements)
            commands.extend(manual_cmds)
            if not commands or result_type == "function":
                result_type = "geometry"

        if commands:
            return {"success": True, "commands": commands, "type": result_type}

        # 3. No graph_spec and no geometry_elements — try fallbacks
        # Fallback: if latex looks like a conic equation (must have both x and y)
        if latex and "x" in latex and "y" in latex and re.search(r"[xy]\^2", latex) and "=" in latex:
            eq_clean = self._clean_equation(latex)
            param_letters = self._detect_conic_params(eq_clean)
            for v in param_letters:
                commands.append(f"{v}=Slider(-5,5)")
            commands.append(f"c:{eq_clean}")
            return {"success": True, "commands": commands, "type": "conic"}

        if not latex:
            return {"success": False, "commands": [], "type": "function", "error": "No expression"}

        ggb_expr = self._latex_to_ggb(latex)
        ggb_expr = re.sub(r"\s+", "", ggb_expr)
        commands = self._generate_function_commands(latex, ggb_expr, order)

        return {"success": True, "commands": commands, "type": "function"}
