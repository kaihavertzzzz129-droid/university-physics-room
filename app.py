import os
import sqlite3
import streamlit as st
from groq import Groq
from pypdf import PdfReader
import sympy as sp

# ---------------------------------------------------------
# 1. PAGE CONFIG & PURE-BLACK STYLING
# ---------------------------------------------------------
st.set_page_config(
    page_title="Physics Study Room",
    page_icon="⚛️",
    layout="wide"
)

st.markdown("""
    <style>
    .stApp {
        background-color: #000000;
        color: #FFFFFF;
    }
    [data-testid="stSidebar"] {
        background-color: #0A0A0A;
        border-right: 1px solid #222222;
    }
    h1, h2, h3, h4, h5, h6, p, label, span, div {
        color: #FFFFFF !important;
    }
    .stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {
        background-color: #111111 !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
    }
    .stButton > button {
        background-color: #1A1A1A;
        color: #FFFFFF;
        border: 1px solid #444444;
        border-radius: 6px;
    }
    .stButton > button:hover {
        background-color: #333333;
        border-color: #FFFFFF;
    }
    </style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# 2. DATABASE SETUP (SQLite for Chat History)
# ---------------------------------------------------------
def init_db():
    conn = sqlite3.connect("physics_room.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT,
            topic TEXT,
            question TEXT,
            answer TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_chat(level, topic, question, answer):
    conn = sqlite3.connect("physics_room.db")
    c = conn.cursor()
    c.execute(
        "INSERT INTO chat_history (level, topic, question, answer) VALUES (?, ?, ?, ?)",
        (level, topic, question, answer)
    )
    conn.commit()
    conn.close()

init_db()

# ---------------------------------------------------------
# 3. GROQ API SETUP
# ---------------------------------------------------------
api_key = st.secrets.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))

def ask_groq(prompt, system_prompt):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY`. Add it in Streamlit App Settings → Secrets."
    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"⚠️ API Error: {str(e)}"

# ---------------------------------------------------------
# 4. SYLLABUS DATA (O-Level, A-Level, University)
# ---------------------------------------------------------
SYLLABI = {
    "High School - O-Level": [
        "Mechanics & Motion",
        "Work, Energy & Power",
        "Heat & Thermodynamics",
        "Waves, Sound & Light",
        "Electricity & Magnetism",
        "Modern Physics & Radioactivity"
    ],
    "High School - A-Level": [
        "Kinematics & Dynamics",
        "Circular Motion & Gravitation",
        "Simple Harmonic Motion & Waves",
        "Optics & Electromagnetic Spectrum",
        "Thermal Physics & Kinetic Theory",
        "Electric Fields, Capacitance & Current",
        "Magnetic Fields & Electromagnetic Induction",
        "Quantum & Nuclear Physics"
    ],
    "University Physics": [
        "Classical Mechanics (Lagrangian & Hamiltonian)",
        "Electromagnetism (Maxwell's Equations)",
        "Quantum Mechanics (Schrödinger & Operators)",
        "Statistical Mechanics & Thermodynamics",
        "Solid State Physics & Superconductivity",
        "Optics, Relativity & Mathematical Physics"
    ]
}

# ---------------------------------------------------------
# 5. SIDEBAR CONTROLS
# ---------------------------------------------------------
with st.sidebar:
    st.title("⚛️ Physics Study Room")
    level = st.selectbox("Select Study Level:", list(SYLLABI.keys()))
    topic = st.selectbox("Select Topic:", SYLLABI[level])
    mode = st.radio("Choose Mode:", ["💬 Study Chat", "📝 Practice Test", "🧮 SymPy Equation Solver"])

    st.markdown("---")
    uploaded_pdf = st.file_uploader("Upload Lecture Notes (PDF)", type=["pdf"])
    pdf_context = ""
    if uploaded_pdf is not None:
        reader = PdfReader(uploaded_pdf)
        extracted = []
        for page in reader.pages[:10]:
            text = page.extract_text()
            if text:
                extracted.append(text)
        pdf_context = "\n".join(extracted)[:6000]
        st.success("PDF loaded into study context!")

# ---------------------------------------------------------
# 6. MAIN HEADER
# ---------------------------------------------------------
st.title(f"⚛️ {level}")
st.caption(f"Current Focus: **{topic}**")
st.markdown("---")

# ---------------------------------------------------------
# 7. MODE 1: STUDY CHAT
# ---------------------------------------------------------
if mode == "💬 Study Chat":
    st.subheader("Ask a Physics Question")
    user_query = st.text_area(
        "Enter your derivation, concept question, or numerical problem:",
        height=120,
        placeholder="e.g., Derive the time-independent Schrödinger equation for a 3D box..."
    )

    if st.button("Solve & Explain"):
        if not user_query.strip():
            st.warning("Please type a physics question first.")
        else:
            with st.spinner("Working through the physics..."):
                sys_prompt = (
                    f"You are an expert Physics tutor teaching {level}, specializing in {topic}. "
                    "Provide clear, step-by-step derivations, clear physical intuition, and proper LaTeX math formatting ($...$ and $$...$$)."
                )
                full_prompt = user_query
                if pdf_context:
                    full_prompt += f"\n\nUse these uploaded notes if relevant:\n{pdf_context}"

                answer = ask_groq(full_prompt, sys_prompt)
                st.markdown("### Solution")
                st.markdown(answer)
                save_chat(level, topic, user_query, answer)

# ---------------------------------------------------------
# 8. MODE 2: AUTO-GRADED PRACTICE TEST
# ---------------------------------------------------------
elif mode == "📝 Practice Test":
    st.subheader(f"Practice Test: {topic}")

    if "test_questions" not in st.session_state:
        st.session_state.test_questions = ""

    if st.button("Generate 5 Practice Questions"):
        with st.spinner("Generating exam-style questions..."):
            sys_prompt = f"You are a Physics examiner for {level}."
            q_prompt = (
                f"Generate 5 clear exam-style practice questions on {topic} ({level}). "
                "Include a mix of conceptual and calculation problems. Do NOT show the answers yet."
            )
            st.session_state.test_questions = ask_groq(q_prompt, sys_prompt)

    if st.session_state.test_questions:
        st.markdown("### Questions")
        st.markdown(st.session_state.test_questions)

        student_answers = st.text_area("Write your answers below for grading:", height=150)
        if st.button("Grade My Answers"):
            if not student_answers.strip():
                st.warning("Write your answers in the box first.")
            else:
                with st.spinner("Grading your work..."):
                    grade_prompt = (
                        f"Questions:\n{st.session_state.test_questions}\n\n"
                        f"Student Answers:\n{student_answers}\n\n"
                        "Grade each answer, give a score out of 5, and provide full step-by-step solutions."
                    )
                    feedback = ask_groq(grade_prompt, f"You are a supportive {level} Physics examiner.")
                    st.markdown("### Grading & Full Solutions")
                    st.markdown(feedback)

# ---------------------------------------------------------
# 9. MODE 3: SYMPY SYMBOLIC MATH HELPER
# ---------------------------------------------------------
elif mode == "🧮 SymPy Equation Solver":
    st.subheader("Quick Algebraic & Calculus Check (SymPy)")
    expr_input = st.text_input("Enter an expression in terms of x (e.g., x**3 + 2*x**2 - 5):", value="x**2 - 4")
    action = st.selectbox("Operation:", ["Differentiate (d/dx)", "Integrate (∫ dx)", "Solve (= 0)", "Simplify"])

    if st.button("Compute"):
        try:
            x = sp.Symbol("x")
            expr = sp.sympify(expr_input)
            if action == "Differentiate (d/dx)":
                res = sp.diff(expr, x)
            elif action == "Integrate (∫ dx)":
                res = sp.integrate(expr, x)
            elif action == "Solve (= 0)":
                res = sp.solve(expr, x)
            else:
                res = sp.simplify(expr)
            st.latex(sp.latex(res))
        except Exception as e:
            st.error(f"Invalid math syntax: {e}")
