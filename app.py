import base64
import html
import io
import sqlite3
import time
import streamlit as st
from groq import Groq
from PIL import Image
import sympy as sp

# 1. PAGE CONFIG (Wide layout for Split-Screen Study Hub + Global Chat)
st.set_page_config(
    page_title="Physics Room | Study Hub",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# 2. EXACT MIDNIGHT-INDIGO & VIOLET THEME
st.markdown("""
<style>
    .stApp {
        background-color: #0D0B16;
        color: #F4F2FF;
    }
    header[data-testid="stHeader"] {
        background-color: #18132B;
        border-bottom: 1px solid #2C244A;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #151226;
        border: 1px solid #2C244A !important;
        border-radius: 12px;
    }
    .stButton > button {
        background-color: #211B3B;
        color: #F4F2FF;
        border: 1px solid #3B3063;
        border-radius: 20px;
        transition: all 0.2s ease;
    }
    .stButton > button:hover {
        background-color: #6D4AFF;
        border-color: #8E73FF;
        color: #FFFFFF;
    }
    div[data-testid="stFormSubmitButton"] > button {
        background-color: #6D4AFF;
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        font-weight: 600;
    }
    div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #5835EB;
    }
    .stTextInput input, .stTextArea textarea, div[data-baseweb="select"] > div {
        background-color: #1B1630 !important;
        color: #F4F2FF !important;
        border: 1px solid #322854 !important;
        border-radius: 10px !important;
    }
    .hub-header {
        text-align: center;
        padding: 12px 0 6px 0;
    }
    .hub-title {
        font-size: 1.5rem;
        font-weight: 700;
        letter-spacing: 2px;
        color: #F4F2FF;
    }
    .hub-sub {
        color: #A89EC9;
        font-size: 0.85rem;
    }
    .chat-card {
        background-color: #18142B;
        border: 1px solid #2B2247;
        border-radius: 10px;
        padding: 10px 12px;
        margin-bottom: 10px;
    }
    .chat-header-line {
        display: flex;
        align-items: center;
        margin-bottom: 4px;
        font-size: 0.88rem;
    }
    .chat-avatar {
        width: 24px;
        height: 24px;
        border-radius: 50%;
        object-fit: cover;
        margin-right: 8px;
        border: 1px solid #7C5CFF;
    }
    .chat-pinned {
        background-color: #211A3D;
        border-left: 4px solid #7C5CFF;
        border-radius: 8px;
        padding: 10px 12px;
        margin-bottom: 12px;
        font-size: 0.88rem;
        color: #E2DCFF;
    }
    .badge-lvl {
        background-color: #2D2354;
        color: #C4B5FD;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.72rem;
        font-weight: 600;
        margin-left: 6px;
    }
</style>
""", unsafe_allow_html=True)

# 3. DATABASE SETUP (Self-healing SQLite schema for physics_room-v2.db)
conn = sqlite3.connect("physics_room-v2.db", check_same_thread=False)
conn.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        role TEXT NOT NULL DEFAULT 'user',
        sender TEXT NOT NULL DEFAULT 'Student',
        country TEXT DEFAULT '',
        avatar TEXT DEFAULT '',
        level TEXT DEFAULT 'A-Level',
        content TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
""")
cols = [r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()]
for col_name, col_def in [
    ("role", "TEXT NOT NULL DEFAULT 'user'"),
    ("sender", "TEXT NOT NULL DEFAULT 'Student'"),
    ("country", "TEXT DEFAULT ''"),
    ("avatar", "TEXT DEFAULT ''"),
    ("level", "TEXT DEFAULT 'A-Level'")
]:
    if col_name not in cols:
        conn.execute(f"ALTER TABLE messages ADD COLUMN {col_name} {col_def}")
conn.commit()

# 4. GROQ CLIENT SETUP (Safe secrets lookup)
try:
    api_key = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    api_key = ""
client = Groq(api_key=api_key) if api_key else None

def compress_avatar(uploaded_file) -> str:
    img = Image.open(uploaded_file).convert("RGB")
    img = img.resize((96, 96))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("utf-8")

# 5. SESSION STATE DEFAULTS
if "active_tool" not in st.session_state:
    st.session_state.active_tool = "AI Tutor"
if "student_name" not in st.session_state:
    st.session_state.student_name = "Physics Learner"
if "student_country" not in st.session_state:
    st.session_state.student_country = "Global"
if "student_avatar" not in st.session_state:
    st.session_state.student_avatar = ""
if "last_post_time" not in st.session_state:
    st.session_state.last_post_time = 0.0

# 6. TOP PROFILE EXPANDER
with st.expander("👤 Learner Profile (Set Custom Name, Country & 96x96 Avatar)", expanded=False):
    p1, p2, p3 = st.columns([1.2, 1.2, 1.5])
    with p1:
        st.session_state.student_name = st.text_input("Display Name", value=st.session_state.student_name, max_chars=25)
    with p2:
        st.session_state.student_country = st.text_input("Country / School", value=st.session_state.student_country, max_chars=25)
    with p3:
        pic = st.file_uploader("Profile Photo", type=["png", "jpg", "jpeg"])
        if pic:
            st.session_state.student_avatar = compress_avatar(pic)
            st.success("Avatar updated!")

# 7. SPLIT-SCREEN LAYOUT: LEFT = STUDY HUB (65%), RIGHT = GLOBAL CHAT (35%)
hub_col, chat_col = st.columns([1.85, 1.0], gap="medium")

# ==================== LEFT PANEL: STUDY HUB ====================
with hub_col:
    st.markdown("""
        <div class="hub-header">
            <div class="hub-title">⚛️ STUDY HUB</div>
            <div class="hub-sub">O-Level • A-Level • University Physics Workspace</div>
        </div>
    """, unsafe_allow_html=True)

    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("🤖 AI Physics Tutor", use_container_width=True):
            st.session_state.active_tool = "AI Tutor"
    with b2:
        if st.button("📝 Practice Quiz", use_container_width=True):
            st.session_state.active_tool = "Practice Quiz"
    with b3:
        if st.button("🧮 SymPy Calculator", use_container_width=True):
            st.session_state.active_tool = "Calculator"

    with st.container(border=True):
        # --- TOOL 1: AI PHYSICS TUTOR ---
        if st.session_state.active_tool == "AI Tutor":
            st.subheader("🤖 Step-by-Step AI Physics Tutor")
            syllabus = st.selectbox("Syllabus Level", ["O-Level Physics", "A-Level Physics", "University Physics"])
            question = st.text_area(
                "Enter your physics problem or concept:",
                placeholder="e.g., Derive the escape velocity from Earth's surface...",
                height=110
            )
            if st.button("Solve with LaTeX ✨", use_container_width=True):
                if not client:
                    st.error("Missing GROQ_API_KEY in Streamlit Secrets.")
                elif question.strip():
                    with st.spinner("Deriving step-by-step solution..."):
                        try:
                            resp = client.chat.completions.create(
                                model="openai/gpt-oss-120b",
                                messages=[
                                    {
                                        "role": "system",
                                        "content": f"You are an expert {syllabus} tutor. Give clear, step-by-step derivations and explanations using proper LaTeX ($...$ and $$...$$)."
                                    },
                                    {"role": "user", "content": question}
                                ]
                            )
                            st.markdown(resp.choices[0].message.content)
                        except Exception as e:
                            st.error(f"AI Tutor error: {e}")

        # --- TOOL 2: AUTO-GRADED PRACTICE QUIZ ---
        elif st.session_state.active_tool == "Practice Quiz":
            st.subheader("📝 Auto-Graded Physics Quiz")
            q_level = st.selectbox("Level", ["O-Level", "A-Level", "University"], key="quiz_lvl")
            q_topic = st.text_input("Topic", value="Mechanics & Kinematics")
            if st.button("Generate New Question 🎯", use_container_width=True):
                if not client:
                    st.error("Missing GROQ_API_KEY in Streamlit Secrets.")
                else:
                    with st.spinner("Creating question..."):
                        try:
                            prompt = (
                                f"Create 1 multiple-choice physics question for {q_level} on {q_topic}. "
                                "Format strictly as:\nQUESTION: ...\nA) ...\nB) ...\nC) ...\nD) ...\nANSWER: <A/B/C/D>\nEXPLANATION: ..."
                            )
                            r = client.chat.completions.create(
                                model="openai/gpt-oss-120b",
                                messages=[{"role": "user", "content": prompt}]
                            )
                            st.session_state.quiz_raw = r.choices[0].message.content
                        except Exception as e:
                            st.error(f"Quiz generation error: {e}")

            if "quiz_raw" in st.session_state:
                parts = st.session_state.quiz_raw.split("ANSWER:")
                st.markdown(parts[0])
                user_ans = st.radio("Your Choice:", ["A", "B", "C", "D"], horizontal=True)
                if st.button("Check Answer ✅"):
                    if len(parts) > 1 and parts[1].strip():
                        correct_letter = parts[1].strip()[0].upper()
                        if user_ans == correct_letter:
