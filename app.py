import os
import base64
import sqlite3
import streamlit as st
import sympy as sp
from pypdf import PdfReader

from chat_room import render_chat_room
from physics_data import (
    DB_PATH,
    LEVEL_NOTES,
    TEXTBOOKS,
    SI_CONSTANTS,
    FORMULA_BANK,
    init_db,
    to_katex,
    compress_image,
    plot_physics_function,
    plot_uneb_practical,
    run_groq_tutor,
    build_cbc_scenario,
    grade_cbc_response,
)

# ---------------------------------------------------------
# 1. PAGE CONFIG & PURE-BLACK OLED THEME (#000000)
# ---------------------------------------------------------
st.set_page_config(
    page_title="Physics Room | AI Physics Tutor & Study Hub",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #000000 !important;
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] {
        background-color: #080808 !important;
        border-right: 1px solid #222222 !important;
    }
    .stMarkdown, .stText, p, li, label, h1, h2, h3, h4 {
        color: #FFFFFF !important;
    }
    .stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {
        background-color: #111111 !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
    }
    .stButton button, [data-testid="stPopover"] button {
        background-color: #141414 !important;
        color: #FFFFFF !important;
        border: 1px solid #333333 !important;
        border-radius: 8px !important;
    }
    .stButton button:hover, [data-testid="stPopover"] button:hover {
        border-color: #00E5FF !important;
        color: #00E5FF !important;
    }
    [data-testid="stChatMessage"] {
        background-color: #0A0A0A !important;
        border: 1px solid #1E1E1E !important;
        border-radius: 12px !important;
        padding: 12px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# 2. INITIALIZE DATABASE & SESSION STATE
# ---------------------------------------------------------
init_db()

if "messages" not in st.session_state:
    st.session_state.messages = []
if "student_name" not in st.session_state:
    st.session_state.student_name = "Physicist"
if "student_tag" not in st.session_state:
    st.session_state.student_tag = "Global"
if "avatar_b64" not in st.session_state:
    st.session_state.avatar_b64 = ""
if "study_level" not in st.session_state:
    st.session_state.study_level = "A-Level (UACE P510)"
if "cbc_scenario" not in st.session_state:
    st.session_state.cbc_scenario = ""
if "cbc_feedback" not in st.session_state:
    st.session_state.cbc_feedback = ""

# ---------------------------------------------------------
# 3. SIDEBAR (>> NAVIGATION & PROFILE)
# ---------------------------------------------------------
with st.sidebar:
    st.title("⚛️ Physics Room")
    workspace = st.radio(
        "Workspace",
        [
            "⚛️ Hello Physicist (Private)",
            "📚 Notes, Textbooks & UNEB",
            "🌍 Global Physicist Chatroom",
        ],
        key="workspace_nav",
    )

    st.divider()
    st.subheader("🎓 Study Level")
    st.session_state.study_level = st.selectbox(
        "Curriculum Level",
        [
            "O-Level (UCE 535)",
            "A-Level (UACE P510)",
            "University (BSc Physics Y1–Y3)",
        ],
        index=[
            "O-Level (UCE 535)",
            "A-Level (UACE P510)",
            "University (BSc Physics Y1–Y3)",
        ].index(st.session_state.study_level),
        key="sidebar_level_select",
    )

    st.divider()
    st.subheader("👤 Physicist Profile")
    st.session_state.student_name = st.text_input(
        "Display Name",
        value=st.session_state.student_name,
        max_chars=30,
        key="sidebar_name_input",
    ).strip() or "Physicist"

    st.session_state.student_tag = st.text_input(
        "University / School / Country",
        value=st.session_state.student_tag,
        max_chars=40,
        key="sidebar_tag_input",
    ).strip() or "Global"

    avatar_file = st.file_uploader(
        "Profile Picture (JPG/PNG)",
        type=["jpg", "jpeg", "png", "webp"],
        key="sidebar_avatar_upload",
    )
    if avatar_file is not None:
        st.session_state.avatar_b64 = compress_image(avatar_file.read(), size=(96, 96))

    if st.session_state.avatar_b64:
        st.image(
            base64.b64decode(st.session_state.avatar_b64),
            width=72,
            caption=f"{st.session_state.student_name} • {st.session_state.student_tag}",
        )

    if st.button("🗑️ Clear Private Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# ---------------------------------------------------------
# 4. WORKSPACE 1: PRIVATE AI PHYSICS TUTOR
# ---------------------------------------------------------
if workspace == "⚛️ Hello Physicist (Private)":
    st.markdown(
        f"### ⚛️ Hello, {st.session_state.student_name} "
        f"<span style='font-size:0.85rem;color:#00E5FF;'>({st.session_state.study_level})</span>",
        unsafe_allow_html=True,
    )

    # Render chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(to_katex(msg["content"]))

    # Compact Tools Popover above/near input
    with st.popover("➕ Tools (Attachments, SymPy, Graphs & Constants)"):
        tab_attach, tab_sympy, tab_graph, tab_uneb, tab_drawer = st.tabs(
            [
                "📎 PDF / Image",
                "🧮 SymPy CAS",
                "📈 Plotter",
                "📊 UNEB Graph",
                "📐 Constants & Formulas",
            ]
        )

        # --- TAB A: PDF & VISION IMAGE ATTACHMENTS ---
        with tab_attach:
            uploaded_pdf = st.file_uploader(
                "Attach Physics Notes / Past Paper (PDF)",
                type=["pdf"],
                key="tutor_pdf_upload",
            )
            uploaded_img = st.file_uploader(
                "Attach Diagram / Handwritten Problem (Image)",
                type=["png", "jpg", "jpeg", "webp"],
                key="tutor_img_upload",
            )
            if uploaded_pdf:
                st.success(f"PDF attached: {uploaded_pdf.name}")
            if uploaded_img:
                st.image(uploaded_img, width=220, caption="Attached problem image")

        # --- TAB B: SYMPY SYMBOLIC CALCULATOR ---
        with tab_sympy:
            sym_expr_str = st.text_input(
                "Expression or Equation (in terms of x)",
                value="x**2 - 5*x + 6",
                key="sympy_expr_input",
            )
            sym_action = st.selectbox(
                "Operation",
                [
                    "Solve for x",
                    "Differentiate (d/dx)",
                    "Integrate (∫ dx)",
                    "Simplify",
                ],
                key="sympy_action_select",
            )
            if st.button("Compute with SymPy", key="sympy_run_btn"):
                try:
                    x = sp.Symbol("x")
                    if "=" in sym_expr_str:
                        lhs, rhs = sym_expr_str.split("=", 1)
                        expr = sp.sympify(lhs) - sp.sympify(rhs)
                    else:
                        expr = sp.sympify(sym_expr_str)

                    if sym_action == "Solve for x":
                        sol = sp.solve(expr, x)
                        st.latex(r"x = " + sp.latex(sol))
                    elif sym_action == "Differentiate (d/dx)":
                        deriv = sp.diff(expr, x)
                        st.latex(r"\frac{d}{dx} = " + sp.latex(deriv))
                    elif sym_action == "Integrate (∫ dx)":
                        integ = sp.integrate(expr, x)
                        st.latex(r"\int dx = " + sp.latex(integ) + " + C")
                    else:
                        simp = sp.simplify(expr)
                        st.latex(sp.latex(simp))
                except Exception as exc:
                    st.error(f"SymPy syntax error: {exc}")

        # --- TAB C: DARK-MODE FUNCTION PLOTTER ---
        with tab_graph:
            func_str = st.text_input(
                "Function f(x)",
                value="sin(x) * exp(-0.2*x)",
                key="plot_func_input",
            )
            col_xmin, col_xmax = st.columns(2)
            with col_xmin:
                x_min = st.number_input("x min", value=0.0, key="plot_xmin")
            with col_xmax:
                x_max = st.number_input("x max", value=15.0, key="plot_xmax")
            if st.button("Plot Function", key="plot_func_btn"):
                try:
                    fig = plot_physics_function(func_str, x_min, x_max)
                    st.pyplot(fig)
                except Exception as exc:
                    st.error(f"Plot error: {exc}")

        # --- TAB D: UNEB PRACTICAL GRAPH HELPER ---
        with tab_uneb:
            st.caption("Enter comma-separated experimental values for UNEB 535/2 or P510/3.")
            x_vals_str = st.text_input("X values", value="1, 2, 3, 4, 5", key="uneb_x_vals")
            y_vals_str = st.text_input("Y values", value="2.1, 3.9, 6.2, 8.0, 10.1", key="uneb_y_vals")
            col_xl, col_yl = st.columns(2)
            with col_xl:
                x_label = st.text_input("X Axis Label", value="Length l (m)", key="uneb_xlabel")
            with col_yl:
                y_label = st.text_input("Y Axis Label", value="Period Squared T² (s²)", key="uneb_ylabel")
            if st.button("Generate Line of Best Fit", key="uneb_plot_btn"):
                try:
                    xs = [float(v.strip()) for v in x_vals_str.split(",") if v.strip()]
