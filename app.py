import json
import os
import re
import streamlit as st
import sympy as sp
from groq import Groq
from chat_room import render_chat_room
from physics_data import (
    COURSES,
    LEVEL_NOTES,
    TEXTBOOKS,
    UNEB_CBC_PAPERS,
    encode_chat_image,
    extract_pdf_text,
    init_db,
    plot_physics_function,
    plot_uneb_practical,
    to_katex,
)

# Page Config
st.set_page_config(
    page_title="Physics Room | AI Tutor & Global Study Hub",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Pure-Black (#000000) Dark Mode & High-Contrast Mobile Styling
st.markdown(
    """
    <style>
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stBottom"] {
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
        .stButton>button, [data-testid="stPopover"]>button, [data-testid="stDownloadButton"]>button {
            background-color: #111111 !important;
            color: #FFFFFF !important;
            border: 1px solid #333333 !important;
            border-radius: 8px !important;
        }
        .stButton>button:hover, [data-testid="stPopover"]>button:hover, [data-testid="stDownloadButton"]>button:hover {
            border-color: #FFFFFF !important;
            background-color: #1A1A1A !important;
        }
        .stTextInput input, [data-testid="stChatInput"] textarea {
            background-color: #0D0D0D !important;
            color: #FFFFFF !important;
            border: 1px solid #333333 !important;
            border-radius: 10px !important;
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


def ask_groq(prompt: str, level: str = "University", history=None, image_b64: str = None) -> str:
    """Query Groq openai/gpt-oss-120b (or qwen/qwen3.8-27b when an image is attached)."""
    client = get_groq_client()
    if client is None:
        return "⚠️ **Missing `GROQ_API_KEY`**: Add your Groq API key in Streamlit Cloud Secrets (`GROQ_API_KEY = 'gsk_...'`)."

    dbl = chr(36) * 2
    sng = chr(36)
    system_msg = (
        f"You are Physics Room AI, an expert physics tutor for {level} students. "
        "Provide clear, rigorous, step-by-step physics explanations. "
        f"Format ALL inline math with single dollar signs ({sng}...{sng}) and ALL display equations with double dollar signs ({dbl}...{dbl}). "
        "Never use \\( \\) or \\[ \\]. If grading a Ugandan UNEB Competency-Based Curriculum (CBC) scenario, "
        "evaluate Relevance, Accuracy, Coherence, and Excellence (RACE)."
    )

    messages = [{"role": "system", "content": system_msg}]
    if history:
        for m in history[-8:]:
            messages.append({"role": m["role"], "content": m["content"]})

    if image_b64:
        model_id = "qwen/qwen3.8-27b"
        user_content = [
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
            },
        ]
    else:
        model_id = "openai/gpt-oss-120b"
        user_content = prompt

    messages.append({"role": "user", "content": user_content})

    try:
        completion = client.chat.completions.create(
            model=model_id,
            messages=messages,
            temperature=0.3,
            max_tokens=2048,
        )
        return to_katex(completion.choices[0].message.content)
    except Exception as e:
        return f"⚠️ **AI Connection Error**: `{e}`"


# Session State Initialization
if "private_chat" not in st.session_state:
    st.session_state.private_chat = []
if "study_level" not in st.session_state:
    st.session_state.study_level = "University"
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "priv_attached_pdf" not in st.session_state:
    st.session_state.priv_attached_pdf = ""
if "priv_attached_img" not in st.session_state:
    st.session_state.priv_attached_img = ""
if "priv_attached_eq" not in st.session_state:
    st.session_state.priv_attached_eq = ""
if "queued_prompt" not in st.session_state:
    st.session_state.queued_prompt = ""
if "preview_note" not in st.session_state:
    st.session_state.preview_note = None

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

    # 2. Downloadable Notes & Textbooks by Level
    with st.expander("📚 Downloadable Notes & Textbooks", expanded=True):
        curr_level = st.session_state.study_level
        st.markdown(f"**📥 {curr_level} Offline Study Notes (.md)**")
        level_packs = LEVEL_NOTES.get(curr_level, {})

        for idx, (note_title, note_md) in enumerate(level_packs.items()):
            safe_slug = re.sub(r"[^a-zA-Z0-9]+", "_", note_title).strip("_").lower()
            st.caption(note_title)
            n_col1, n_col2 = st.columns(2)
            with n_col1:
                st.download_button(
                    label="⬇️ .md",
                    data=note_md,
                    file_name=f"{safe_slug}.md",
                    mime="text/markdown",
                    key=f"dl_note_{curr_level}_{idx}",
                    use_container_width=True,
                )
            with n_col2:
                if st.button("👁️ Read", key=f"prev_note_{curr_level}_{idx}", use_container_width=True):
                    st.session_state.preview_note = (note_title, note_md)
                    st.rerun()

        if st.session_state.private_chat:
            st.divider()
            chat_md = [f"# Physics Room Session Notes ({curr_level})\n"]
            for entry in st.session_state.private_chat:
                who = "Physicist" if entry["role"] == "user" else "Physics Room AI"
                chat_md.append(f"### {who}\n{entry['content']}\n")
            st.download_button(
                label="⬇️ Download My Chat Notes (.md)",
                data="\n".join(chat_md),
                file_name="my_physics_session_notes.md",
                mime="text/markdown",
                key="dl_session_notes",
                use_container_width=True,
            )

        st.divider()
        st.markdown(f"**📖 Recommended {curr_level} Textbooks**")
        for book in TEXTBOOKS.get(curr_level, []):
            st.markdown(f"- {book}")

    # 3. University Courses (Y1 - Y3)
    with st.expander("🏛️ University Courses (Y1–Y3)"):
        for yr, course_list in COURSES.items():
            st.markdown(f"**{yr}**")
            for course in course_list:
                if st.button(course, key=f"btn_{course}", use_container_width=True):
                    st.session_state.queued_prompt = (
                        f"Give me a structured revision overview, core equations in KaTeX, and 2 practice problems for **{course}**."
                    )
                    st.rerun()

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
        st.caption("Tip: Download any PDF or screenshot above and upload it via ➕ in chat.")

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
