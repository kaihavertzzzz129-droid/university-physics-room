import os
import re
import streamlit as st
from groq import Groq
import sympy as sp

from physics_data import (
    init_db,
    to_katex,
    compress_image,
    extract_pdf_text,
    plot_physics_function,
    plot_uneb_practical,
    COURSES,
    TEXTBOOKS,
    LEVEL_NOTES,
    UNEB_CBC_PAPERS,
)
from chat_room import render_global_chatroom

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Physics Room | Global AI Physics Tutor",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- PURE BLACK OLED THEME & KATEX CSS ---
st.markdown(
    """
    <style>
    html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"],
    [data-testid="stSidebar"], [data-testid="stBottom"], .stApp {
        background-color: #000000 !important;
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] {
        border-right: 1px solid #222222 !important;
    }
    .stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"],
    [data-testid="stChatInput"] textarea {
        background-color: #0D0D0D !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
        border-radius: 10px !important;
    }
    .stButton > button, .stDownloadButton > button {
        background-color: #111111 !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
        border-radius: 8px !important;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        border-color: #00E5FF !important;
        color: #00E5FF !important;
    }
    .katex, .katex-display {
        color: #FFFFFF !important;
        overflow-x: auto;
    }
    .hero-box {
        background: #080808;
        border: 1px solid #222222;
        border-radius: 14px;
        padding: 18px 22px;
        margin-bottom: 14px;
    }
    .hero-title {
        font-size: 1.65rem;
        font-weight: 800;
        color: #FFFFFF;
        margin: 0 0 4px 0;
    }
    .hero-sub {
        color: #BBBBBB;
        font-size: 0.95rem;
        margin: 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- INIT DB & GROQ CLIENT ---
init_db()

api_key = None
try:
    api_key = st.secrets.get("GROQ_API_KEY")
except Exception:
    api_key = None
if not api_key:
    api_key = os.environ.get("GROQ_API_KEY")

client = Groq(api_key=api_key) if api_key else None

# --- SESSION STATE DEFAULTS ---
if "private_messages" not in st.session_state:
    st.session_state.private_messages = []
if "study_level" not in st.session_state:
    st.session_state.study_level = "University (BSc Physics)"
if "active_course" not in st.session_state:
    st.session_state.active_course = "General Physics (All Topics)"
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "quiz_answers" not in st.session_state:
    st.session_state.quiz_answers = {}
if "quiz_submitted" not in st.session_state:
    st.session_state.quiz_submitted = False
if "attached_text" not in st.session_state:
    st.session_state.attached_text = ""
if "attached_image_b64" not in st.session_state:
    st.session_state.attached_image_b64 = None
if "attached_name" not in st.session_state:
    st.session_state.attached_name = ""


def ask_groq_physics(prompt_text: str, image_b64: str = None) -> str:
    if not client:
        return "⚠️ `GROQ_API_KEY` is missing in Streamlit Secrets. Add it in **Settings → Secrets** to enable AI tutoring."

    system_msg = (
        f"You are Physics Room AI, an expert physics tutor for {st.session_state.study_level} "
        f"(Focus: {st.session_state.active_course}). "
        "Give clear, rigorous step-by-step derivations, state SI units, and format ALL math in valid LaTeX "
        "using $...$ for inline math and $$...$$ for display equations. "
        "For Ugandan UNEB CBC scenario questions, structure answers clearly using RACE (Reason, Application, Calculation, Evaluation)."
    )

    try:
        if image_b64:
            completion = client.chat.completions.create(
                model="qwen/qwen3.8-27b",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"{system_msg}\n\nStudent Question:\n{prompt_text}"},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                            },
                        ],
                    }
                ],
                temperature=0.3,
                max_tokens=2048,
            )
        else:
            history = [{"role": "system", "content": system_msg}]
            for m in st.session_state.private_messages[-6:]:
                history.append({"role": m["role"], "content": m["content"]})
            history.append({"role": "user", "content": prompt_text})

            completion = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=history,
                temperature=0.3,
                max_tokens=2048,
            )
        raw = completion.choices[0].message.content or ""
        return to_katex(raw)
    except Exception as e:
        return f"⚠️ AI Error: `{e}`"


def generate_practice_quiz(level: str, topic: str):
    if not client:
        st.error("Missing `GROQ_API_KEY` in Streamlit Secrets.")
        return
    quiz_prompt = (
        f"Generate 3 multiple-choice physics questions for {level} on '{topic}'. "
        "Use strict plain formatting with NO extra intro text:\n"
        "Q1: <question with $LaTeX$>\n"
        "A) <option>\nB) <option>\nC) <option>\nD) <option>\n"
        "ANS: <A/B/C/D>\n"
        "EXP: <short explanation with $LaTeX$>\n"
        "Repeat for Q2 and Q3."
    )
    try:
        res = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": quiz_prompt}],
            temperature=0.4,
            max_tokens=1500,
        )
        text = to_katex(res.choices[0].message.content or "")
        blocks = re.split(r"\n(?=Q\d+:)", text.strip())
        parsed = []
        for b in blocks:
            q_match = re.search(r"Q\d+:\s*(.+)", b)
            opts = re.findall(r"^([A-D]\)\s*.+)$", b, re.MULTILINE)
            ans_match = re.search(r"ANS:\s*([A-D])", b)
            exp_match = re.search(r"EXP:\s*(.+)", b, re.DOTALL)
            if q_match and len(opts) == 4 and ans_match:
                parsed.append(
                    {
                        "question": q_match.group(1).strip(),
                        "options": [o.strip() for o in opts],
                        "answer": ans_match.group(1).strip(),
                        "explanation": exp_match.group(1).strip() if exp_match else "",
                    }
                )
        if parsed:
            st.session_state.quiz_data = parsed
            st.session_state.quiz_answers = {}
            st.session_state.quiz_submitted = False
        else:
            st.warning("Could not parse quiz format. Try generating again.")
    except Exception as e:
        st.error(f"Quiz generation failed: {e}")


# --- SIDEBAR (☰ MENU) ---
with st.sidebar:
    st.markdown("## ⚛️ Physics Room")
    page_choice = st.radio(
        "Workspace",
        ["⚛️ Hello Physicist (Private)", "🌍 Global Physicist Chatroom"],
        label_visibility="collapsed",
    )
    st.divider()

    st.session_state.study_level = st.selectbox(
        "🎓 Study Level",
        [
            "O-Level (UCE Physics 535)",
            "A-Level (UACE Physics P510)",
            "University (BSc Physics)",
        ],
        index=2,
    )

    if "University" in st.session_state.study_level:
        st.session_state.active_course = st.selectbox(
            "📚 University Course (Y1–Y3)",
            ["General Physics (All Topics)"] + list(COURSES.keys()),
        )
        if st.session_state.active_course in COURSES:
            st.caption(COURSES[st.session_state.active_course])
    else:
        st.session_state.active_course = st.session_state.study_level

    st.divider()

    with st.expander("📥 Syllabus Notes (.md) & Preview"):
        note_level = st.selectbox("Select Notes Level", list(LEVEL_NOTES.keys()), key="note_lvl")
        note_content = LEVEL_NOTES[note_level]
        st.download_button(
            label=f"⬇️ Download {note_level} Notes (.md)",
            data=note_content,
            file_name=f"{note_level.lower().replace(' ', '_')}_notes.md",
            mime="text/markdown",
            use_container_width=True,
        )
        if st.checkbox("👁️ Preview Notes In-App", key="preview_notes_chk"):
            st.markdown(to_katex(note_content))

    with st.expander("📖 Recommended Textbooks"):
        for tb in TEXTBOOKS.get(st.session_state.study_level, []):
            st.markdown(f"- {tb}")

    with st.expander("🇺🇬 UNEB CBC Past Papers & RACE"):
        for paper_code, details in UNEB_CBC_PAPERS.items():
            st.markdown(f"**{paper_code}**")
            st.caption(details)

    with st.expander("📝 Auto-Graded Practice Quiz"):
        quiz_topic = st.text_input("Quiz Topic", value="Mechanics & Electromagnetism")
        if st.button("⚡ Generate 3-Question Quiz", use_container_width=True):
            with st.spinner("Building KaTeX quiz..."):
                generate_practice_quiz(st.session_state.study_level, quiz_topic)

    st.divider()
    if st.session_state.private_messages:
        md_export = "\n\n".join(
            [f"### {m['role'].upper()}\n{m['content']}" for m in st.session_state.private_messages]
        )
        st.download_button(
            "💾 Export Private Chat (.md)",
            data=md_export,
            file_name="physics_room_session.md",
            mime="text/markdown",
            use_container_width=True,
        )

