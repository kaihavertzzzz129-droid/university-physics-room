import os
import json
import sqlite3
from datetime import datetime
import streamlit as st
from streamlit_autorefresh import st_autorefresh
from groq import Groq
from pypdf import PdfReader
import sympy as sp

st.set_page_config(
    page_title="Physics AI Room",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- MINIMALIST PURE-BLACK STYLING (GROK-INSPIRED DARK) ---
st.markdown("""
<style>
    .stApp { background-color: #000000; color: #f3f4f6; }
    header[data-testid="stHeader"] { background-color: rgba(0,0,0,0.85); }
    .stChatMessage {
        background-color: #111318;
        border: 1px solid #222630;
        border-radius: 18px;
        padding: 12px 16px;
        margin-bottom: 10px;
        color: #f3f4f6;
    }
    .hero-emblem {
        text-align: center;
        padding: 50px 10px 30px 10px;
    }
    .hero-circle {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 76px;
        height: 76px;
        border-radius: 50%;
        background-color: #111318;
        border: 1px solid #262a34;
        font-size: 38px;
        margin-bottom: 14px;
    }
    .hero-title {
        font-size: 1.45rem;
        font-weight: 600;
        color: #ffffff;
        margin-bottom: 4px;
    }
    .hero-sub {
        font-size: 0.9rem;
        color: #9ca3af;
    }
    .constant-box {
        background-color: #111318;
        padding: 8px 12px;
        border-radius: 10px;
        font-family: monospace;
        font-size: 0.85rem;
        margin-bottom: 6px;
        border: 1px solid #262a34;
        color: #e5e7eb;
    }
    .stButton > button {
        border-radius: 999px;
        border: 1px solid #2a2f3a;
        background-color: #111318;
        color: #ffffff;
        font-weight: 500;
    }
</style>
""", unsafe_allow_html=True)

st_autorefresh(interval=5000, key="chat_sync")

# --- SYLLABUS CATALOG ---
SYLLABUS_DATA = {
    "High School (O-Level & A-Level)": {
        "#hs-mechanics": {
            "title": "Mechanics & Properties of Matter",
            "topics": "Measurements & Units, Vectors, Linear & Projectile Motion, Newton's Laws, Work/Energy/Power, Circular Motion, Simple Harmonic Motion (SHM), Gravitation, Elasticity, Fluid Mechanics."
        },
        "#hs-heat": {
            "title": "Heat & Thermal Physics",
            "topics": "Thermometry, Heat Capacity & Latent Heat, Conduction/Convection/Radiation, Gas Laws, Kinetic Theory of Gases, First Law of Thermodynamics."
        },
        "#hs-waves-optics": {
            "title": "Waves & Optics",
            "topics": "Wave Properties, Sound & Resonance, Reflection & Refraction, Lenses & Mirrors, Optical Instruments, Interference, Diffraction & Polarization."
        },
        "#hs-electricity": {
            "title": "Electricity & Magnetism",
            "topics": "Electrostatics & Capacitors, Current Electricity (Ohm's Law, Kirchhoff's Rules, Potentiometer, Wheatstone Bridge), Magnetic Fields, Electromagnetic Induction, AC Circuits."
        },
        "#hs-modern": {
            "title": "Modern & Nuclear Physics",
            "topics": "Cathode Rays & Electrons, Photoelectric Effect, X-Rays, Bohr Atom & Spectra, Radioactivity, Nuclear Fission & Fusion, Basic Electronics."
        }
    },
    "University (Undergraduate)": {
        "#uni-classical": {
            "title": "Classical & Analytical Mechanics",
            "topics": "Newtonian Dynamics, Central Force Motion, Rigid Body Dynamics, Lagrangian & Hamiltonian Formulations, Calculus of Variations, Small Oscillations, Special Relativity."
        },
        "#uni-electrodynamics": {
            "title": "Electromagnetism & Electrodynamics",
            "topics": "Vector Calculus, Electrostatics (Gauss, Laplace/Poisson), Magnetostatics, Maxwell's Equations, Electromagnetic Waves, Waveguides & Radiation."
        },
        "#uni-quantum": {
            "title": "Quantum Mechanics I & II",
            "topics": "Wave-Particle Duality, Schrödinger Equation (1D/3D Wells, Harmonic Oscillator, Hydrogen Atom), Operators & Commutators, Angular Momentum & Spin, Perturbation Theory."
        },
        "#uni-statistical": {
            "title": "Thermodynamics & Statistical Mechanics",
            "topics": "Laws of Thermodynamics, Entropy & Potentials, Microcanonical/Canonical/Grand Canonical Ensembles, Partition Functions, Maxwell-Boltzmann, Fermi-Dirac & Bose-Einstein Statistics."
        },
        "#uni-solid-state": {
            "title": "Solid State Physics & Electronics",
            "topics": "Crystal Structures & X-Ray Diffraction, Phonons, Free Electron & Band Theory, Semiconductors & PN Junctions, Magnetism & Superconductivity."
        }
    }
}

# --- SECURE API KEY ---
def get_api_key():
    if "GROQ_API_KEY" in st.secrets:
        return st.secrets["GROQ_API_KEY"]
    if os.environ.get("GROQ_API_KEY"):
        return os.environ.get("GROQ_API_KEY")
    return st.session_state.get("user_api_key", "")

# --- DATABASE ---
@st.cache_resource
def get_connection():
    conn = sqlite3.connect("physics_room.db", check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel TEXT,
            sender TEXT,
            role TEXT,
            content TEXT,
            timestamp TEXT
        )
    """)
    conn.commit()
    return conn

conn = get_connection()

def save_message(channel, sender, role, content):
    ts = datetime.now().strftime("%H:%M")
    conn.execute(
        "INSERT INTO messages (channel, sender, role, content, timestamp) VALUES (?, ?, ?, ?, ?)",
        (channel, sender, role, content, ts)
    )
    conn.commit()

def get_messages(channel):
    cur = conn.cursor()
    cur.execute(
        "SELECT sender, role, content, timestamp FROM messages WHERE channel = ? ORDER BY id ASC",
        (channel,)
    )
    return cur.fetchall()

# --- SYMPY ENGINE ---
def verify_sympy_expression(expr_str):
    try:
        x, y, z, t, hbar, m, omega, k, T = sp.symbols('x y z t hbar m omega k T')
        result = sp.sympify(expr_str, locals={
            'integrate': sp.integrate, 'diff': sp.diff,
            'simplify': sp.simplify, 'expand': sp.expand,
            'factor': sp.factor, 'solve': sp.solve,
            'limit': sp.limit, 'oo': sp.oo
        })
        return True, sp.latex(result)
    except Exception as e:
        return False, str(e)

# --- AUTO-GRADED QUIZ GENERATOR ---
def generate_quiz_questions(api_key, level, room_title, topics, num_q=5):
    client = Groq(api_key=api_key)
    prompt = f"""
    Generate {num_q} multiple-choice physics test questions for {level} on '{room_title}' ({topics}).
    Return ONLY a valid JSON array with no extra text or markdown fences.
    Each object in the array must have these exact keys:
    - "question": string (use standard Unicode symbols like ², √, π, Δ, θ, ħ or plain text)
    - "options": array of 4 strings (e.g. ["A) ...", "B) ...", "C) ...", "D) ..."])
    - "answer": string (must match one of the 4 strings in "options" character-for-character)
    - "explanation": string (brief step-by-step explanation of why the answer is correct)
    """
    completion = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": "You are a physics exam generator that outputs strictly valid JSON arrays."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )
    raw = completion.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())

# --- SIDEBAR (OPEN VIA TOP-LEFT MENU ICON) ---
with st.sidebar:
    st.subheader("⚛️ Study Controls")
    api_key = get_api_key()
    if not api_key:
        st.text_input("Groq API Key", type="password", key="user_api_key")
        api_key = get_api_key()

    student_name = st.text_input("Display Name", value="Student")
    level = st.radio("Academic Level", list(SYLLABUS_DATA.keys()), index=0)
    channel = st.selectbox("Course Room", list(SYLLABUS_DATA[level].keys()))
    current_syllabus = SYLLABUS_DATA[level][channel]

    st.caption(f"**Syllabus:** {current_syllabus['topics']}")
    st.divider()

    st.subheader("📚 Upload Notes / Past Papers")
    uploaded_pdfs = st.file_uploader("PDF Files", type="pdf", accept_multiple_files=True)
    pdf_context = ""
    if uploaded_pdfs:
        for pdf in uploaded_pdfs:
            reader = PdfReader(pdf)
            text = "".join([page.extract_text() or "" for page in reader.pages[:20]])
            pdf_context += f"\n--- SOURCE: {pdf.name} ---\n{text[:8000]}"
        st.success(f"{len(uploaded_pdfs)} PDF(s) active")

    st.divider()
    st.subheader("🧮 SymPy Math Check")
    sympy_input = st.text_input("e.g. integrate(x**2, x)")
    if sympy_input:
        ok, output = verify_sympy_expression(sympy_input)
        if ok:
            st.latex(output)
            if st.button("Post Math to Chat"):
                save_message(channel, f"{student_name} (SymPy)", "assistant", f"`{sympy_input}`\n$${output}$$")
                st.rerun()
        else:
            st.error(output)

    with st.expander("📐 Constants"):
        st.markdown("""
        <div class="constant-box">g = 9.81 m/s² | G = 6.674×10⁻¹¹</div>
        <div class="constant-box">ℏ = 1.055×10⁻³⁴ J·s | c = 3.0×10⁸ m/s</div>
        <div class="constant-box">k_B = 1.38×10⁻²³ J/K | e = 1.60×10⁻¹⁹ C</div>
        """, unsafe_allow_html=True)

# --- TOP BAR (MINIMALIST PILL CONTROLS) ---
top_left, top_right = st.columns([3, 1])
with top_left:
    mode = st.segmented_control(
        "Mode",
        ["💬 Study Chat", "📝 Practice Test"],
        default="💬 Study Chat",
        label_visibility="collapsed"
    )
with top_right:
    if mode == "💬 Study Chat":
    # Everything inside here must be indented by 4 spaces
    st.subheader("Ask a Physics Question")
    user_query = st.text_input("Enter your question:")
