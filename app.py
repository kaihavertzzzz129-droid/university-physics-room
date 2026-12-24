import os
import re
import streamlit as st
import sympy as sp
from groq import Groq
from chat_room import render_chat_room
from physics_data import (
    COURSES,
    TEXTBOOKS,
    UNEB_CBC_PAPERS,
    extract_pdf_text,
    init_db,
    to_katex,
)

# Page Config
st.set_page_config(
    page_title="Physics Room | AI Tutor & Global Study Hub",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Pure-Black (#000000) Dark Mode & Mobile-Friendly Styling
st.markdown(
    """
    <style>
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stSidebar"] {
            background-color: #000000 !important;
            color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid #222222 !important;
        }
        .stChatMessage {
            background-color: #0A0A0A !important;
            border: 1px solid #1E1E1E !important;
            border-radius: 12px !important;
            padding: 12px !important;
        }
        .stButton>button {
            background-color: #111111 !important;
            color: #FFFFFF !important;
            border: 1px solid #333333 !important;
            border-radius: 8px !important;
        }
        .stButton>button:hover {
            border-color: #FFFFFF !important;
            background-color: #1A1A1A !important;
        }
        div[data-testid="stExpander"] {
            background-color: #080808 !important;
            border: 1px solid #222222 !important;
            border-radius: 8px !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize SQLite
init_db()


def get_groq_client():
    """Safely retrieve Groq API key from Streamlit secrets or environment."""
    api_key = None
    try:
        api_key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        api_key = None
    if not api_key:
        api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


def ask_groq(prompt: str, level: str = "University", history=None) -> str:
    """Query Groq openai/gpt-oss-120b with strict KaTeX formatting."""
    client = get_groq_client()
    if client is None:
        return "⚠️ **Missing `GROQ_API_KEY`**: Add your Groq API key in Streamlit Cloud Secrets (`GROQ_API_KEY = 'gsk_...'`)."

    system_msg = (
        f"You are Physics Room AI, an expert physics tutor for {level} students. "
        "Provide clear, rigorous, step-by-step physics explanations. "
        "Format ALL inline math with single dollar signs ($...$) and ALL display equations with double dollar signs ($$...$$). "
        "Never use \\( \\) or \\[ \\]. If grading a Ugandan UNEB Competency-Based Curriculum (CBC) scenario, "
        "evaluate Relevance, Accuracy, Coherence, and Excellence (RACE)."
    )

    messages = [{"role": "system", "content": system_msg}]
    if history:
        for m in history[-8:]:
            messages.append({"role": m["role"], "content": m["content"]})
    messages.append({"role": "user", "content": prompt})

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            temperature=0.3,
            max_tokens=2048,
        )
        return to_katex(completion.choices[0].message.content)
    except Exception as e:
        return f"⚠️ **AI Connection Error**: `{e}`"


# Session State Initialization (100% Phone-Private Workspace)
if "private_chat" not in st.session_state:
    st.session_state.private_chat = []
if "study_level" not in st.session_state:
    st.session_state.study_level = "University"
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "priv_attached_pdf" not in st.session_state:
    st.session_state.priv_attached_pdf = ""
if "priv_attached_eq" not in st.session_state:
    st.session_state.priv_attached_eq = ""
if "queued_prompt" not in st.session_state:
    st.session_state.queued_prompt = ""

# ==========================================
# 3-DASH (☰) SIDEBAR NAVIGATION & TOOLS
# ==========================================
with st.sidebar:
    st.markdown("## ☰ Physics Room")
    page = st.radio(
        "Workspace",
        ["⚛️ Hello Physicist (Private)", "🌍 Global Physicist Chatroom"],
        label_visibility="collapsed",
    )

    st.divider()

    # 1. Study Level Selector
    st.session_state.study_level = st.selectbox(
        "🎓 Study Level",
        ["O-Level", "A-Level", "University"],
        index=["O-Level", "A-Level", "University"].index(st.session_state.study_level),
    )

    # 2. University Courses (Y1 - Y3)
    with st.expander("🏛️ University Courses (Y1–Y3)"):
        for yr, course_list in COURSES.items():
            st.markdown(f"**{yr}**")
            for course in course_list:
                if st.button(course, key=f"btn_{course}", use_container_width=True):
                    st.session_state.queued_prompt = (
                        f"Give me a structured revision overview, core equations in KaTeX, and 2 practice problems for **{course}**."
                    )
                    st.rerun()

    # 3. Textbooks by Level
    with st.expander("📚 Textbooks by Level"):
        selected_books = TEXTBOOKS.get(st.session_state.study_level, [])
        for book in selected_books:
            st.markdown(f"- {book}")

    # 4. UNEB CBC Past Papers (O-Level & A-Level)
    with st.expander("📜 UNEB CBC Past Papers"):
        uneb_level = st.radio(
            "Select UNEB Level",
            list(UNEB_CBC_PAPERS.keys()),
            key="uneb_cbc_selector",
        )
        uneb_info = UNEB_CBC_PAPERS[uneb_level]

        for p_idx, paper in enumerate(uneb_info["papers"]):
            st.markdown(f"**{paper['code']}**")
            st.caption(paper["structure"])
            btn_label = f"Practice {paper['code'].split('—')[0].strip()} Scenario"
            if st.button(btn_label, key=f"uneb_btn_{uneb_level}_{p_idx}", use_container_width=True):
                st.session_state.queued_prompt = (
                    f"Present this UNEB CBC Physics scenario and guide me step-by-step using the UNEB RACE scoring grid "
                    f"(Relevance, Accuracy, Coherence, Excellence):\n\n{paper['sample_prompt']}"
                )
                st.rerun()

        st.markdown("**Free Past Paper Archives:**")
        for label, url in uneb_info["links"]:
            st.markdown(f"- [{label}]({url})")
        st.caption("Tip: Download any PDF above and upload it via ➕ in chat to solve it step-by-step.")

    # 5. Auto-Graded Practice Quiz Generator
    with st.expander("📝 Practice Quiz Generator"):
        quiz_topic = st.text_input(
            "Topic",
            placeholder="e.g., Quantum Wells, Projectile Motion",
            key="quiz_topic_input",
        )
        if st.button("Generate 3-Question KaTeX Quiz", use_container_width=True):
            topic_str = quiz_topic.strip() or f"{st.session_state.study_level} Core Physics"
            quiz_prompt = (
                f"Create a 3-question multiple-choice quiz on '{topic_str}' for {st.session_state.study_level} students. "
                "Format strictly as:\n"
                "Q1: <question with KaTeX>\nA) ...\nB) ...\nC) ...\nD) ...\nANSWER: <A/B/C/D>\nEXPLANATION: <brief KaTeX solution>\n"
                "Repeat for Q2 and Q3."
            )
            with st.spinner("Generating KaTeX quiz..."):
                raw_quiz = ask_groq(quiz_prompt, level=st.session_state.study_level)
            st.session_state.quiz_data = raw_quiz
            st.rerun()

    # 6. Clear Private Chat
    st.divider()
    if st.button("🗑️ Clear Private Chat", use_container_width=True):
        st.session_state.private_chat = []
        st.session_state.quiz_data = None
        st.rerun()

# ==========================================
# PAGE ROUTING
# ==========================================
if page == "🌍 Global Physicist Chatroom":
    render_chat_room(ask_groq)

else:
    # PAGE 1: ⚛️ Hello Physicist (100% Phone-Private Workspace)
    st.markdown("## ⚛️ Hello Physicist")
    st.caption(
        f"100% Private Session Workspace · Level: **{st.session_state.study_level}** · All math rendered in KaTeX"
    )

    # Download Private Notes as .md
    if st.session_state.private_chat:
        md_lines = [f"# Physics Room Study Notes ({st.session_state.study_level})\n"]
        for entry in st.session_state.private_chat:
            role_label = "Physicist" if entry["role"] == "user" else "Physics Room AI"
            md_lines.append(f"### {role_label}\n{entry['content']}\n")
        st.download_button(
            label="📥 Download Offline Notes (.md)",
            data="\n".join(md_lines),
            file_name="physics_room_notes.md",
            mime="text/markdown",
        )

    # Display Auto-Graded KaTeX Quiz if generated
    if st.session_state.quiz_data:
        with st.container(border=True):
            st.markdown("### 📝 Auto-Graded KaTeX Practice Quiz")
            blocks = [
                b.strip()
                for b in re.split(r"\n(?=Q\d+:)", st.session_state.quiz_data.strip())
                if b.strip()
            ]
            user_answers = {}
            parsed_questions = []

            for blk in blocks:
                lines = [l.strip() for l in blk.splitlines() if l.strip()]
                if len(lines) >= 6:
                    q_text = lines[0]
                    options = [l for l in lines[1:5] if l[:2] in ("A)", "B)", "C)", "D)")]
                    ans_line = next((l for l in lines if l.startswith("ANSWER:")), "ANSWER: A")
                    exp_line = next((l for l in lines if l.startswith("EXPLANATION:")), "")
                    correct_letter = ans_line.replace("ANSWER:", "").strip()[:1]
                    if len(options) == 4:
                        parsed_questions.append((q_text, options, correct_letter, exp_line))

