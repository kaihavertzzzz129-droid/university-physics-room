import base64, io, sqlite3, time, uuid
import streamlit as st
from groq import Groq
from PIL import Image
import sympy as sp

st.set_page_config(page_title="Physics Room | Study Hub", page_icon="⚛️", layout="wide", initial_sidebar_state="collapsed")

conn = sqlite3.connect("physics_room-v2.db", check_same_thread=False)
conn.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT DEFAULT 'user', sender TEXT DEFAULT 'Student', country TEXT DEFAULT '', avatar TEXT DEFAULT '', level TEXT DEFAULT 'A-Level', content TEXT NOT NULL)")
cols = [r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()]
for c, d in [("role", "TEXT DEFAULT 'user'"), ("sender", "TEXT DEFAULT 'Student'"), ("country", "TEXT DEFAULT ''"), ("avatar", "TEXT DEFAULT ''"), ("level", "TEXT DEFAULT 'A-Level'")]:
    if c not in cols:
        conn.execute(f"ALTER TABLE messages ADD COLUMN {c} {d}")
conn.commit()

try:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
except Exception:
    client = None

def to_katex(text: str) -> str:
    return text.replace("\\[", "$$").replace("\\]", "$$").replace("\\(", "$").replace("\\)", "$")

def compress_avatar(f):
    img = Image.open(f).convert("RGB").resize((96, 96))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("utf-8")

for k, v in [("sid", str(uuid.uuid4())), ("tool", "AI Tutor"), ("name", ""), ("country", ""), ("avatar", ""), ("last_post", 0.0), ("private_ai_history", []), ("notes_cache", {})]:
    st.session_state.setdefault(k, v)

COURSES = {
    "O-Level": ["Measurement & Units", "Mechanics & Motion", "Heat & Thermal Physics", "Waves, Light & Sound", "Electricity & Magnetism", "Modern & Nuclear Physics"],
    "A-Level": ["Physical Quantities & Kinematics", "Dynamics, Circular Motion & Gravitation", "Oscillations & Waves", "Electric & Magnetic Fields", "Electromagnetic Induction & AC", "Quantum & Nuclear Physics"],
    "University (Undergraduate)": [
        "Y1: Classical Mechanics & Properties of Matter", "Y1: Vibrations, Waves & Geometrical Optics", "Y1: Electricity & Magnetism", "Y1: Thermal Physics & Kinetic Theory", "Y1: Mathematical Methods for Physics I", "Y1: Experimental Physics & Error Analysis",
        "Y2: Electrodynamics (Maxwell's Equations)", "Y2: Quantum Mechanics I", "Y2: Thermodynamics & Statistical Mechanics", "Y2: Electronics & Semiconductor Devices", "Y2: Mathematical Methods for Physics II", "Y2: Atomic & Molecular Physics",
        "Y3: Quantum Mechanics II", "Y3: Solid State Physics I (Crystal & Free Electron Theory)", "Y3: Solid State Physics II (Band Theory & Superconductivity)", "Y3: Nuclear & Particle Physics", "Y3: Classical & Lagrangian Mechanics", "Y3: Physical Optics, Lasers & Photonics", "Y3: Geophysics, Atmospheric & Space Physics", "Y3: Computational & Numerical Physics"
    ]
}
KATEX_RULE = "Format ALL math equations strictly in KaTeX using $...$ for inline and $$...$$ for block equations. Never use \\[ or \\(."

with st.expander("👤 Learner Profile (Name, Country & Avatar)", expanded=False):
    p1, p2, p3 = st.columns([1.2, 1.2, 1.5])
    st.session_state.name = p1.text_input("Display Name", value=st.session_state.name, placeholder="e.g., Kato", max_chars=25)
    st.session_state.country = p2.text_input("Country / School", value=st.session_state.country, placeholder="e.g., Uganda", max_chars=25)
    pic = p3.file_uploader("Profile Photo", type=["png", "jpg", "jpeg"])
    if pic is not None:
        st.session_state.avatar = compress_avatar(pic)
        st.success("Avatar updated!")

hub_col, chat_col = st.columns([1.85, 1.0], gap="medium")

with hub_col:
    st.markdown("### ⚛️ STUDY HUB")
    st.caption("Private Study Workspace • O-Level • A-Level • University")
    r1_1, r1_2, r1_3 = st.columns(3)
    if r1_1.button("🤖 1. AI Tutor", use_container_width=True): st.session_state.tool = "AI Tutor"
    if r1_2.button("📝 2. Practice Quiz", use_container_width=True): st.session_state.tool = "Practice Quiz"
    if r1_3.button("🧮 3. SymPy Calc", use_container_width=True): st.session_state.tool = "Calculator"
    r2_1, r2_2, r2_3 = st.columns(3)
    if r2_1.button("📐 4. Formula Sheet", use_container_width=True): st.session_state.tool = "Formulas"
    if r2_2.button("🧪 5. Exam Solver", use_container_width=True): st.session_state.tool = "Exam"
    if r2_3.button("📚 6. Textbook Notes", use_container_width=True): st.session_state.tool = "Notes"

    with st.container(border=True):
        if st.session_state.tool == "AI Tutor":
            st.subheader("🤖 Private Step-by-Step AI Physics Tutor")
            st.caption("🔒 Private to your device only — never visible to other learners.")
            lvl = st.selectbox("Syllabus", ["O-Level", "A-Level", "University (Undergraduate)"])
            q = st.text_area("Ask your private physics question:", placeholder="e.g., Derive the London penetration depth...", height=95)
            c_solve, c_clr = st.columns([3, 1])
            if c_solve.button("Solve with KaTeX ✨", use_container_width=True) and q.strip():
                if not client:
                    st.error("Missing GROQ_API_KEY in Streamlit Secrets.")
                else:
                    with st.spinner("Solving privately..."):
                        r = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "system", "content": f"Expert {lvl} physics tutor. {KATEX_RULE}"}, {"role": "user", "content": q}])
                        st.session_state.private_ai_history.insert(0, (lvl, q.strip(), to_katex(r.choices[0].message.content)))
            if c_clr.button("Clear", use_container_width=True):
                st.session_state.private_ai_history = []
                st.rerun()
            for item_lvl, item_q, item_a in st.session_state.private_ai_history[:5]:
                with st.expander(f"🔒 [{item_lvl}] {item_q[:55]}", expanded=True):
                    st.markdown(item_a)

        elif st.session_state.tool == "Practice Quiz":
            st.subheader("📝 Private Auto-Graded Physics Quiz")
            ql = st.selectbox("Level", ["O-Level", "A-Level", "University (Undergraduate)"], key="ql")
            qt = st.selectbox("Course / Topic", COURSES[ql], key="qt")
            if st.button("New Question 🎯", use_container_width=True) and client:
                with st.spinner("Generating..."):
                    prompt = f"Create 1 MCQ for {ql} physics on {qt}. {KATEX_RULE} Format strictly:\nQUESTION: ...\nA) ...\nB) ...\nC) ...\nD) ...\nANSWER: <A/B/C/D>\nEXPLANATION: ..."
                    st.session_state.quiz = to_katex(client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}]).choices[0].message.content)
            if "quiz" in st.session_state:
                parts = st.session_state.quiz.split("ANSWER:")
                st.markdown(parts[0])
                ans = st.radio("Your Choice:", ["A", "B", "C", "D"], horizontal=True)
                if st.button("Check Answer ✅") and len(parts) > 1 and parts[1].strip():
                    ans_text = parts[1].strip()
                    correct = ans_text[0].upper()
                    st.success(f"Correct! ({correct})") if ans == correct else st.error(f"Incorrect. Answer is {correct}.")
                    st.info("ANSWER: " + ans_text)

        elif st.session_state.tool == "Calculator":
            st.subheader("🧮 Symbolic Physics Calculator (KaTeX Output)")
            expr = st.text_input("Expression", value="integrate(9.8 * t, t)")
            if st.button("Compute ⚡", use_container_width=True):
                try:
                    t, x, y, z, v, a, m, g = sp.symbols("t x y z v a m g")
                    syms = {"t": t, "x": x, "y": y, "z": z, "v": v, "a": a, "m": m, "g": g, "integrate": sp.integrate, "diff": sp.diff, "solve": sp.solve, "simplify": sp.simplify, "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "sqrt": sp.sqrt, "pi": sp.pi}
                    st.latex(sp.latex(sp.sympify(expr, locals=syms)))
                except Exception as e:
                    st.error(f"Invalid expression: {e}")

        elif st.session_state.tool == "Formulas":
            st.subheader("📐 Core Physics Constants & Equations")
            st.latex(r"g = 9.81\,\text{m s}^{-2},\quad c = 3.00 \times 10^8\,\text{m s}^{-1},\quad h = 6.63 \times 10^{-34}\,\text{J s},\quad k_B = 1.38 \times 10^{-23}\,\text{J K}^{-1}")
            st.latex(r"\nabla \cdot \mathbf{E} = \frac{\rho}{\varepsilon_0} \quad | \quad \nabla \times \mathbf{B} = \mu_0\mathbf{J} + \mu_0\varepsilon_0\frac{\partial \mathbf{E}}{\partial t} \quad | \quad i\hbar\frac{\partial \Psi}{\partial t} = \hat{H}\Psi")

        elif st.session_state.tool == "Exam":
            st.subheader("🧪 Structured University & High School Exam Solver")
            elvl = st.selectbox("Exam Level", ["O-Level", "A-Level", "University (Undergraduate)"], key="elvl")
            eq = st.text_area("Paste a structured exam question:", placeholder="e.g., Derive the Meissner-Ochsenfeld effect from the London equations...", height=95)
            if st.button("Generate Marking Guide 📋", use_container_width=True) and eq.strip() and client:
                with st.spinner("Preparing marking guide..."):
                    r = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "system", "content": f"Provide a rigorous {elvl} physics exam marking scheme with definitions, step-by-step derivations, and mark allocations. {KATEX_RULE}"}, {"role": "user", "content": eq}])
                    st.markdown(to_katex(r.choices[0].message.content))

        elif st.session_state.tool == "Notes":
            st.subheader("📚 Textbook-Derived Course Notes & Reading Resources")
            n_lvl = st.selectbox("Academic Level", ["O-Level", "A-Level", "University (Undergraduate)"], key="nlvl")
