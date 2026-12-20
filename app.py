import os
import sqlite3
from datetime import datetime
import streamlit as st
from streamlit_autorefresh import st_autorefresh
from groq import Groq
from pypdf import PdfReader
import sympy as sp

st.set_page_config(
    page_title="University Physics Study Room",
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
</style>
""", unsafe_allow_html=True)

st_autorefresh(interval=4000, key="chat_sync")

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
    channel = st.selectbox(
        "Select Course Room",
        [
            "#quantum-mechanics",
            "#statistical-physics",
            "#solid-state-physics",
            "#electrodynamics",
            "#classical-mechanics"
        ]
    )

    st.divider()
    st.subheader("📚 Course Syllabus (RAG)")
    uploaded_pdfs = st.file_uploader(
        "Upload Lecture PDFs",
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
    st.header(channel)
    st.caption("Chat live with classmates or mention **@PhysicsAI** for Socratic derivations.")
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
        f"Welcome to **{channel}**! Use `$ ... $` for inline equations (e.g., `$\\hat{{H}}\\psi = E\\psi$`) "
        "or `$$ ... $$` for centered blocks. Mention **@PhysicsAI** whenever you want step-by-step tutoring."
    )
    history = get_messages(channel)

for sender, role, content, ts in history:
    avatar = "🤖" if role == "assistant" else "🧑‍🎓"
    with st.chat_message(role, avatar=avatar):
        st.markdown(f"**{sender}** · *{ts}*")
        st.markdown(content)

if prompt := st.chat_input(f"Message {channel} (mention @PhysicsAI for AI help)..."):
    save_message(channel, student_name, "user", prompt)
    
    unique_users = set(m[0] for m in history)
    if "@physicsai" in prompt.lower() or len(unique_users) <= 2:
        if not api_key:
            save_message(
                channel,
                "PhysicsAI",
                "assistant",
                "⚠️ Please configure `GROQ_API_KEY` in Streamlit Secrets or paste your key in the sidebar."
            )
        else:
            with st.spinner("PhysicsAI is deriving..."):
                try:
                    client = Groq(api_key=api_key)
                    recent_chat = "\n".join([f"{m[0]}: {m[2]}" for m in history[-8:]])
                    system_prompt = f"""
                    You are PhysicsAI, a Socratic university physics teaching assistant in {channel}.
                    1. Guide students step-by-step through derivations instead of giving only the final answer.
                    2. Render all equations cleanly in LaTeX ($...$ inline, $$...$$ block).
                    3. Cite exact PDF filenames when referencing the uploaded lecture notes below.

                    Active Lecture Notes:
                    {pdf_context if pdf_context else "No lecture PDFs uploaded."}

                    Recent Chat History:
                    {recent_chat}
                    """
                    completion = client.chat.completions.create(
                    model="openai/gpt-oss-120b",
                        ,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"{student_name}: {prompt}"}
                        ],
                        temperature=0.4
                    )
                    save_message(channel, "PhysicsAI", "assistant", completion.choices[0].message.content)
                except Exception as e:
                    save_message(channel, "PhysicsAI", "assistant", f"⚠️ AI Error: {str(e)}")
    st.rerun()
