import base64, os, re, sqlite3
from datetime import datetime, timezone
import streamlit as st
from groq import Groq
from pypdf import PdfReader
import sympy as sp

st.set_page_config(page_title="Physics Study Room", page_icon="⚛️", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #000000; color: #FFFFFF; }
[data-testid="stSidebar"] { display: none; }
h1, h2, h3, h4, h5, h6, p, label, span, div { color: #FFFFFF !important; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {
    background-color: #111111 !important; color: #FFFFFF !important; border: 1px solid #333333 !important;
}
[data-testid="stChatInput"] {
    background-color: #141414 !important; border: 1px solid #333333 !important; border-radius: 28px !important;
}
[data-testid="stChatInput"] textarea { color: #FFFFFF !important; }
.stButton > button, [data-testid="stPopover"] > button {
    background-color: #1A1A1A !important; color: #FFFFFF !important;
    border: 1px solid #444444 !important; border-radius: 20px !important;
}
.stButton > button:hover, [data-testid="stPopover"] > button:hover {
    background-color: #333333 !important; border-color: #FFFFFF !important;
}
.global-msg {
    background-color: #111111; border: 1px solid #2A2A2A; border-radius: 12px;
    padding: 8px 12px; margin-bottom: 8px; font-size: 0.9rem;
}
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

def get_global_msgs(limit=25):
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
        res = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": prompt}],
            temperature=0.3
        )
        return format_katex(res.choices[0].message.content)
    except Exception as e:
        return f"⚠️ API Error: {e}"

def ask_groq_vision(prompt, img_bytes, mime, sys_prompt):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    try:
        client = Groq(api_key=api_key)
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        res = client.chat.completions.create(
            model="llama-3.2-90b-vision-preview",
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}
            ],
            temperature=0.3
        )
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

# TOP BAR WITH THREE-BAR MENU (☰) AT TOP RIGHT
head_left, head_right = st.columns([4, 1])
with head_right:
    with st.popover("☰", use_container_width=True):
        st.markdown("### 📚 Study Menu")
        level = st.selectbox("Study Level:", list(SYLLABI.keys()))
        topic = st.selectbox("Topic:", SYLLABI[level])
        st.markdown("---")

        # INTERACTIVE GLOBAL STUDY ROOM
        with st.expander("🌍 Global Study Room (Live)", expanded=False):
            st.caption("Connect & discuss physics with students worldwide")
            g_name = st.text_input("Your Name:", value="Student", key="g_name")
            g_country = st.text_input("Country:", value="Uganda", key="g_country")
            g_msg = st.text_input("Share a thought or question:", placeholder="Anyone studying Kinematics?", key="g_msg")
            g_c1, g_c2 = st.columns([1, 1])
            with g_c1:
                if st.button("Send 🌍"):
                    if g_msg.strip():
                        post_global_msg(g_name.strip() or "Student", g_country.strip() or "Earth", topic, format_katex(g_msg.strip()))
                        st.rerun()
            with g_c2:
                if st.button("🔄 Refresh"):
                    st.rerun()

            messages_global = get_global_msgs(20)
            if not messages_global:
                st.info("No messages yet. Say hello to the world!")
            else:
                for s_name, s_country, s_topic, s_text, s_time in messages_global:
                    st.markdown(f"<div class='global-msg'><b>{s_name}</b> ({s_country}) • <i>{s_topic}</i> <span style='opacity:0.6;font-size:0.75rem;'>[{s_time}]</span><br>{s_text}</div>", unsafe_allow_html=True)

        st.markdown("---")
        with st.expander("🧮 SymPy Math Helper"):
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

if "current_topic" not in st.session_state or st.session_state.current_topic != topic:
    st.session_state.current_topic = topic
    st.session_state.topic_quiz = ""

with head_left:
    st.title(f"⚛️ {level}")
    st.caption(f"Current Topic: **{topic}**")

st.markdown("---")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# BOTTOM ACTION BAR (+ Notes/Photo, Voice, Camera)
c1, c2, c3 = st.columns([1, 1, 1])
with c1:
    with st.popover("➕"):
        attached_file = st.file_uploader("PDF Notes or Question Photo:", type=["pdf", "png", "jpg", "jpeg"])
with c2:
    with st.popover("🎤"):
        voice_clip = st.audio_input("Record question")
with c3:
    with st.popover("📷"):
        camera_photo = st.camera_input("Snap problem")

voice_text = ""
if voice_clip is not None:
    with st.spinner("Transcribing..."):
        voice_text = transcribe_audio(voice_clip.getvalue())
        if voice_text:
            st.info(f"🎤 {voice_text}")

has_img = (camera_photo is not None) or (attached_file is not None and attached_file.type.startswith("image/"))
solve_img_btn = st.button("Solve Uploaded Photo") if has_img else False

typed_prompt = st.chat_input("Ask anything...")
final_prompt = typed_prompt if typed_prompt else (voice_text if (voice_text and st.button("Send Voice")) else ("Solve the physics problem shown in this image step-by-step." if solve_img_btn else None))

if final_prompt:
    st.session_state.messages.append({"role": "user", "content": final_prompt})
    with st.chat_message("user"):
        st.markdown(final_prompt)

    sys_prompt = (
        f"You are an expert Physics tutor for {level}, specializing in {topic}. "
        "Provide clear step-by-step explanations. CRITICAL KATEX RULE: Always format inline math with single dollar signs ($v = u + at$) "
        "and display equations with double dollar signs ($$s = ut + \\frac{1}{2}at^2$$). Never use \\[ \\], \\( \\), or square brackets."
