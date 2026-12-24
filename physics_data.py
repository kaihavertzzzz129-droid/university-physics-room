import io
import re
import base64
import sqlite3
import numpy as np
import sympy as sp
import matplotlib.pyplot as plt
from PIL import Image
from pypdf import PdfReader

DB_PATH = "physics_room-v2.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS global_chat (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            country TEXT DEFAULT '',
            avatar_b64 TEXT DEFAULT '',
            message TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


def to_katex(text: str) -> str:
    if not text:
        return ""
    # Convert \[...\] and \(...\) to $$...$$ and $...$
    text = re.sub(r"\\\[(.*?)\\\]", r"$$\1$$", text, flags=re.DOTALL)
    text = re.sub(r"\\\((.*?)\\\)", r"$\1$", text, flags=re.DOTALL)
    # Fix accidental double-escaped backslashes like \\text or \\times
    text = text.replace("\\\\text", "\\text").replace("\\\\times", "\\times")
    # Fix \text(...) parentheses into \text{...} curly braces for KaTeX
    text = re.sub(r"\\text\(([^)]+)\)", r"\\text{\1}", text)
    return text
def compress_image(uploaded_file, max_size: int = 1024) -> str:
    img = Image.open(uploaded_file).convert("RGB")
    img.thumbnail((max_size, max_size))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def extract_pdf_text(uploaded_file) -> str:
    reader = PdfReader(uploaded_file)
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages).strip()


def plot_physics_function(expr_str: str, x_min: float, x_max: float, y_label: str = "y"):
    try:
        if x_max <= x_min:
            return None, "x max must be greater than x min."
        x = sp.Symbol("x")
        expr = sp.sympify(expr_str)
        f_num = sp.lambdify(x, expr, modules=["numpy"])

        xs = np.linspace(float(x_min), float(x_max), 500)
        ys = f_num(xs)
        if np.isscalar(ys):
            ys = np.full_like(xs, float(ys))

        plt.style.use("dark_background")
        fig, ax = plt.subplots(figsize=(6.5, 4), facecolor="#000000")
        ax.set_facecolor("#000000")
        ax.plot(xs, ys, color="#00E5FF", linewidth=2.2, label=f"y = {expr_str}")
        ax.axhline(0, color="#444444", linewidth=0.9, linestyle="--")
        ax.axvline(0, color="#444444", linewidth=0.9, linestyle="--")
        ax.grid(True, color="#1F1F1F", linestyle=":", linewidth=0.8)
        ax.set_xlabel("x", color="#FFFFFF")
        ax.set_ylabel(y_label, color="#FFFFFF")
        ax.set_title(f"Physics Plot: y = {expr_str}", color="#FFFFFF", pad=10)
        ax.tick_params(colors="#CCCCCC")
        for spine in ax.spines.values():
            spine.set_color("#333333")
        ax.legend(facecolor="#0D0D0D", edgecolor="#333333", labelcolor="#FFFFFF")
        fig.tight_layout()
        return fig, None
    except Exception as e:
        return None, f"Could not plot function: {e}"


def plot_uneb_practical(x_raw: str, y_raw: str, x_label: str = "X", y_label: str = "Y"):
    try:
        xs = np.array([float(v.strip()) for v in x_raw.split(",") if v.strip()])
        ys = np.array([float(v.strip()) for v in y_raw.split(",") if v.strip()])
        if len(xs) != len(ys) or len(xs) < 2:
            return None, "", "Provide at least 2 matching comma-separated X and Y readings."

        m, c = np.polyfit(xs, ys, 1)
        y_pred = m * xs + c
        ss_res = np.sum((ys - y_pred) ** 2)
        ss_tot = np.sum((ys - np.mean(ys)) ** 2)
        r2 = 1.0 - (ss_res / ss_tot) if ss_tot != 0 else 1.0

        plt.style.use("dark_background")
        fig, ax = plt.subplots(figsize=(6.5, 4), facecolor="#000000")
        ax.set_facecolor("#000000")
        ax.scatter(xs, ys, color="#FFFFFF", s=55, zorder=4, label="Lab Readings")
        x_line = np.linspace(xs.min(), xs.max(), 200)
        ax.plot(
            x_line,
            m * x_line + c,
            color="#00E5FF",
            linewidth=2.2,
            label=f"Best Fit: y = {m:.4g}x + {c:.4g}",
        )
        ax.grid(True, color="#1F1F1F", linestyle=":", linewidth=0.8)
        ax.set_xlabel(x_label, color="#FFFFFF")
        ax.set_ylabel(y_label, color="#FFFFFF")
        ax.set_title("UNEB Practical Line of Best Fit", color="#FFFFFF", pad=10)
        ax.tick_params(colors="#CCCCCC")
        for spine in ax.spines.values():
            spine.set_color("#333333")
        ax.legend(facecolor="#0D0D0D", edgecolor="#333333", labelcolor="#FFFFFF")
        fig.tight_layout()

        stats = f"Slope (m) = {m:.5g} | Y-Intercept (c) = {c:.5g} | R² = {r2:.5f}"
        return fig, stats, None
    except Exception as e:
        return None, "", f"Practical plot error: {e}"


COURSES = {
    "PHY 1101: Classical Mechanics & Properties of Matter": "Kinematics, Newton's laws, rotational dynamics, gravitation, elasticity, fluid mechanics.",
    "PHY 1201: Electricity, Magnetism & Optics": "Gauss's law, DC/AC circuits, magnetic fields, Faraday's law, interference & diffraction.",
    "PHY 2101: Thermal & Statistical Physics": "Laws of thermodynamics, Carnot cycles, entropy, Maxwell-Boltzmann, Fermi-Dirac & Bose-Einstein stats.",
    "PHY 2201: Waves, Vibrations & Modern Physics": "SHM, coupled oscillators, wave equation, special relativity, photoelectric effect, Bohr atom.",
    "PHY 3101: Quantum Mechanics": "Schrödinger equation, potential wells, harmonic oscillator, angular momentum, perturbation theory.",
    "PHY 3102: Solid State Physics": "Crystal lattices, Bragg diffraction, free electron theory, band theory, semiconductors & superconductivity.",
    "PHY 3201: Electrodynamics & Nuclear Physics": "Maxwell's equations in vacuum/matter, EM waves, waveguides, radioactive decay, nuclear reactions.",
}

TEXTBOOKS = {
    "O-Level (UCE Physics 535)": [
        "Nelkon & Parker — *Ordinary Level Physics*",
        "Abbott — *Physics (5th Edition)*",
        "UNEB New Lower Secondary CBC Physics Learner's Books 1–4",
    ],
    "A-Level (UACE Physics P510)": [
        "Nelkon & Parker — *Advanced Level Physics*",
        "Muncaster — *A-Level Physics*",
        "Tom Duncan — *Advanced Physics*",
    ],
    "University (BSc Physics)": [
        "Halliday, Resnick & Walker — *Fundamentals of Physics*",
        "David J. Griffiths — *Introduction to Electrodynamics* & *Introduction to Quantum Mechanics*",
        "Charles Kittel — *Introduction to Solid State Physics*",
        "Daniel V. Schroeder — *An Introduction to Thermal Physics*",
    ],
}

LEVEL_NOTES = {
    "O-Level": (
        "# O-Level Physics (UCE 535) Quick Revision\n\n"
        "## 1. Mechanics\n"
        "- **Equations of Motion:** $v = u + at$, $s = ut + \\frac{1}{2}at^2$, $v^2 = u^2 + 2as$\n"
        "- **Newton's 2nd Law:** $F = ma$\n"
        "- **Pressure in Liquids:** $P = \\rho g h$\n\n"
        "## 2. Electricity\n"
        "- **Ohm's Law:** $V = IR$\n"
        "- **Electrical Power:** $P = IV = I^2R = \\frac{V^2}{R}$\n"
    ),
    "A-Level": (
        "# A-Level Physics (UACE P510) Core Formulas\n\n"
        "## 1. Simple Harmonic Motion & Circular Motion\n"
        "- **Defining Equation:** $a = -\\omega^2 x$\n"
        "- **Simple Pendulum:** $T = 2\\pi\\sqrt{\\frac{L}{g}}$\n"
        "- **Centripetal Force:** $F = \\frac{mv^2}{r} = m\\omega^2 r$\n\n"
        "## 2. Fields & Modern Physics\n"
        "- **Gravitational Potential:** $V_g = -\\frac{GM}{r}$\n"
        "- **Photoelectric Equation:** $hf = \\Phi + \\frac{1}{2}mv_{\\max}^2$\n"
    ),
    "University": (
        "# University BSc Physics Reference Sheet\n\n"
        "## 1. Maxwell's Equations (Differential Form)\n"
        "$$\\nabla \\cdot \\mathbf{E} = \\frac{\\rho}{\\varepsilon_0}, \\quad \\nabla \\cdot \\mathbf{B} = 0$$\n"
        "$$\\nabla \\times \\mathbf{E} = -\\frac{\\partial \\mathbf{B}}{\\partial t}, \\quad \\nabla \\times \\mathbf{B} = \\mu_0 \\mathbf{J} + \\mu_0 \\varepsilon_0 \\frac{\\partial \\mathbf{E}}{\\partial t}$$\n\n"
        "## 2. Quantum & Solid State\n"
        "- **Time-Independent Schrödinger Equation:** $-\\frac{\\hbar^2}{2m}\\nabla^2\\psi + V\\psi = E\\psi$\n"
        "- **London Penetration Depth:** $\\lambda_L = \\sqrt{\\frac{m}{\\mu_0 n_s e^2}}$\n"
    ),
}

UNEB_CBC_PAPERS = {
    "UCE 535/1 (Theory — Scenario & Competency Items)": (
        "Assesses real-world problem solving across Mechanics, Heat, Light, Waves, Electricity & Modern Physics. "
        "Use RACE: Reason (physics principle), Application (link to scenario), Calculation (with SI units), Evaluation (safety/recommendation)."
    ),
    "UCE 535/2 & 535/3 (Practical & Experimental Physics)": (
        "Focuses on apparatus setup, recording tables to consistent decimal places, plotting line of best fit, "
        "calculating slope $m = \\frac{\\Delta y}{\\Delta x}$, and stating precautions."
    ),
    "UACE P510/1 & P510/2 (Principal Physics Papers 1 & 2)": (
        "P510/1 covers Mechanics, Heat & Modern Physics; P510/2 covers Geometrical/Physical Optics, Waves, Electricity & Magnetism."
    ),
    "UACE P510/3 (Advanced Practical Physics)": (
        "3-hour lab paper requiring raw data tabulation, error/slope analysis, and physical constant determination (e.g., $g$, $e$, $k$, refractive index $n$)."
    ),
}
def run_groq_tutor(client, level: str, course: str, history_msgs: list, prompt_text: str, image_b64: str = None) -> str:
    if not client:
        return "⚠️ `GROQ_API_KEY` is missing in Streamlit Secrets."
    system_msg = (
        f"You are Physics Room AI, an expert physics tutor for {level} (Focus: {course}). "
        "Give step-by-step derivations, state SI units, and format ALL math in KaTeX "
        "using single-dollar inline math and double-dollar display equations. "
        "For Ugandan UNEB CBC scenarios, structure answers using RACE (Reason, Application, Calculation, Evaluation)."
    )
    try:
        if image_b64:
            res = client.chat.completions.create(
                model="qwen/qwen3.8-27b",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"{system_msg}\n\n{prompt_text}"},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                        ],
                    }
                ],
                temperature=0.3,
                max_tokens=2048,
            )
        else:
            msgs = [{"role": "system", "content": system_msg}]
            for m in history_msgs[-6:]:
                msgs.append({"role": m["role"], "content": m["content"]})
            msgs.append({"role": "user", "content": prompt_text})
            res = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=msgs,
                temperature=0.3,
                max_tokens=2048,
            )
        return to_katex(res.choices[0].message.content or "")
    except Exception as e:
        return f"⚠️ AI Error: `{e}`"

def build_cbc_scenario(client, level: str, topic: str) -> str:
    if not client:
        return "⚠️ `GROQ_API_KEY` is missing in Streamlit Secrets."
    prompt = (
        f"Create ONE Ugandan UNEB CBC physics scenario item for {level} on '{topic}' "
        "set in a realistic Ugandan community context with numbers and a clear Task. "
        "Format ALL numbers, units, and formulas in valid KaTeX with single backslashes and curly braces for units. "
        "Do NOT include the solution yet."
    )
    try:
        res = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=900,
        )
        return to_katex(res.choices[0].message.content or "")
    except Exception as e:
        return f"⚠️ Scenario Error: `{e}`"

def grade_cbc_response(client, level: str, scenario: str, student_answer: str) -> str:
    if not client:
        return "⚠️ `GROQ_API_KEY` is missing in Streamlit Secrets."
    prompt = (
        f"Grade this {level} UNEB CBC physics scenario response out of 10 marks using RACE "
        "(Reason 2m, Application 2m, Calculation 4m, Evaluation 2m). "
        "Format all equations and units in valid KaTeX.\n\n"
        f"SCENARIO:\n{scenario}\n\nSTUDENT RESPONSE:\n{student_answer}"
    )
    try:
        res = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=1800,
        )
        return to_katex(res.choices[0].message.content or "")
    except Exception as e:
        return f"⚠️ Grading Error: `{e}`"
