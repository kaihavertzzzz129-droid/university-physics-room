import base64
import os
import re
import sqlite3
from datetime import datetime, timezone
import streamlit as st
from groq import Groq
from pypdf import PdfReader

st.set_page_config(page_title="Physics Room", page_icon="⚛️", layout="wide")

st.markdown("""
<style>
.stApp, [data-testid="stHeader"] { background-color: #000000 !important; color: #FFFFFF !important; }
[data-testid="stSidebar"], [data-testid="stToolbar"], #MainMenu { display: none !important; }
h1, h2, h3, h4, h5, h6, p, label, span, div { color: #FFFFFF !important; }
.app-title { font-size: 1.3rem !important; font-weight: 700 !important; margin: 0 !important; padding-top: 6px !important; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"], [data-baseweb="popover"] div {
    background-color: #111111 !important; color: #FFFFFF !important; border-color: #333333 !important;
}
.st-key-menu_toggle { position: fixed !important; top: 10px !important; right: 12px !important; z-index: 999999 !important; width: 48px !important; }
.st-key-menu_toggle button { background-color: #1A1A1A !important; border: 1px solid #444444 !important; border-radius: 12px !important; padding: 4px 10px !important; font-size: 1.2rem !important; }
[data-testid="stChatInput"] { background-color: #141414 !important; border: 1px solid #333333 !important; border-radius: 28px !important; }
.stButton > button { background-color: #1A1A1A !important; border: 1px solid #444444 !important; border-radius: 20px !important; }
.global-msg { background-color: #111111; border: 1px solid #2A2A2A; border-radius: 12px; padding: 10px 14px; margin-bottom: 10px; font-size: 0.92rem; }
</style>
""", unsafe_allow_html=True)

def db():
    conn = sqlite3.connect("physics_room.db")
    conn.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, level TEXT, topic TEXT, role TEXT, content TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS global_room (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, country TEXT, message TEXT, img_b64 TEXT, created_at TEXT)")
    try:
        conn.execute("ALTER TABLE global_room ADD COLUMN img_b64 TEXT DEFAULT ''")
    except Exception:
        pass
    return conn

def format_katex(text):
    text = re.sub(r'\\\[(.*?)\\\]', r'$$\1$$', text, flags=re.DOTALL)
    text = re.sub(r'\\\((.*?)\\\)', r'$\1$', text, flags=re.DOTALL)
    return re.sub(r'\[\s*(\\.*?)\s*\]', r'$$\1$$', text, flags=re.DOTALL)

api_key = st.secrets.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))

def ask_groq(prompt, sys_p, img_b=None, mime=None):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    try:
        client = Groq(api_key=api_key)
        if img_b:
            b64 = base64.b64encode(img_b).decode()
            msgs = [
                {"role": "system", "content": sys_p},
                {"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}
            ]
            model_id = "meta-llama/llama-4-scout-17b-16e-instruct"
        else:
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": prompt}]
            model_id = "openai/gpt-oss-120b"
        res = client.chat.completions.create(model=model_id, messages=msgs, temperature=0.3)
        return format_katex(res.choices[0].message.content)
    except Exception as e:
        return f"⚠️ API Error: {e}"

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
        nl = st.selectbox("1️⃣ Study Level:", list(SYLLABI.keys()), index=list(SYLLABI.keys()).index(st.session_state.level))
        if nl != st.session_state.level:
            st.session_state.level = nl
            st.session_state.topic = SYLLABI[nl][0]
            st.session_state.topic_quiz = ""
            st.session_state.page = "study"
            st.rerun()
        nt = st.selectbox("2️⃣ Topic:", SYLLABI[st.session_state.level], index=SYLLABI[st.session_state.level].index(st.session_state.topic))
        if nt != st.session_state.topic:
            st.session_state.topic = nt
            st.session_state.topic_quiz = ""
            st.session_state.page = "study"
            st.rerun()
        if st.button("3️⃣ 🌍 Open Global Chat Room", use_container_width=True):
            st.session_state.page = "chat_room"
            st.session_state.menu_open = False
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
    c = db()
    rows = list(reversed(c.execute("SELECT sender, country, message, img_b64, created_at FROM global_room ORDER BY id DESC LIMIT 30").fetchall()))
    c.close()
    for sn, sc, stxt, simg, stm in rows:
        st.markdown(f"<div class='global-msg'><b>{sn}</b> ({sc}) <span style='opacity:0.6;font-size:0.75rem;'>• {stm}</span><br>{stxt}</div>", unsafe_allow_html=True)
        if simg:
            st.image(base64.b64decode(simg), width=260)
    st.markdown("---")
    c1, c2 = st.columns(2)
    gn = c1.text_input("Your Name:", value="Student", key="g_name")
    gc = c2.text_input("Country:", value="Uganda", key="g_country")
    gpic = st.file_uploader("Attach Picture (optional):", type=["png", "jpg", "jpeg"], key="g_pic")
    gmsg = st.chat_input("Message the global physics room...")
    if gmsg:
        istr = base64.b64encode(gpic.getvalue()).decode() if gpic else ""
        c = db()
        c.execute("INSERT INTO global_room (sender, country, message, img_b64, created_at) VALUES (?,?,?,?,?)", (gn.strip() or "Student", gc.strip() or "Earth", format_katex(gmsg.strip()), istr, datetime.now(timezone.utc).strftime("%H:%M UTC")))
        c.commit()
        c.close()
        st.rerun()
else:
    level, topic = st.session_state.level, st.session_state.topic
    st.markdown("<p class='app-title'>⚛️ Physics Room</p>", unsafe_allow_html=True)
    st.caption(f"{level} • **{topic}**")
    st.markdown("---")
    c = db()
    hist = c.execute("SELECT role, content FROM chat_history WHERE level=? AND topic=? ORDER BY id ASC", (level, topic)).fetchall()
    c.close()
    for r, msg_c in hist:
        with st.chat_message(r):
            st.markdown(msg_c, unsafe_allow_html=True)
    if st.button("➕ Mic / Photo / Camera", key="plus_btn"):
        st.session_state.plus_open = not st.session_state.plus_open
    att, vclip, cam = None, None, None
    if st.session_state.plus_open:
        with st.container(border=True):
            t1, t2, t3 = st.tabs(["🎤 Mic", "🖼️ Picture / PDF", "📷 Camera"])
            with t1:
                vclip = st.audio_input("Record question")
            with t2:
                att = st.file_uploader("Picture or PDF:", type=["png", "jpg", "jpeg", "pdf"])
            with t3:
                cam = st.camera_input("Snap problem")
    vtxt = ""
    if vclip and api_key:
        try:
            vtxt = Groq(api_key=api_key).audio.transcriptions.create(file=("voice.wav", vclip.getvalue()), model="whisper-large-v3-turbo").text
        except Exception:
            pass
    if vtxt:
        st.info(f"🎤 {vtxt}")
    has_img = (cam is not None) or (att is not None and att.type.startswith("image/"))
    s_img = st.button("Solve Uploaded Photo") if has_img else False
    tprompt = st.chat_input("Ask anything...")
    fprompt = tprompt or (vtxt if (vtxt and st.button("Send Voice")) else ("Solve the physics problem shown in this image step-by-step." if s_img else None))
    if fprompt:
        c = db()
        c.execute("INSERT INTO chat_history (level, topic, role, content) VALUES (?,?,?,?)", (level, topic, "user", fprompt))
        c.commit()
        c.close()
        with st.chat_message("user"):
            st.markdown(fprompt)
        sys_p = f"You are a friendly Physics tutor for {level}, specializing in {topic}. Reply warmly to greetings like 'hey'. KATEX RULE: Use $v = u + at$ inline and $$s = ut + \\frac{{1}}{{2}}at^2$$ for blocks. Never use \\[ \\] or \\( \\). DIAGRAM RULE: When a circuit, projectile, wave, ray diagram, pendulum, or force diagram helps, include a clean labeled dark-background inline <svg width='320' height='180' style='background:#111;border-radius:10px;border:1px solid #333'> diagram with white/cyan strokes."
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                img = cam or (att if (att and att.type.startswith("image/")) else None)
                if img:
                    ans = ask_groq(fprompt, sys_p, img.getvalue(), img.type)
                else:
                    notes_txt = ""
                    if att and att.type == "application/pdf":
                        extracted = "".join([p.extract_text() or "" for p in PdfReader(att).pages[:10]])[:6000]
                        notes_txt = f"\n\nNotes:\n{extracted}"
                    ans = ask_groq(fprompt + notes_txt, sys_p)
                st.markdown(ans, unsafe_allow_html=True)
                c = db()
                c.execute("INSERT INTO chat_history (level, topic, role, content) VALUES (?,?,?,?)", (level, topic, "assistant", ans))
                c.commit()
                c.close()
                st.rerun()
    st.markdown("---")
    with st.expander(f"🏁 End-of-Topic Quiz: {topic}", expanded=False):
        if st.button(f"Start Quiz on {topic}"):
            with st.spinner("Generating quiz..."):
                st.session_state.topic_quiz = ask_groq(f"Create 5 end-of-topic questions covering {topic} ({level}). Do NOT show answers yet.", f"You are a {level} Physics examiner. Format math with $...$ and $$...$$.")
        if st.session_state.topic_quiz:
            st.markdown(st.session_state.topic_quiz)
            ans_q = st.text_area("Write your answers below:", height=130)
            if st.button("Grade My Quiz") and ans_q.strip():
                with st.spinner("Grading..."):
                    st.markdown(ask_groq(f"Questions:\n{st.session_state.topic_quiz}\n\nAnswers:\n{ans_q}\n\nGrade each out of 5 and show solutions using $...$ and $$...$$.", f"You are a supportive {level} Physics examiner."))
