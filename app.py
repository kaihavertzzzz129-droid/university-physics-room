import streamlit as st
import sqlite3
import base64
import html
import io
import os
from datetime import datetime
from PIL import Image
from groq import Groq

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="University Physics Study Room",
    page_icon="⚛️",
    layout="wide"
)

# --- PURE BLACK THEME & CHAT STYLING ---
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
    .stTextInput input, .stSelectbox div[data-baseweb="select"] {
        background-color: #111111 !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
    }
    .user-badge {
        font-size: 0.85rem;
        font-weight: 600;
        color: #4DA6FF;
        margin-bottom: 4px;
    }
    .timestamp {
        font-size: 0.72rem;
        color: #888888;
        margin-left: 8px;
    }
    [data-testid="stChatMessage"] {
        background-color: #0D0D0D;
        border: 1px solid #1F1F1F;
        border-radius: 12px;
        padding: 12px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)

# --- DATABASE SETUP ---
DB_PATH = "physics_study_room.db"

@st.cache_resource
def get_db_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages_v2 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_name TEXT NOT NULL,
            sender_tag TEXT,
            avatar_b64 TEXT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            topic TEXT,
            timestamp TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn

conn = get_db_connection()

# --- HELPER FUNCTIONS ---
def process_avatar_to_base64(uploaded_file):
    """Resize uploaded photo to 96x96 JPEG (~3KB) so SQLite stays fast."""
    if uploaded_file is None:
        return None
    try:
        img = Image.open(uploaded_file).convert("RGB")
        img.thumbnail((96, 96))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        return None

def get_avatar_for_chat(b64_str):
    """Return raw image bytes for st.chat_message, or fallback emoji."""
    if not b64_str:
        return "🧑‍🎓"
    try:
        return base64.b64decode(b64_str)
    except Exception:
        return "🧑‍🎓"

def get_groq_api_key():
    """Safely read API key without crashing if secrets.toml is absent."""
    env_key = os.environ.get("GROQ_API_KEY", "").strip()
    if env_key:
        return env_key
    try:
        return st.secrets.get("GROQ_API_KEY", "").strip()
    except Exception:
        return ""

def save_message(sender_name, sender_tag, avatar_b64, role, content, topic):
    c = conn.cursor()
    ts = datetime.now().strftime("%H:%M")
    c.execute(
        """INSERT INTO chat_messages_v2
           (sender_name, sender_tag, avatar_b64, role, content, topic, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (sender_name, sender_tag, avatar_b64, role, content, topic, ts)
    )
    conn.commit()

def load_messages(topic_filter):
    c = conn.cursor()
    if topic_filter == "All Rooms":
        c.execute("""
            SELECT sender_name, sender_tag, avatar_b64, role, content, topic, timestamp
            FROM (
                SELECT * FROM chat_messages_v2 ORDER BY id DESC LIMIT 100
            ) sub ORDER BY id ASC
        """)
    else:
        c.execute("""
            SELECT sender_name, sender_tag, avatar_b64, role, content, topic, timestamp
            FROM (
                SELECT * FROM chat_messages_v2 WHERE topic = ? ORDER BY id DESC LIMIT 100
            ) sub ORDER BY id ASC
        """, (topic_filter,))
    return c.fetchall()

def ask_physics_ai(prompt, topic):
    api_key = get_groq_api_key()
    if not api_key:
        return "⚠️ `GROQ_API_KEY` not found. Add it to your Streamlit Secrets to enable AI Physics replies."

    client = Groq(api_key=api_key)
    system_prompt = (
        f"You are an expert University & A-Level Physics Tutor in a collaborative study room ({topic}). "
        "Provide clear, step-by-step derivations and explanations. "
        "Format all mathematical equations cleanly using LaTeX ($...$ for inline and $$...$$ for display equations)."
    )
    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=1500
        )
        return completion.choices[0].message.content or "⚠️ Empty response from AI."
    except Exception as e:
        return f"⚠️ AI Tutor error: {e}"

# --- SIDEBAR: STUDENT PROFILE & ROOM SELECTOR ---
with st.sidebar:
    st.title("⚛️ Study Profile")
    st.caption("Set your name and photo so classmates can recognize you.")

    display_name = st.text_input("Your Name", value="Physics Student", max_chars=30)
    student_tag = st.text_input("University / Country (Optional)", placeholder="e.g., Busitema • Uganda", max_chars=35)

    uploaded_avatar = st.file_uploader(
        "Upload Profile Picture",
        type=["png", "jpg", "jpeg"],
        help="Automatically resized to fit chat avatars."
    )

    if uploaded_avatar is not None:
        processed = process_avatar_to_base64(uploaded_avatar)
        if processed:
            st.session_state["user_avatar_b64"] = processed
        else:
            st.warning("Could not read that image file. Try another JPG or PNG.")
    elif "user_avatar_b64" not in st.session_state:
        st.session_state["user_avatar_b64"] = None

    # Live Profile Preview
    st.markdown("---")
    st.caption("Chat Preview:")
    preview_col1, preview_col2 = st.columns([1, 3])
    with preview_col1:
        if st.session_state["user_avatar_b64"]:
            st.image(base64.b64decode(st.session_state["user_avatar_b64"]), width=50)
        else:
            st.markdown("## 🧑‍🎓")
    with preview_col2:
        st.markdown(f"**{display_name.strip() or 'Anonymous Student'}**")
        if student_tag.strip():
            st.caption(student_tag.strip())

    st.markdown("---")
    room_topic = st.selectbox(
        "Study Room Channel",
        [
            "All Rooms",
            "Quantum Mechanics",
            "Solid State Physics",
            "Electromagnetism",
            "Statistical Mechanics",
            "O & A-Level Physics"
        ]
    )

    if st.button("🔄 Refresh Chat", use_container_width=True):
        st.rerun()

# --- MAIN CHAT AREA ---
st.title("🌌 University Physics Study Room")
st.caption(f"Active Channel: **{room_topic}** • Discuss derivations, share problems, or ask the AI Physics Tutor.")

messages = load_messages(room_topic)

if not messages:
    st.info("No messages in this channel yet. Introduce yourself or post a physics question below!")

for s_name, s_tag, av_b64, role, content, msg_topic, ts in messages:
    safe_topic = html.escape(msg_topic or "General Physics")
    safe_ts = html.escape(ts or "")

    if role == "assistant":
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(
                f"<div class='user-badge'>AI Physics Tutor <span class='timestamp'>{safe_ts} • {safe_topic}</span></div>",
                unsafe_allow_html=True
            )
            st.markdown(content)
    else:
        safe_name = html.escape(s_name or "Anonymous Student")
        safe_tag = f" ({html.escape(s_tag)})" if s_tag else ""
        avatar_asset = get_avatar_for_chat(av_b64)

        with st.chat_message("user", avatar=avatar_asset):
            st.markdown(
                f"<div class='user-badge'>{safe_name}{safe_tag} <span class='timestamp'>{safe_ts} • {safe_topic}</span></div>",
                unsafe_allow_html=True
            )
            st.markdown(content)

# --- CHAT INPUT & AI TOGGLE ---
ask_ai = st.checkbox("🤖 Ask AI Physics Tutor to reply immediately", value=True)
user_prompt = st.chat_input("Type a physics question, formula, or reply to classmates...")

if user_prompt and user_prompt.strip():
    clean_name = display_name.strip() or "Anonymous Student"
    clean_tag = student_tag.strip()
    active_topic = "General Physics" if room_topic == "All Rooms" else room_topic

    save_message(
        sender_name=clean_name,
        sender_tag=clean_tag,
        avatar_b64=st.session_state["user_avatar_b64"],
        role="user",
        content=user_prompt.strip(),
        topic=active_topic
    )

    if ask_ai:
        with st.spinner("Solving & verifying physics..."):
            ai_reply = ask_physics_ai(user_prompt.strip(), active_topic)
            save_message(
                sender_name="AI Physics Tutor",
                sender_tag="Verified Bot",
                avatar_b64=None,
                role="assistant",
                content=ai_reply,
                topic=active_topic
            )

    st.rerun()
