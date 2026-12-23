import base64
import io
import sqlite3
import time
import streamlit as st
from groq import Groq
from PIL import Image
import sympy as sp

st.set_page_config(
    page_title="Physics Room | Study Hub",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Database setup (physics_room-v2.db)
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

# Groq client setup
try:
    api_key = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    api_key = ""
client = Groq(api_key=api_key) if api_key else None


def compress_avatar(uploaded_file) -> str:
    img = Image.open(uploaded_file).convert("RGB").resize((96, 96))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


# Session state defaults
st.session_state.setdefault("active_tool", "AI Tutor")
st.session_state.setdefault("student_name", "Physics Learner")
st.session_state.setdefault("student_country", "Global")
st.session_state.setdefault("student_avatar", "")
st.session_state.setdefault("last_post_time", 0.0)

# Top learner profile expander
with st.expander("👤 Learner Profile (Custom Name, Country & Avatar)", expanded=False):
    p1, p2, p3 = st.columns([1.2, 1.2, 1.5])
    st.session_state.student_name = p1.text_input(
        "Display Name", value=st.session_state.student_name, max_chars=25
    )
    st.session_state.student_country = p2.text_input(
        "Country / School", value=st.session_state.student_country, max_chars=25
    )
    pic = p3.file_uploader("Profile Photo", type=["png", "jpg", "jpeg"])
    if pic is not None:
        try:
            st.session_state.student_avatar = compress_avatar(pic)
            st.success("Avatar updated!")
        except Exception as e:
            st.error(f"Could not process image: {e}")

# Split-screen layout: Study Hub (Left) + Global Chat (Right)
hub_col, chat_col = st.columns([1.85, 1.0], gap="medium")

with hub_col:
    st.markdown("### ⚛️ STUDY HUB")
    st.caption("O-Level • A-Level • University Physics Workspace")
    b1, b2, b3 = st.columns(3)
    if b1.button("🤖 AI Physics Tutor", use_container_width=True):
        st.session_state.active_tool = "AI Tutor"
    if b2.button("📝 Practice Quiz", use_container_width=True):
        st.session_state.active_tool = "Practice Quiz"
    if b3.button("🧮 SymPy Calculator", use_container_width=True):
        st.session_state.active_tool = "Calculator"

    with st.container(border=True):
        if st.session_state.active_tool == "AI Tutor":
            st.subheader("🤖 Step-by-Step AI Physics Tutor")
            syllabus = st.selectbox(
                "Syllabus Level",
                ["O-Level Physics", "A-Level Physics", "University Physics"]
            )
            question = st.text_area(
                "Enter your physics problem or concept:",
                placeholder="e.g., Derive escape velocity...",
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
                                        "content": (
                                            f"You are an expert {syllabus} tutor. "
                                            "Give clear step-by-step derivations using LaTeX ($...$ and $$...$$)."
                                        )
                                    },
                                    {"role": "user", "content": question}
                                ]
                            )
                            st.markdown(resp.choices[0].message.content)
                        except Exception as e:
                            st.error(f"AI Tutor error: {e}")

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
                                "Format strictly as:\nQUESTION: ...\nA) ...\nB) ...\nC) ...\nD) ...\n"
                                "ANSWER: <A/B/C/D>\nEXPLANATION: ..."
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
                            st.success(f"Correct! ({correct_letter})")
                        else:
                            st.error(f"Incorrect. Correct answer is {correct_letter}.")
                        st.info("ANSWER:" + parts[1])

        elif st.session_state.active_tool == "Calculator":
            st.subheader("🧮 Symbolic Physics & Algebra Calculator")
            expr_input = st.text_input("Expression", value="integrate(9.8 * t, t)")
            if st.button("Compute ⚡", use_container_width=True):
                try:
                    t, x, y, z, v, a, m, g = sp.symbols("t x y z v a m g")
                    syms = {
                        "t": t, "x": x, "y": y, "z": z,
                        "v": v, "a": a, "m": m, "g": g,
                        "integrate": sp.integrate, "diff": sp.diff,
                        "solve": sp.solve, "simplify": sp.simplify,
                        "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
                        "sqrt": sp.sqrt, "exp": sp.exp, "log": sp.log, "pi": sp.pi
                    }
                    st.latex(sp.latex(sp.sympify(expr_input, locals=syms)))
                except Exception as e:
                    st.error(f"Could not parse expression: {e}")

with chat_col:
    st.markdown("#### 🌍 Global Student Chat")
    st.info("📌 **WELCOME TO PHYSICS ROOM!** Share your attempt first and help learners worldwide.")
    filter_lvl = st.selectbox(
        "Filter", ["All Levels", "O-Level", "A-Level", "University"], label_visibility="collapsed"
    )

    with st.container(height=410, border=True):
        if filter_lvl == "All Levels":
            rows = conn.execute(
                "SELECT sender, country, avatar, level, content FROM messages ORDER BY id DESC LIMIT 35"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT sender, country, avatar, level, content FROM messages WHERE level = ? ORDER BY id DESC LIMIT 35",
                (filter_lvl,)
            ).fetchall()

        if not rows:
            st.caption("No messages yet for this filter. Start the discussion below!")
        else:
            for sender, country, avatar, lvl, content in reversed(rows):
                with st.container(border=True):
                    av_col, txt_col = st.columns([0.2, 1.0])
                    with av_col:
                        if avatar:
                            try:
                                st.image(base64.b64decode(avatar), width=32)
                            except Exception:
                                st.markdown("🧑‍🎓")
                        else:
                            st.markdown("🧑‍🎓")
                    with txt_col:
                        loc = f" ({country})" if country else ""
                        st.markdown(f"**{sender or 'Student'}**{loc} • `{lvl or 'A-Level'}`")
                        st.write(content)

    with st.form("global_chat_form", clear_on_submit=True):
        c_lvl, c_msg, c_btn = st.columns([1.2, 2.3, 1.1])
        post_lvl = c_lvl.selectbox(
