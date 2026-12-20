import os
import sqlite3
from datetime import datetime
import streamlit as st
from streamlit_autorefresh import st_autorefresh
from groq import Groq
from pypdf import PdfReader
import sympy as sp

st.set_page_config(
    page_title="Physics Study Room (High School & University)",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp { background-color: #0b0f19; color: #e2e8f0; }
    .stChatMessage { border-radius: 12px; border: 1px solid #1e293b; padding: 10px; margin-bottom: 8px; }
    .constant-box {
        background-color: #1e293b;
        padding: 8px 12px;
        border-radius: 8px;
        font-family: monospace;
        font-size: 0.85rem;
        margin-bottom: 6px;
        border-left: 3px solid #6366f1;
    }
    .syllabus-card {
        background-color: #131a2a;
        padding: 10px 12px;
        border-radius: 8px;
        border: 1px solid #1e293b;
        font-size: 0.85rem;
        margin-bottom: 8px;
    }
</style>
""", unsafe_allow_html=True)

st_autorefresh(interval=4000, key="chat_sync")

# --- COMPLETE SYLLABUS CATALOG (HIGH SCHOOL & UNIVERSITY) ---
SYLLABUS_DATA = {
    "High School (O-Level & A-Level)": {
        "#hs-mechanics-properties": {
            "title": "Mechanics & Properties of Matter",
            "topics": "Measurements & Units, Vectors, Linear & Projectile Motion, Newton's Laws, Work/Energy/Power, Circular Motion, Simple Harmonic Motion (SHM), Gravitation, Elasticity (Hooke's Law), Fluid Mechanics & Surface Tension."
        },
        "#hs-heat-thermodynamics": {
            "title": "Heat & Thermal Physics",
            "topics": "Thermometry, Heat Capacity & Latent Heat, Heat Transfer (Conduction, Convection, Radiation), Gas Laws, Kinetic Theory of Gases, First Law of Thermodynamics."
        },
        "#hs-waves-optics": {
            "title": "Waves & Geometrical/Physical Optics",
            "topics": "Wave Properties, Sound & Resonance, Reflection & Refraction, Lenses & Mirrors, Optical Instruments, Interference, Diffraction & Polarization."
        },
        "#hs-electricity-magnetism": {
            "title": "Electricity & Magnetism",
            "topics": "Electrostatics & Capacitors, Current Electricity (Ohm's Law, Kirchhoff's Rules, Potentiometer, Wheatstone Bridge), Magnetic Fields, Electromagnetic Induction, AC Circuits."
        },
        "#hs-modern-nuclear": {
            "title": "Modern & Nuclear Physics",
            "topics": "Cathode Rays & Electrons, Photoelectric Effect, X-Rays, Bohr Atom & Spectra, Radioactivity, Nuclear Fission & Fusion, Basic Electronics (Diodes & Transistors)."
        }
    },
    "University (Undergraduate)": {
        "#uni-classical-mechanics": {
            "title": "Classical & Analytical Mechanics",
            "topics": "Newtonian Dynamics, Central Force Motion, Rigid Body Dynamics, Lagrangian & Hamiltonian Formulations, Calculus of Variations, Small Oscillations, Special Relativity."
        },
        "#uni-electrodynamics": {
            "title": "Electromagnetism & Electrodynamics",
            "topics": "Vector Calculus, Electrostatics (Gauss's Law, Laplace/Poisson Equations), Magnetostatics, Maxwell's Equations, Electromagnetic Waves, Waveguides & Radiation."
        },
        "#uni-quantum-mechanics": {
            "title": "Quantum Mechanics I & II",
            "topics": "Wave-Particle Duality, Schrödinger Equation (1D & 3D Wells, Harmonic Oscillator, Hydrogen Atom), Operators & Commutators, Angular Momentum & Spin, Perturbation Theory, Scattering."
        },
        "#uni-statistical-physics": {
            "title": "Thermodynamics & Statistical Mechanics",
            "topics": "Laws of Thermodynamics, Entropy & Thermodynamic Potentials, Microcanonical/Canonical/Grand Canonical Ensembles, Partition Functions, Maxwell-Boltzmann, Fermi-Dirac & Bose-Einstein Statistics."
        },
        "#uni-solid-state-electronics": {
            "title": "Solid State Physics & Electronics",
            "topics": "Crystal Structures & X-Ray Diffraction, Lattice Vibrations (Phonons), Free Electron & Band Theory of Solids, Semiconductors & PN Junctions, Magnetism & Superconductivity (BCS, Meissner Effect)."
        }
    }
}

# --- SECURE API KEY HANDLING ---
def get_api_key():
    if "GROQ_API_KEY" in st.secrets:
        return st.secrets["GROQ_API_KEY"]
    if os.environ.get("GROQ_API_KEY"):
        return os.environ.get("GROQ_API_KEY")
    return st.session_state.get("user_api_key", "")

# --- DATABASE SETUP ---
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

# --- SYMPY SYMBOLIC ENGINE ---
def verify_sympy_expression(expr_str):
    try:
        x, y, z, t, hbar, m, omega, k, T = sp.symbols('x y z t hbar m omega k T')
        result = sp.sympify(expr_str, locals={
            'integrate': sp.integrate,
            'diff': sp.diff,
            'simplify': sp.simplify,
            'expand': sp.expand,
            'factor': sp.factor,
            'solve': sp.solve,
            'limit': sp.limit,
            'oo': sp.oo
        })
        return True, sp.latex(result)
    except Exception as e:
        return False, str(e)

# --- SIDEBAR ---
with st.sidebar:
    st.title("⚛️ Physics Study Room")
    
    api_key = get_api_key()
    if not api_key:
        st.warning("Admin API key not set in Secrets.")
        st.text_input(
            "Enter Groq API Key",
            type="password",
            key="user_api_key",
            help="Get a free key from https://groq.com"
        )
        api_key = get_api_key()

    student_name = st.text_input("Your Display Name", value="Physics_Student")
    
    # Level & Channel Selector
    level = st.radio(
        "Academic Level",
        list(SYLLABUS_DATA.keys()),
        index=1
    )
    
    available_channels = list(SYLLABUS_DATA[level].keys())
    channel = st.selectbox("Select Course Room", available_channels)
    
    # Show Active Syllabus Topics
    current_syllabus = SYLLABUS_DATA[level][channel]
    with st.expander("📋 Room Syllabus Topics", expanded=True):
        st.markdown(
            f"<div class='syllabus-card'><strong>{current_syllabus['title']}</strong><br><br>{current_syllabus['topics']}</div>",
            unsafe_allow_html=True
        )

    st.divider()
    st.subheader("📚 Extra Lecture / Exam PDFs")
    uploaded_pdfs = st.file_uploader(
        "Upload Notes or Past Papers (PDF)",
        type="pdf",
        accept_multiple_files=True
    )
    
    pdf_context = ""
    if uploaded_pdfs:
        for pdf in uploaded_pdfs:
            reader = PdfReader(pdf)
            text = "".join([page.extract_text() or "" for page in reader.pages[:20]])
            pdf_context += f"\n--- SOURCE: {pdf.name} ---\n{text[:8000]}"
        st.success(f"{len(uploaded_pdfs)} PDF(s) loaded into AI memory")

    st.divider()
    st.subheader("🧮 SymPy Math Verifier")
    sympy_input = st.text_input("Expression (e.g. diff(sin(x**2), x))")
    if sympy_input:
        ok, output = verify_sympy_expression(sympy_input)
        if ok:
            st.latex(output)
            if st.button("Send Verified Math to Room"):
                save_message(
                    channel,
                    f"{student_name} (SymPy)",
                    "assistant",
                    f"**Verified Symbolic Result:** `{sympy_input}`\n$${output}$$"
                )
                st.rerun()
        else:
            st.error(f"Check syntax: {output}")

    st.divider()
    with st.expander("📐 Constants & Scratchpad", expanded=False):
        st.markdown("""
        <div class="constant-box">g = 9.81 m/s² | G = 6.674 × 10⁻¹¹ N·m²/kg²</div>
        <div class="constant-box">ℏ = 1.05457 × 10⁻³⁴ J·s</div>
        <div class="constant-box">c = 2.99792 × 10⁸ m/s</div>
        <div class="constant-box">k_B = 1.38065 × 10⁻²³ J/K</div>
        <div class="constant-box">m_e = 9.10938 × 10⁻³¹ kg</div>
        <div class="constant-box">e = 1.60218 × 10⁻¹⁹ C</div>
        """, unsafe_allow_html=True)
        st.text_area("Derivation Scratchpad", height=130, placeholder="Work out rough steps here...")

# --- MAIN WORKSPACE ---
header_col, action_col = st.columns([4, 1])
with header_col:
    st.header(f"{channel}")
    st.caption(f"**{level}** · {current_syllabus['title']}")
with action_col:
    if st.button("Clear Room"):
        conn.execute("DELETE FROM messages WHERE channel = ?", (channel,))
        conn.commit()
        st.rerun()

history = get_messages(channel)
if not history:
    save_message(
        channel,
        "PhysicsAI",
        "assistant",
        f"Welcome to **{channel}** ({level})!\n\n"
        f"**Covered Syllabus:** {current_syllabus['topics']}\n\n"
        "Ask any concept question, paste a past-paper problem, or mention **@PhysicsAI** for step-by-step guidance."
    )
    history = get_messages(channel)

for sender, role, content, ts in history:
    avatar = "🤖" if role == "assistant" else "🧑‍🎓"
    with st.chat_message(role, avatar=avatar):
        st.markdown(f"**{sender}** · *{ts}*")
        st.markdown(content)

