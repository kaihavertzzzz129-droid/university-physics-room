import base64, io, sqlite3, time, uuid
import streamlit as st
from groq import Groq
from PIL import Image
from pypdf import PdfReader

st.set_page_config(page_title="Physics Room", page_icon="⚛️", layout="wide", initial_sidebar_state="collapsed")
st.markdown("<style>.stApp{background-color:#000000;color:#FFFFFF;} header[data-testid='stHeader']{background-color:#000000;} section[data-testid='stSidebar']{background-color:#0A0A0A;}</style>", unsafe_allow_html=True)

conn = sqlite3.connect("physics_room-v2.db", check_same_thread=False)
conn.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT DEFAULT 'user', sender TEXT DEFAULT 'Student', country TEXT DEFAULT '', avatar TEXT DEFAULT '', level TEXT DEFAULT 'A-Level', content TEXT NOT NULL)")
cols = [r[1] for r in conn.execute("PRAGMA table_info(messages)").fetchall()]
for c, d in [("role", "TEXT DEFAULT 'user'"), ("sender", "TEXT DEFAULT 'Student'"), ("country", "TEXT DEFAULT ''"), ("avatar", "TEXT DEFAULT ''"), ("level", "TEXT DEFAULT 'A-Level'")]:
    if c not in cols:
        conn.execute(f"ALTER TABLE messages ADD COLUMN {c} {d}")
conn.commit()

try:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
except Exception:
    client = None

def to_katex(text: str) -> str:
    return text.replace("\\\\", "\\").replace("\\[", "$$").replace("\\]", "$$").replace("\\(", "$").replace("\\)", "$")

def compress_img(f, size=(96, 96)) -> str:
    img = Image.open(f).convert("RGB").resize(size)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def decode_avatar(b64_str: str):
    if not b64_str:
        return "🧑‍🎓"
    try:
        return Image.open(io.BytesIO(base64.b64decode(b64_str)))
    except Exception:
        return "🧑‍🎓"

def extract_pdf(f) -> str:
    try:
        reader = PdfReader(f)
        return "\n".join(page.extract_text() or "" for page in reader.pages[:4])[:3500]
    except Exception:
        return ""

for k, v in [("sid", str(uuid.uuid4())), ("private_msgs", []), ("active_note", ""), ("note_title", "physics_notes"), ("quiz_raw", ""), ("reg_step", 1), ("name", ""), ("country", ""), ("user_lvl", "A-Level"), ("avatar", ""), ("last_post", 0.0)]:
    st.session_state.setdefault(k, v)

UNDERGRAD_COURSES = [
    "Y1: Classical Mechanics & Properties of Matter", "Y1: Vibrations, Waves & Geometrical Optics", "Y1: Electricity & Magnetism",
    "Y1: Thermal Physics & Kinetic Theory", "Y1: Mathematical Methods for Physics I", "Y1: Experimental Physics & Error Analysis",
    "Y2: Electrodynamics (Maxwell's Equations)", "Y2: Quantum Mechanics I", "Y2: Thermodynamics & Statistical Mechanics",
    "Y2: Electronics & Semiconductor Devices", "Y2: Mathematical Methods for Physics II", "Y2: Atomic & Molecular Physics",
    "Y3: Quantum Mechanics II", "Y3: Solid State Physics I (Crystal & Free Electron)", "Y3: Solid State Physics II (Band Theory & Superconductivity)",
    "Y3: Nuclear & Particle Physics", "Y3: Classical & Lagrangian Mechanics", "Y3: Physical Optics, Lasers & Photonics",
    "Y3: Geophysics, Atmospheric & Space Physics", "Y3: Computational & Numerical Physics"
]
TEXTBOOKS = {
    "O-Level": ["Nelkon & Parker — Ordinary Level Physics", "A.F. Abbott — Ordinary Level Physics", "NCDC Uganda O-Level Physics"],
    "A-Level": ["Nelkon & Parker — Advanced Level Physics", "Muncaster — A-Level Physics", "Tom Duncan — Advanced Physics"],
    "University": ["Halliday & Resnick — Fundamentals of Physics", "David J. Griffiths — Electrodynamics", "David J. Griffiths — Quantum Mechanics", "Charles Kittel — Solid State Physics", "Herbert Goldstein — Classical Mechanics", "Frederick Reif — Statistical & Thermal Physics", "Boylestad — Electronic Devices & Circuits"]
}
KATEX_RULE = "Format ALL math equations strictly in KaTeX using $...$ for inline and $$...$$ for block equations. Never use \\[ or \\( or double backslashes."

with st.sidebar:
    st.markdown("## ⚛️ Physics Room")
    page = st.radio("Navigate", ["⚛️ Hello Physicist (Private)", "🌍 Global Chatroom"])
    st.divider()
    study_lvl = st.selectbox("🎯 Study Level", ["O-Level", "A-Level", "University"])
    u_course = st.selectbox("🎓 University Courses", UNDERGRAD_COURSES)
    if st.button("📖 Study Course Notes", use_container_width=True) and client:
        with st.spinner("Deriving course notes..."):
            p = f"Write structured undergraduate physics lecture notes on '{u_course}'. {KATEX_RULE} Include core principles, step-by-step derivations, a worked example, and OpenStax / MIT OCW reading links."
            st.session_state.active_note = to_katex(client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": p}]).choices[0].message.content)
            st.session_state.note_title = u_course.split(":")[0].strip()
    tb_lvl = st.selectbox("📚 Textbook Level", ["O-Level", "A-Level", "University"])
    tb_book = st.selectbox("Textbook & Topic", TEXTBOOKS[tb_lvl])
    if st.button("📚 Load Textbook Summary", use_container_width=True) and client:
        with st.spinner("Compiling textbook notes..."):
            p = f"Summarize key chapters, formulas, derivations, and reading guide from '{tb_book}' for {tb_lvl} physics students. {KATEX_RULE}"
            st.session_state.active_note = to_katex(client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": p}]).choices[0].message.content)
            st.session_state.note_title = tb_lvl + "_Textbook_Summary"
    if st.button("📝 Generate Practice Quiz", use_container_width=True) and client:
        with st.spinner("Creating KaTeX quiz..."):
            topic_ref = u_course if study_lvl == "University" else f"{study_lvl} Core Physics"
            qp = f"Create 1 MCQ for {study_lvl} physics on {topic_ref}. {KATEX_RULE} Format strictly:\nQUESTION: ...\nA) ...\nB) ...\nC) ...\nD) ...\nANSWER: <A/B/C/D>\nEXPLANATION: ..."
            st.session_state.quiz_raw = to_katex(client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": qp}]).choices[0].message.content)
    st.divider()
    if st.button("🗑️ Clear Private Chat", use_container_width=True):
        st.session_state.private_msgs, st.session_state.active_note, st.session_state.quiz_raw = [], "", ""
        st.rerun()

if page == "⚛️ Hello Physicist (Private)":
    st.markdown("# ⚛️ Hello Physicist")
    st.caption(f"🔒 Private Workspace ({study_lvl}) — Stays strictly on your phone.")
    if st.session_state.active_note:
        with st.container(border=True):
            st.markdown(st.session_state.active_note)
            d1, d2 = st.columns([2, 1])
            d1.download_button("⬇️ Download Notes", data=st.session_state.active_note, file_name=f"{st.session_state.note_title}.md", mime="text/markdown", use_container_width=True)
            if d2.button("Close ✖", use_container_width=True):
                st.session_state.active_note = ""
                st.rerun()
    if st.session_state.quiz_raw:
        with st.container(border=True):
            st.subheader("📝 Auto-Graded KaTeX Quiz")
            parts = st.session_state.quiz_raw.split("ANSWER:")
            st.markdown(parts[0])
            ans = st.radio("Your Choice:", ["A", "B", "C", "D"], horizontal=True)
            q1, q2 = st.columns([2, 1])
            if q1.button("Check Answer ✅", use_container_width=True) and len(parts) > 1 and parts[1].strip():
                ans_text = parts[1].strip()
                correct = ans_text[0].upper()
                st.success(f"Correct! ({correct})") if ans == correct else st.error(f"Incorrect. Answer is {correct}.")
                st.info("ANSWER: " + ans_text)
            if q2.button("Close ✖", use_container_width=True):
                st.session_state.quiz_raw = ""
                st.rerun()
    for m in st.session_state.private_msgs:
        with st.chat_message(m["role"], avatar="⚛️" if m["role"] == "assistant" else "🧑‍🎓"):
            st.markdown(to_katex(m["content"]))
    plus_col, bar_col = st.columns([0.12, 0.88])
    with plus_col.popover("➕", use_container_width=True):
        up_pdf = st.file_uploader("📄 Upload PDF", type=["pdf"], key="priv_pdf")
        up_img = st.file_uploader("🖼️ Upload Photo", type=["png", "jpg", "jpeg"], key="priv_img")
        eq_hint = st.text_input("🔣 KaTeX Formula", placeholder=r"e.g., E = mc^2", key="priv_eq")
    user_q = bar_col.chat_input(f"Ask a private {study_lvl} physics question...")
    if user_q:
        extra = (f"\n\n[PDF]:\n{extract_pdf(up_pdf)}" if up_pdf else "") + (f"\n\n[Image: {up_img.name}]" if up_img else "") + (f"\n\n$${eq_hint.strip()}$$" if eq_hint.strip() else "")
        full_q = to_katex(user_q + extra)
        st.session_state.private_msgs.append({"role": "user", "content": full_q})
        with st.chat_message("user", avatar="🧑‍🎓"):
            st.markdown(full_q)
            if up_img: st.image(up_img, width=220)
        if client:
            with st.chat_message("assistant", avatar="⚛️"):
                with st.spinner("Deriving KaTeX solution..."):
                    msgs = [{"role": "system", "content": f"Expert {study_lvl} physics tutor. {KATEX_RULE}"}] + st.session_state.private_msgs[-6:]
                    ans = to_katex(client.chat.completions.create(model="openai/gpt-oss-120b", messages=msgs).choices[0].message.content)
                    st.markdown(ans)
                    st.session_state.private_msgs.append({"role": "assistant", "content": ans})
else:
    st.markdown("# 🌍 Global Physicist Chatroom")
    st.caption("Collaborative peer room with on-demand KaTeX AI Tutor verification.")
    if st.session_state.reg_step < 4:
        with st.container(border=True):
            st.subheader(f"🪪 Registration — Step {st.session_state.reg_step} of 3")
            st.progress(st.session_state.reg_step / 3)
            if st.session_state.reg_step == 1:
