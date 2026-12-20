import base64, os, re, sqlite3
from datetime import datetime, timezone
import streamlit as st
from groq import Groq
from pypdf import PdfReader

st.set_page_config(page_title="Physics Room", page_icon="⚛️", layout="wide")

st.markdown("""
<style>
.stApp, [data-testid="stHeader"] { background-color: #000 !important; color: #FFF !important; }
[data-testid="stSidebar"], [data-testid="stToolbar"], #MainMenu { display: none !important; }
h1, h2, h3, h4, h5, h6, p, label, span, div { color: #FFF !important; }
.app-title { font-size: 1.3rem !important; font-weight: 700 !important; margin: 0 !important; padding-top: 6px !important; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"], [data-baseweb="popover"] div { background-color: #111 !important; color: #FFF !important; border-color: #333 !important; }
.st-key-menu_toggle { position: fixed !important; top: 10px !important; right: 12px !important; z-index: 999999 !important; width: 48px !important; }
.st-key-menu_toggle button { background-color: #1A1A1A !important; border: 1px solid #444 !important; border-radius: 12px !important; padding: 4px 10px !important; font-size: 1.2rem !important; }
[data-testid="stChatInput"] { background-color: #141414 !important; border: 1px solid #333 !important; border-radius: 28px !important; }
.stButton > button { background-color: #1A1A1A !important; border: 1px solid #444 !important; border-radius: 20px !important; }
.global-msg { background-color: #111; border: 1px solid #2A2A2A; border-radius: 12px; padding: 10px 14px; margin-bottom: 10px; font-size: 0.92rem; }
</style>
""", unsafe_allow_html=True)

def init_db():
    conn = sqlite3.connect("physics_room.db")
    conn.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, level TEXT, topic TEXT, role TEXT, content TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS global_room (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, country TEXT, message TEXT, img_b64 TEXT, created_at TEXT)")
    try:
        conn.execute("ALTER TABLE global_room ADD COLUMN img_b64 TEXT DEFAULT ''")
    except Exception:
        pass
    conn.commit()
    conn.close()

def save_msg(level, topic, role, content):
    conn = sqlite3.connect("physics_room.db")
    conn.execute("INSERT INTO chat_history (level, topic, role, content) VALUES (?, ?, ?, ?)", (level, topic, role, content))
    conn.commit()
    conn.close()

def load_msgs(level, topic):
    conn = sqlite3.connect("physics_room.db")
    rows = conn.execute("SELECT role, content FROM chat_history WHERE level=? AND topic=? ORDER BY id ASC", (level, topic)).fetchall()
    conn.close()
    return [{"role": r, "content": c} for r, c in rows]

def post_global_msg(sender, country, message, img_b64=""):
    conn = sqlite3.connect("physics_room.db")
    ts = datetime.now(timezone.utc).strftime("%H:%M UTC")
    conn.execute("INSERT INTO global_room (sender, country, message, img_b64, created_at) VALUES (?, ?, ?, ?, ?)", (sender, country, message, img_b64, ts))
    conn.commit()
    conn.close()

def get_global_msgs(limit=30):
    conn = sqlite3.connect("physics_room.db")
    rows = conn.execute("SELECT sender, country, message, img_b64, created_at FROM global_room ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return list(reversed(rows))

init_db()

def format_katex(text):
    text = re.sub(r'\\\[(.*?)\\\]', r'$$\1$$', text, flags=re.DOTALL)
    text = re.sub(r'\\\((.*?)\\\)', r'$\1$', text, flags=re.DOTALL)
    text = re.sub(r'\[\s*(\\.*?)\s*\]', r'$$\1$$', text, flags=re.DOTALL)
    return text

api_key = st.secrets.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))

def ask_groq(prompt, sys_prompt, img_bytes=None, mime=None):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    try:
        client = Groq(api_key=api_key)
        if img_bytes:
            b64 = base64.b64encode(img_bytes).decode("utf-8")
            msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}]
            model_id = "meta-llama/llama-4-scout-17b-16e-instruct"
        else:
            msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}]
            model_id = "openai/gpt-oss-120b"
        res = client.chat.completions.create(model=model_id, messages=msgs, temperature=0.3)
        return format_katex(res.choices[0].message.content)
    except Exception as e:
        return f"⚠️ API Error: {e}"

def transcribe_audio(audio_bytes):
    if not api_key:
        return ""
    try:
        return Groq(api_key=api_key).audio.transcriptions.create(file=("voice.wav", audio_bytes), model="whisper-large-v3-turbo").text
    except Exception:
        return ""

SYLLABI = {
    "High School - O-Level": ["Mechanics & Motion", "Work, Energy & Power", "Heat & Thermodynamics", "Waves, Sound & Light", "Electricity & Magnetism", "Modern Physics & Radioactivity"],
    "High School - A-Level": ["Kinematics & Dynamics", "Circular Motion & Gravitation", "Simple Harmonic Motion & Waves", "Optics & Electromagnetic Spectrum", "Thermal Physics & Kinetic Theory", "Electric Fields, Capacitance & Current", "Magnetic Fields & Electromagnetic Induction", "Quantum & Nuclear Physics"],
    "University Physics": ["Classical Mechanics (Lagrangian & Hamiltonian)", "Electromagnetism (Maxwell's Equations)", "Quantum Mechanics (Schrödinger & Operators)", "Statistical Mechanics & Thermodynamics", "Solid State Physics & Superconductivity", "Optics, Relativity & Mathematical Physics"]
}

ALT_BOOKS = {
    "High School - O-Level": ["• **Ordinary Level Physics** — A.F. Abbott", "• **Complete Physics for Cambridge IGCSE** — Stephen Pople", "• **Principles of Physics** — M. Nelkon"],
    "High School - A-Level": ["• **Advanced Level Physics** — Nelkon & Parker", "• **Calculations for A-Level Physics** — T.L. Lowe & J.F. Rounce", "• **University Physics** — Young & Freedman"],
    "University Physics": ["• **Classical Mechanics** — Herbert Goldstein", "• **Introduction to Electrodynamics** — David J. Griffiths", "• **Introduction to Quantum Mechanics** — David J. Griffiths", "• **Solid State Physics** — Charles Kittel"]
}

for k, v in [("page", "study"), ("menu_open", False), ("plus_open", False), ("level", "High School - O-Level"), ("topic", "Mechanics & Motion"), ("topic_quiz", "")]:
    if k not in st.session_state:
        st.session_state[k] = v

if st.button("☰", key="menu_toggle"):
    st.session_state.menu_open = not st.session_state.menu_open

if st.session_state.menu_open:
    with st.container(border=True):
        st.markdown("### 📚 Menu")
        new_level = st.selectbox("1️⃣ Study Level:", list(SYLLABI.keys()), index=list(SYLLABI.keys()).index(st.session_state.level))
        if new_level != st.session_state.level:
            st.session_state.level, st.session_state.topic, st.session_state.topic_quiz, st.session_state.page = new_level, SYLLABI[new_level][0], "", "study"
            st.rerun()
        new_topic = st.selectbox("2️⃣ Topic:", SYLLABI[st.session_state.level], index=SYLLABI[st.session_state.level].index(st.session_state.topic))
        if new_topic != st.session_state.topic:
            st.session_state.topic, st.session_state.topic_quiz, st.session_state.page = new_topic, "", "study"
            st.rerun()
        if st.button("3️⃣ 🌍 Open Global Chat Room", use_container_width=True):
            st.session_state.page, st.session_state.menu_open = "chat_room", False
            st.rerun()
        with st.expander("4️⃣ 📖 Alternative Books"):
            for b in ALT_BOOKS[st.session_state.level]:
                st.markdown(b)

if st.session_state.page == "chat_room":
    st.markdown("<p class='app-title'>🌍 Physics Room • Global Chat</p>", unsafe_allow_html=True)
    if st.button("← Back to Study Room"):
        st.session_state.page = "study"
        st.rerun()
    st.markdown("---")
    for s_name, s_country, s_text, s_img, s_time in get_global_msgs():
        st.markdown(f"<div class='global-msg'><b>{s_name}</b> ({s_country}) <span style='opacity:0.6;font-size:0.75rem;'>• {s_time}</span><br>{s_text}</div>", unsafe_allow_html=True)
        if s_img:
            st.image(base64.b64decode(s_img), width=260)
    st.markdown("---")
    c_n, c_c = st.columns([1, 1])
    with c_n:
        g_name = st.text_input("Your Name:", value="Student", key="g_name")
    with c_c:
        g_country = st.text_input("Country:", value="Uganda", key="g_country")
    g_pic = st.file_uploader("Attach Picture (optional):", type=["png", "jpg", "jpeg"], key="g_pic")
    g_msg = st.chat_input("Message the global physics room...")
    if g_msg:
        img_str = base64.b64encode(g_pic.getvalue()).decode("utf-8") if g_pic is not None else ""
        post_global_msg(g_name.strip() or "Student", g_country.strip() or "Earth", format_katex(g_msg.strip()), img_str)
        st.rerun()
else:
    level, topic = st.session_state.level, st.session_state.topic
    st.markdown("<p class='app-title'>⚛️ Physics Room</p>", unsafe_allow_html=True)
    st.caption(f"{level} • **{topic}**")
    st.markdown("---")
    for msg in load_msgs(level, topic):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"], unsafe_allow_html=True)
    if st.button("➕ Mic / Photo / Camera", key="plus_btn"):
        st.session_state.plus_open = not st.session_state.plus_open
    attached_file, voice_clip, camera_photo = None, None, None
    if st.session_state.plus_open:
        with st.container(border=True):
            t_mic, t_up, t_cam = st.tabs(["🎤 Mic", "🖼️ Picture / PDF", "📷 Camera"])
            with t_mic:
                voice_clip = st.audio_input("Record question")
            with t_up:
