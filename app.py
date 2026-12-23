import base64, io, sqlite3, time
import streamlit as st
from groq import Groq
from PIL import Image
import sympy as sp

st.set_page_config(page_title="Physics Room | Study Hub", page_icon="⚛️", layout="wide", initial_sidebar_state="collapsed")

conn = sqlite3.connect("physics_room-v2.db", check_same_thread=False)
conn.execute("""CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT DEFAULT 'user',
    sender TEXT DEFAULT 'Student', country TEXT DEFAULT '',
    avatar TEXT DEFAULT '', level TEXT DEFAULT 'A-Level', content TEXT NOT NULL
)""")
cols = [r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()]
for c, d in [("role", "TEXT DEFAULT 'user'"), ("sender", "TEXT DEFAULT 'Student'"), ("country", "TEXT DEFAULT ''"), ("avatar", "TEXT DEFAULT ''"), ("level", "TEXT DEFAULT 'A-Level'")]:
    if c not in cols:
        conn.execute(f"ALTER TABLE messages ADD COLUMN {c} {d}")
conn.commit()

try:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
except Exception:
    client = None

def compress_avatar(f):
    img = Image.open(f).convert("RGB").resize((96, 96))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("utf-8")

st.session_state.setdefault("tool", "AI Tutor")
st.session_state.setdefault("name", "Physics Learner")
st.session_state.setdefault("country", "Global")
st.session_state.setdefault("avatar", "")
st.session_state.setdefault("last_post", 0.0)

with st.expander("👤 Learner Profile (Name, Country & Avatar)", expanded=False):
    p1, p2, p3 = st.columns([1.2, 1.2, 1.5])
    st.session_state.name = p1.text_input("Display Name", value=st.session_state.name, max_chars=25)
    st.session_state.country = p2.text_input("Country / School", value=st.session_state.country, max_chars=25)
    pic = p3.file_uploader("Profile Photo", type=["png", "jpg", "jpeg"])
    if pic is not None:
        st.session_state.avatar = compress_avatar(pic)
        st.success("Avatar updated!")

hub_col, chat_col = st.columns([1.85, 1.0], gap="medium")

with hub_col:
    st.markdown("### ⚛️ STUDY HUB")
    st.caption("O-Level • A-Level • University Physics Workspace")
    b1, b2, b3 = st.columns(3)
    if b1.button("🤖 AI Physics Tutor", use_container_width=True):
        st.session_state.tool = "AI Tutor"
    if b2.button("📝 Practice Quiz", use_container_width=True):
        st.session_state.tool = "Practice Quiz"
    if b3.button("🧮 SymPy Calculator", use_container_width=True):
        st.session_state.tool = "Calculator"

    with st.container(border=True):
        if st.session_state.tool == "AI Tutor":
            st.subheader("🤖 Step-by-Step AI Physics Tutor")
            lvl = st.selectbox("Syllabus", ["O-Level Physics", "A-Level Physics", "University Physics"])
            q = st.text_area("Enter your physics problem:", placeholder="e.g., Derive escape velocity...", height=100)
            if st.button("Solve with LaTeX ✨", use_container_width=True) and q.strip():
                if not client:
                    st.error("Missing GROQ_API_KEY in Streamlit Secrets.")
                else:
                    with st.spinner("Solving..."):
                        r = client.chat.completions.create(
                            model="openai/gpt-oss-120b",
                            messages=[{"role": "system", "content": f"Expert {lvl} tutor. Use clear LaTeX ($...$ and $$...$$)."}, {"role": "user", "content": q}]
                        )
                        st.markdown(r.choices[0].message.content)

        elif st.session_state.tool == "Practice Quiz":
            st.subheader("📝 Auto-Graded Physics Quiz")
            ql = st.selectbox("Level", ["O-Level", "A-Level", "University"], key="ql")
            qt = st.text_input("Topic", value="Mechanics & Kinematics")
            if st.button("New Question 🎯", use_container_width=True) and client:
                with st.spinner("Generating..."):
                    prompt = f"Create 1 MCQ for {ql} physics on {qt}. Format strictly:\nQUESTION: ...\nA) ...\nB) ...\nC) ...\nD) ...\nANSWER: <A/B/C/D>\nEXPLANATION: ..."
                    st.session_state.quiz = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}]).choices[0].message.content
            if "quiz" in st.session_state:
                parts = st.session_state.quiz.split("ANSWER:")
                st.markdown(parts[0])
                ans = st.radio("Your Choice:", ["A", "B", "C", "D"], horizontal=True)
                if st.button("Check Answer ✅") and len(parts) > 1 and parts[1].strip():
                    ans_text = parts[1].strip()
                    correct = ans_text[0].upper()
                    st.success(f"Correct! ({correct})") if ans == correct else st.error(f"Incorrect. Answer is {correct}.")
                    st.info("ANSWER: " + ans_text)

        elif st.session_state.tool == "Calculator":
            st.subheader("🧮 Symbolic Physics Calculator")
            expr = st.text_input("Expression", value="integrate(9.8 * t, t)")
            if st.button("Compute ⚡", use_container_width=True):
                try:
                    t, x, y, z, v, a, m, g = sp.symbols("t x y z v a m g")
                    syms = {"t": t, "x": x, "y": y, "z": z, "v": v, "a": a, "m": m, "g": g, "integrate": sp.integrate, "diff": sp.diff, "solve": sp.solve, "simplify": sp.simplify, "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "sqrt": sp.sqrt, "pi": sp.pi}
                    st.latex(sp.latex(sp.sympify(expr, locals=syms)))
                except Exception as e:
                    st.error(f"Invalid expression: {e}")

with chat_col:
    st.markdown("#### 🌍 Global Student Chat")
    st.info("📌 **WELCOME!** Share your attempt first and help learners worldwide.")
    flt = st.selectbox("Filter", ["All Levels", "O-Level", "A-Level", "University"], label_visibility="collapsed")
    with st.container(height=400, border=True):
        rows = conn.execute("SELECT sender, country, avatar, level, content FROM messages ORDER BY id DESC LIMIT 35").fetchall() if flt == "All Levels" else conn.execute("SELECT sender, country, avatar, level, content FROM messages WHERE level = ? ORDER BY id DESC LIMIT 35", (flt,)).fetchall()
        if not rows:
            st.caption("No messages yet. Start the discussion below!")
        for sender, country, avatar, lvl, content in reversed(rows):
            with st.container(border=True):
                c1, c2 = st.columns([0.2, 1.0])
                if avatar:
                    c1.image(base64.b64decode(avatar), width=32)
                else:
                    c1.markdown("🧑‍🎓")
                loc = f" ({country})" if country else ""
                c2.markdown(f"**{sender}**{loc} • `{lvl}`")
                c2.write(content)

    with st.form("chat_form", clear_on_submit=True):
        c_lvl, c_msg, c_btn = st.columns([1.2, 2.3, 1.1])
        post_lvl = c_lvl.selectbox("Tag", ["O-Level", "A-Level", "University"], label_visibility="collapsed")
        msg = c_msg.text_input("Message", placeholder="Message Physics Room...", label_visibility="collapsed")
        sent = c_btn.form_submit_button("Send", use_container_width=True)
    if sent and msg.strip():
        if time.time() - st.session_state.last_post < 5:
            st.warning("Wait 5 seconds between messages.")
        else:
            conn.execute("INSERT INTO messages (role, sender, country, avatar, level, content) VALUES (?, ?, ?, ?, ?, ?)", ("user", st.session_state.name.strip() or "Student", st.session_state.country.strip(), st.session_state.avatar, post_lvl, msg.strip()))
            conn.commit()
            st.session_state.last_post = time.time()
            st.rerun()
