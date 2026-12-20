import base64, os, re, sqlite3
from datetime import datetime, timezone
import streamlit as st
from groq import Groq
from pypdf import PdfReader
import sympy as sp

st.set_page_config(page_title="Physics Study Room", page_icon="⚛️", layout="wide")

st.markdown("""
<style>
.stApp, [data-testid="stHeader"] { background-color: #000000 !important; color: #FFFFFF !important; }
[data-testid="stSidebar"], [data-testid="stToolbar"], #MainMenu { display: none !important; }
h1, h2, h3, h4, h5, h6, p, label, span, div { color: #FFFFFF !important; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"], [data-baseweb="popover"] div {
    background-color: #111111 !important; color: #FFFFFF !important; border-color: #333333 !important;
}
.st-key-menu_toggle { position: fixed !important; top: 10px !important; right: 12px !important; z-index: 999999 !important; width: 48px !important; }
.st-key-menu_toggle button { background-color: #1A1A1A !important; border: 1px solid #444 !important; border-radius: 12px !important; padding: 4px 10px !important; font-size: 1.2rem !important; }
.st-key-plus_toggle { position: fixed !important; bottom: 16px !important; left: 12px !important; z-index: 999998 !important; width: 44px !important; }
.st-key-plus_toggle button { background-color: #1A1A1A !important; border: 1px solid #444 !important; border-radius: 50% !important; height: 44px !important; width: 44px !important; padding: 0 !important; }
[data-testid="stChatInput"] { background-color: #141414 !important; border: 1px solid #333 !important; border-radius: 28px !important; margin-left: 52px !important; }
.stButton > button { background-color: #1A1A1A !important; border: 1px solid #444 !important; border-radius: 20px !important; }
.global-msg { background-color: #111111; border: 1px solid #2A2A2A; border-radius: 12px; padding: 8px 12px; margin-bottom: 8px; font-size: 0.9rem; }
</style>
""", unsafe_allow_html=True)

def init_db():
    conn = sqlite3.connect("physics_room.db")
    conn.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, level TEXT, topic TEXT, question TEXT, answer TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS global_room (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, country TEXT, topic TEXT, message TEXT, created_at TEXT)")
    conn.commit()
    conn.close()

def save_chat(level, topic, question, answer):
    conn = sqlite3.connect("physics_room.db")
    conn.execute("INSERT INTO chat_history (level, topic, question, answer) VALUES (?, ?, ?, ?)", (level, topic, question, answer))
    conn.commit()
    conn.close()

def post_global_msg(sender, country, topic, message):
    conn = sqlite3.connect("physics_room.db")
    ts = datetime.now(timezone.utc).strftime("%H:%M UTC")
    conn.execute("INSERT INTO global_room (sender, country, topic, message, created_at) VALUES (?, ?, ?, ?, ?)", (sender, country, topic, message, ts))
    conn.commit()
    conn.close()

def get_global_msgs(limit=20):
    conn = sqlite3.connect("physics_room.db")
    rows = conn.execute("SELECT sender, country, topic, message, created_at FROM global_room ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return list(reversed(rows))

init_db()

def format_katex(text):
    text = re.sub(r'\\\[(.*?)\\\]', r'$$\1$$', text, flags=re.DOTALL)
    text = re.sub(r'\\\((.*?)\\\)', r'$\1$', text, flags=re.DOTALL)
    text = re.sub(r'\[\s*(\\.*?)\s*\]', r'$$\1$$', text, flags=re.DOTALL)
    return text

api_key = st.secrets.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))

def ask_groq_text(prompt, sys_prompt):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    try:
        client = Groq(api_key=api_key)
        res = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}], temperature=0.3)
        return format_katex(res.choices[0].message.content)
    except Exception as e:
        return f"⚠️ API Error: {e}"

def ask_groq_vision(prompt, img_bytes, mime, sys_prompt):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    try:
        client = Groq(api_key=api_key)
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        res = client.chat.completions.create(model="meta-llama/llama-4-scout-17b-16e-instruct", messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}], temperature=0.3)
        return format_katex(res.choices[0].message.content)
    except Exception as e:
        return f"⚠️ Vision Error: {e}"

def transcribe_audio(audio_bytes):
    if not api_key:
        return ""
    try:
        client = Groq(api_key=api_key)
        return client.audio.transcriptions.create(file=("voice.wav", audio_bytes), model="whisper-large-v3-turbo").text
    except Exception as e:
        st.error(f"Audio error: {e}")
        return ""

SYLLABI = {
    "High School - O-Level": ["Mechanics & Motion", "Work, Energy & Power", "Heat & Thermodynamics", "Waves, Sound & Light", "Electricity & Magnetism", "Modern Physics & Radioactivity"],
    "High School - A-Level": ["Kinematics & Dynamics", "Circular Motion & Gravitation", "Simple Harmonic Motion & Waves", "Optics & Electromagnetic Spectrum", "Thermal Physics & Kinetic Theory", "Electric Fields, Capacitance & Current", "Magnetic Fields & Electromagnetic Induction", "Quantum & Nuclear Physics"],
    "University Physics": ["Classical Mechanics (Lagrangian & Hamiltonian)", "Electromagnetism (Maxwell's Equations)", "Quantum Mechanics (Schrödinger & Operators)", "Statistical Mechanics & Thermodynamics", "Solid State Physics & Superconductivity", "Optics, Relativity & Mathematical Physics"]
}

for k, v in [("menu_open", False), ("plus_open", False), ("level", "High School - O-Level"), ("topic", "Mechanics & Motion"), ("messages", []), ("topic_quiz", "")]:
    if k not in st.session_state:
        st.session_state[k] = v

if st.button("☰", key="menu_toggle"):
    st.session_state.menu_open = not st.session_state.menu_open

if st.session_state.menu_open:
    with st.container(border=True):
        st.markdown("### 📚 Study Menu")
        new_level = st.selectbox("Study Level:", list(SYLLABI.keys()), index=list(SYLLABI.keys()).index(st.session_state.level))
        if new_level != st.session_state.level:
            st.session_state.level, st.session_state.topic, st.session_state.topic_quiz = new_level, SYLLABI[new_level][0], ""
            st.rerun()
        new_topic = st.selectbox("Topic:", SYLLABI[st.session_state.level], index=SYLLABI[st.session_state.level].index(st.session_state.topic))
        if new_topic != st.session_state.topic:
            st.session_state.topic, st.session_state.topic_quiz = new_topic, ""
            st.rerun()
        with st.expander("🌍 Global Study Room (Live)", expanded=False):
            g_name = st.text_input("Name:", value="Student", key="g_name")
            g_country = st.text_input("Country:", value="Uganda", key="g_country")
            g_msg = st.text_input("Message:", placeholder="Discuss physics worldwide...", key="g_msg")
            g_c1, g_c2 = st.columns([1, 1])
            with g_c1:
                if st.button("Send 🌍") and g_msg.strip():
                    post_global_msg(g_name.strip() or "Student", g_country.strip() or "Earth", st.session_state.topic, format_katex(g_msg.strip()))
                    st.rerun()
            with g_c2:
                if st.button("🔄 Refresh"):
                    st.rerun()
            for s_name, s_country, s_topic, s_text, s_time in get_global_msgs():
                st.markdown(f"<div class='global-msg'><b>{s_name}</b> ({s_country}) • <i>{s_topic}</i> [{s_time}]<br>{s_text}</div>", unsafe_allow_html=True)
        with st.expander("🧮 SymPy Math Helper", expanded=False):
            expr_in = st.text_input("Expression in x:", value="x**2 - 4")
            op = st.selectbox("Action:", ["Differentiate", "Integrate", "Solve (= 0)", "Simplify"])
            if st.button("Compute"):
                try:
                    x = sp.Symbol("x")
                    e = sp.sympify(expr_in)
                    r = sp.diff(e, x) if op == "Differentiate" else (sp.integrate(e, x) if op == "Integrate" else (sp.solve(e, x) if op == "Solve (= 0)" else sp.simplify(e)))
                    st.latex(sp.latex(r))
                except Exception as err:
                    st.error(f"Syntax error: {err}")

level, topic = st.session_state.level, st.session_state.topic
st.title(f"⚛️ {level}")
st.caption(f"Current Topic: **{topic}**")
st.markdown("---")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

attached_file, voice_clip, camera_photo = None, None, None
if st.session_state.plus_open:
    with st.container(border=True):
        t_mic, t_up, t_cam = st.tabs(["🎤 Microphone", "🖼️ Picture / PDF", "📷 Camera"])
        with t_mic:
            voice_clip = st.audio_input("Record your physics question")
        with t_up:
            attached_file = st.file_uploader("Upload picture or PDF notes:", type=["png", "jpg", "jpeg", "pdf"])
        with t_cam:
            camera_photo = st.camera_input("Take a photo of a problem")

voice_text = transcribe_audio(voice_clip.getvalue()) if voice_clip is not None else ""
if voice_text:
    st.info(f"🎤 {voice_text}")

has_img = (camera_photo is not None) or (attached_file is not None and attached_file.type.startswith("image/"))
solve_img_btn = st.button("Solve Uploaded Photo") if has_img else False

if st.button("➕", key="plus_toggle"):
    st.session_state.plus_open = not st.session_state.plus_open
    st.rerun()

typed_prompt = st.chat_input("Ask anything...")
