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
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
        background-color: #000000 !important;
        color: #FFFFFF !important;
    }
    [data-testid="stHeader"] {
        background-color: rgba(0, 0, 0, 0.85) !important;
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
    .stButton > button, .stDownloadButton > button, .stLinkButton > a {
        background-color: #111111 !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
        border-radius: 8px !important;
    }
    .stButton > button:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {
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
if "cbc_scenario" not in st.session_state:
    st.session_state.cbc_scenario = ""
if "cbc_grade_feedback" not in st.session_state:
    st.session_state.cbc_grade_feedback = ""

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

def generate_cbc_scenario(level: str, topic: str) -> str:
    if not client:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    prompt = (
        f"Create ONE authentic Ugandan UNEB Competency-Based Curriculum (CBC) physics scenario item for {level} "
        f"focusing on '{topic}'. Set it in a realistic Ugandan community context (e.g., school solar system, borehole, "
        "lake transport, clinic, or electrical wiring) with concrete numerical values and a clear '**Task:**' asking the "
        "student to solve and advise on the problem.\n"
        "KATEX FORMATTING RULES (STRICT):\n"
        "- Format ALL quantities, units, and equations in valid KaTeX using single-dollar $...$ for inline math "
        "and double-dollar $$...$$ for display equations.\n"
        "- Use curly braces for text units with single backslashes, e.g., $24\\,\\text{V}$, $12\\,\\text{W}$, "
        "$85\\%$, $5.2\\,\\text{hours}$, $9.8\\,\\text{m s}^{-2}$.\n"
        "- NEVER write raw words like \\text(V) or double backslashes \\\\text.\n"
        "- Do NOT include the solution yet."
    )
    try:
        res = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=900,
        )
        return to_katex(res.choices[0].message.content or "")
    except Exception as e:
        return f"⚠️ Scenario Error: `{e}`"

def grade_cbc_race(level: str, scenario: str, student_answer: str) -> str:
    if not client:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    prompt = (
        f"You are a senior UNEB Physics examiner grading a {level} CBC scenario response.\n\n"
        f"SCENARIO:\n{scenario}\n\n"
        f"STUDENT RESPONSE:\n{student_answer}\n\n"
        "Grade the student strictly out of 10 marks using the UNEB RACE rubric:\n"
        "- **R — Reason (2 marks):** Correct physics principle/law identified.\n"
        "- **A — Application (2 marks):** Principle linked to the real-world scenario.\n"
        "- **C — Calculation (4 marks):** Correct formula, substitution, arithmetic, and SI units.\n"
        "- **E — Evaluation (2 marks):** Practical decision, safety advice, or recommendation.\n\n"
        "KATEX FORMATTING RULES:\n"
        "- Render ALL formulas, numbers with units, and equations in valid KaTeX using $...$ for inline math "
