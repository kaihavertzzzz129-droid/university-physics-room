import os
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
    run_groq_tutor,
    build_cbc_scenario,
    grade_cbc_response,
    COURSES,
    TEXTBOOKS,
    LEVEL_NOTES,
    UNEB_CBC_PAPERS,
)
from chat_room import render_global_chatroom

st.set_page_config(
    page_title="Physics Room | Global AI Physics Tutor",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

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

init_db()

api_key = None
try:
    api_key = st.secrets.get("GROQ_API_KEY")
except Exception:
    api_key = None
if not api_key:
    api_key = os.environ.get("GROQ_API_KEY")

client = Groq(api_key=api_key) if api_key else None

for key, val in [
    ("private_messages", []),
    ("study_level", "University (BSc Physics)"),
    ("active_course", "General Physics (All Topics)"),
    ("attached_text", ""),
    ("attached_image_b64", None),
    ("attached_name", ""),
    ("cbc_scenario", ""),
    ("cbc_grade_feedback", ""),
]:
    if key not in st.session_state:
        st.session_state[key] = val

with st.sidebar:
    st.markdown("## ⚛️ Physics Room")
    page_choice = st.radio(
        "Workspace",
        [
            "⚛️ Hello Physicist (Private)",
            "📚 Notes, Textbooks & UNEB",
            "🌍 Global Physicist Chatroom",
        ],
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
    if st.button("🗑️ Clear Private Chat", use_container_width=True):
        st.session_state.private_messages = []
        st.session_state.attached_text = ""
        st.session_state.attached_image_b64 = None
        st.session_state.attached_name = ""
        st.rerun()

if page_choice == "🌍 Global Physicist Chatroom":
    render_global_chatroom(client)

elif page_choice == "📚 Notes, Textbooks & UNEB":
    st.markdown(
        f"""
        <div class="hero-box">
            <div class="hero-title">📚 Syllabus Notes, Textbooks &amp; UNEB CBC</div>
            <p class="hero-sub">Active Level: <b>{st.session_state.study_level}</b> • Switch level in <b>&gt;&gt;</b> menu</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_notes, tab_books, tab_uneb = st.tabs(
        ["📥 Topic Notes & Examples", "📖 Open Textbooks", "🇺🇬 UNEB CBC & RACE Grader"]
    )

    with tab_notes:
        level_keys = list(LEVEL_NOTES.keys())
        default_idx = (
            level_keys.index(st.session_state.study_level)
            if st.session_state.study_level in level_keys
            else 2
        )
        selected_lvl = st.selectbox("Choose Level Notes", level_keys, index=default_idx)
        notes_md = LEVEL_NOTES[selected_lvl]
        st.download_button(
            label=f"⬇️ Download {selected_lvl} Notes (.md)",
            data=notes_md,
            file_name="physics_notes.md",
            mime="text/markdown",
            use_container_width=True,
        )
        st.divider()
        st.markdown(to_katex(notes_md))

    with tab_books:
        for title, url in TEXTBOOKS.get(st.session_state.study_level, []):
            with st.container(border=True):
                st.markdown(f"**{title}**")
                st.link_button("📖 Open Textbook in Browser", url, use_container_width=True)

    with tab_uneb:
        sc_col1, sc_col2 = st.columns([3, 2])
        cbc_topic = sc_col1.text_input("Scenario Topic", value="Domestic Electricity, Solar Power & Safety")
        if sc_col2.button("🎯 Generate New Scenario", use_container_width=True):
            with st.spinner("Creating UNEB CBC scenario..."):
                st.session_state.cbc_scenario = build_cbc_scenario(
                    client, st.session_state.study_level, cbc_topic
                )
                st.session_state.cbc_grade_feedback = ""

        if st.session_state.cbc_scenario:
            with st.container(border=True):
                st.markdown(to_katex(st.session_state.cbc_scenario))

            student_resp = st.text_area(
                "Write your RACE response (Reason, Application, Calculation, Evaluation):",
                height=160,
            )
            if st.button("✅ Grade My Response (Out of 10)", type="primary", use_container_width=True):
                if student_resp.strip():
                    with st.spinner("Grading with UNEB RACE rubric..."):
                        st.session_state.cbc_grade_feedback = grade_cbc_response(
                            client,
                            st.session_state.study_level,
                            st.session_state.cbc_scenario,
                            student_resp,
                        )
                else:
                    st.warning("Write your attempt first.")

            if st.session_state.cbc_grade_feedback:
                with st.container(border=True):
                    st.markdown(to_katex(st.session_state.cbc_grade_feedback))

        st.divider()
        for paper_code, details in UNEB_CBC_PAPERS.items():
            with st.container(border=True):
                st.markdown(f"**{paper_code}**")
                st.markdown(to_katex(details))

else:
    st.markdown(
        f"""
        <div class="hero-box">
            <div class="hero-title">⚛️ Hello Physicist</div>
            <p class="hero-sub">100% Phone-Private AI Workspace • <b>{st.session_state.study_level}</b> • Tap <b>&gt;&gt;</b> top-left for Notes &amp; UNEB</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for msg in st.session_state.private_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    tool_col, hint_col = st.columns([1, 5])
    with tool_col:
        with st.popover("➕ Tools", use_container_width=True):
            tab_file, tab_sympy, tab_plot = st.tabs(["📎 File / Image", "🧮 SymPy", "📈 Plotter"])

            with tab_file:
                uploaded = st.file_uploader("Upload PDF or Photo", type=["pdf", "png", "jpg", "jpeg", "webp"])
                if uploaded is not None:
                    if uploaded.type == "application/pdf":
                        st.session_state.attached_text = extract_pdf_text(uploaded)
                        st.session_state.attached_image_b64 = None
                        st.session_state.attached_name = uploaded.name
                        st.success("PDF loaded.")
                    else:
                        st.session_state.attached_image_b64 = compress_image(uploaded, max_size=1024)
                        st.session_state.attached_text = "Solve the physics problem in this image."
                        st.session_state.attached_name = uploaded.name
                        st.image(uploaded, width=200)

            with tab_sympy:
                sym_expr = st.text_input("Expression or Equation", placeholder="x**2 - 5*x + 6 = 0")
                sym_action = st.selectbox("Action", ["Solve for x", "Differentiate", "Integrate", "Simplify"])
                if st.button("Run SymPy", use_container_width=True):
                    if not sym_expr.strip():
                        st.warning("Enter an expression first.")
                    else:
                        try:
                            x = sp.Symbol("x")
                            expr = (
                                sp.Eq(sp.sympify(sym_expr.split("=")[0]), sp.sympify(sym_expr.split("=")[1]))
                                if "=" in sym_expr
                                else sp.sympify(sym_expr)
                            )
                            if sym_action == "Solve for x":
