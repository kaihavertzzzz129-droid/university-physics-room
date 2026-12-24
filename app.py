import os
import base64
import sqlite3
import streamlit as st
import sympy as sp
from pypdf import PdfReader
from groq import Groq

import chat_room
import physics_data as pd_mod

# ---------------------------------------------------------
# 1. SAFE IMPORTS & GROQ FALLBACK HELPERS
# ---------------------------------------------------------
DB_PATH = getattr(pd_mod, "DB_PATH", "physics_room-v2.db")
LEVEL_NOTES = getattr(pd_mod, "LEVEL_NOTES", {})
TEXTBOOKS = getattr(pd_mod, "TEXTBOOKS", [])
SI_CONSTANTS = getattr(pd_mod, "SI_CONSTANTS", [])
FORMULA_BANK = getattr(pd_mod, "FORMULA_BANK", [])
init_db = getattr(pd_mod, "init_db", lambda: None)
to_katex = getattr(pd_mod, "to_katex", lambda text: text)
compress_image = getattr(pd_mod, "compress_image", lambda raw, size=(96, 96): "")
plot_physics_function = getattr(pd_mod, "plot_physics_function", None)
plot_uneb_practical = getattr(pd_mod, "plot_uneb_practical", None)


def _fallback_groq(prompt, level="A-Level", history=None, pdf_text="", image_b64=""):
    api_key = st.secrets.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    client = Groq(api_key=api_key)
    sys_msg = (
        f"You are an expert Physics Tutor for {level}. "
        "Show clear step-by-step derivations, SI units, and wrap all math in $...$ or $$...$$."
    )
    user_content = prompt
    if pdf_text:
        user_content += f"\n\n[Attached PDF Context]:\n{pdf_text}"
    if image_b64:
        resp = client.chat.completions.create(
            model="qwen/qwen3.8-27b",
            messages=[
                {"role": "system", "content": sys_msg},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_content},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                        },
                    ],
                },
            ],
        )
        return resp.choices[0].message.content
    msgs = [{"role": "system", "content": sys_msg}]
    for m in (history or [])[-6:]:
        msgs.append({"role": m["role"], "content": m["content"]})
    msgs.append({"role": "user", "content": user_content})
    resp = client.chat.completions.create(model="openai/gpt-oss-120b", messages=msgs)
    return resp.choices[0].message.content


run_groq_tutor = getattr(pd_mod, "run_groq_tutor", None) or _fallback_groq
build_cbc_scenario = getattr(pd_mod, "build_cbc_scenario", None) or (
    lambda topic, lvl: _fallback_groq(
        f"Create one realistic Ugandan UNEB CBC Physics scenario problem on '{topic}' for {lvl} with data and tasks.",
        level=lvl,
    )
)
grade_cbc_response = getattr(pd_mod, "grade_cbc_response", None) or (
    lambda scen, ans, lvl: _fallback_groq(
        f"Grade this {lvl} student response out of 10 using UNEB RACE criteria (Reason, Application, Calculation, Evaluation).\n\nScenario:\n{scen}\n\nStudent Answer:\n{ans}",
        level=lvl,
    )
)

# ---------------------------------------------------------
# 2. PAGE CONFIG & PURE-BLACK OLED THEME (#000000)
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
# 3. INITIALIZE DATABASE & SESSION STATE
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
# 4. SIDEBAR (>> NAVIGATION & PROFILE)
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
    levels = [
        "O-Level (UCE 535)",
        "A-Level (UACE P510)",
        "University (BSc Physics Y1–Y3)",
    ]
    st.session_state.study_level = st.selectbox(
        "Curriculum Level",
        levels,
        index=levels.index(st.session_state.study_level),
        key="sidebar_level_select",
    )

    st.divider()
    st.subheader("👤 Physicist Profile")
    st.session_state.student_name = (
        st.text_input(
            "Display Name",
            value=st.session_state.student_name,
            max_chars=30,
            key="sidebar_name_input",
        ).strip()
        or "Physicist"
    )

    st.session_state.student_tag = (
        st.text_input(
            "University / School / Country",
            value=st.session_state.student_tag,
            max_chars=40,
            key="sidebar_tag_input",
        ).strip()
        or "Global"
    )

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
# 5. WORKSPACE 1: PRIVATE AI PHYSICS TUTOR
# ---------------------------------------------------------
if workspace == "⚛️ Hello Physicist (Private)":
    st.markdown(
        f"### ⚛️ Hello, {st.session_state.student_name} "
        f"<span style='font-size:0.85rem;color:#00E5FF;'>({st.session_state.study_level})</span>",
        unsafe_allow_html=True,
    )

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(to_katex(msg["content"]))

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
                    ys = [float(v.strip()) for v in y_vals_str.split(",") if v.strip()]
                    fig, slope, intercept, r2 = plot_uneb_practical(xs, ys, x_label, y_label)
                    st.pyplot(fig)
                    st.latex(
                        "y = "
                        + str(round(slope, 4))
                        + "x + ("
                        + str(round(intercept, 4))
                        + "), R^2 = "
                        + str(round(r2, 4))
                    )
                except Exception as exc:
                    st.error(f"Graph data error: {exc}")

        # --- TAB E: SEARCHABLE SI CONSTANTS & FORMULA QUICK-DRAWER ---
        with tab_drawer:
            drawer_mode = st.radio(
                "Lookup Type",
                ["SI Constants", "Formula Sheet"],
                horizontal=True,
                key="drawer_mode_radio",
            )
            q_lookup = (
                st.text_input(
                    "Search constant, symbol, or topic",
                    placeholder="e.g. Planck, g, SHM, lens, Maxwell...",
                    key="drawer_search_input",
                )
                .strip()
                .lower()
            )

            if drawer_mode == "SI Constants":
                matches = [
                    c
                    for c in SI_CONSTANTS
                    if not q_lookup
                    or q_lookup in c["name"].lower()
                    or q_lookup in c["symbol"].lower()
                    or q_lookup in c["level"].lower()
                ]
                if not matches:
                    st.caption("No matching SI constant found.")
                for item in matches[:8]:
                    st.markdown(f"**{item['name']}** (`{item['symbol']}`) — *{item['level']}*")
                    st.latex(item["latex"])
                    st.code(f"{item['symbol']} = {item['value']} {item['unit']}", language="text")
            else:
                f_matches = [
                    f
                    for f in FORMULA_BANK
                    if not q_lookup
                    or q_lookup in f["topic"].lower()
                    or q_lookup in f["title"].lower()
                    or q_lookup in f["level"].lower()
                ]
                if not f_matches:
                    st.caption("No matching formula found.")
                for item in f_matches[:8]:
                    st.markdown(f"**{item['title']}** ({item['topic']} • *{item['level']}*)")
                    st.latex(item["latex"])
                    st.code(item["latex"], language="latex")

    prompt = st.chat_input("Ask any physics question, derivation, or numerical problem...")
    if prompt:
        pdf_context = ""
        if uploaded_pdf is not None:
            try:
                reader = PdfReader(uploaded_pdf)
                extracted = []
                for page in reader.pages[:6]:
                    extracted.append(page.extract_text() or "")
                pdf_context = "\n".join(extracted)[:6000]
            except Exception as exc:
                st.warning(f"Could not read PDF text: {exc}")

        img_b64 = ""
        if uploaded_img is not None:
            img_b64 = compress_image(uploaded_img.getvalue(), size=(800, 800))

        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(to_katex(prompt))

        with st.chat_message("assistant"):
            with st.spinner("Solving step by step..."):
                reply = run_groq_tutor(
                    prompt=prompt,
                    level=st.session_state.study_level,
                    history=st.session_state.messages[:-1],
                    pdf_text=pdf_context,
                    image_b64=img_b64,
                )
                formatted_reply = to_katex(reply)
                st.markdown(formatted_reply)
                st.session_state.messages.append(
                    {"role": "assistant", "content": formatted_reply}
                )

# ---------------------------------------------------------
# 6. WORKSPACE 2: NOTES, TEXTBOOKS & UNEB CBC LAB
# ---------------------------------------------------------
elif workspace == "📚 Notes, Textbooks & UNEB":
    st.title("📚 Notes, Textbooks & UNEB CBC Lab")
    tab_notes, tab_books, tab_cbc = st.tabs(
        ["📖 Syllabus Notes", "🏛️ Open Textbooks", "🇺🇬 UNEB CBC & RACE Grader"]
    )

    with tab_notes:
        level_options = list(LEVEL_NOTES.keys()) if isinstance(LEVEL_NOTES, dict) else []
        if not level_options:
            st.info("No syllabus notes loaded yet.")
        else:
            level_choice = st.selectbox(
                "Select Syllabus Level",
                level_options,
                key="notes_level_select",
            )
            search_note = (
                st.text_input(
                    "Search topic or keyword",
                    placeholder="e.g. Mechanics, Electromagnetism, Quantum, Waves...",
                    key="notes_search_input",
                )
                .strip()
                .lower()
            )

            raw_topics = LEVEL_NOTES.get(level_choice, [])
            topic_pairs = []
            if isinstance(raw_topics, dict):
                topic_pairs = list(raw_topics.items())
            elif isinstance(raw_topics, list):
                for idx, entry in enumerate(raw_topics, 1):
                    if isinstance(entry, dict):
                        t_title = entry.get("title") or entry.get("topic") or f"Topic {idx}"
                        t_body = (
                            entry.get("content")
                            or entry.get("notes")
                            or entry.get("body")
                            or str(entry)
                        )
                        topic_pairs.append((t_title, t_body))
                    elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
                        topic_pairs.append((str(entry[0]), str(entry[1])))
                    else:
                        topic_pairs.append((f"Topic {idx}", str(entry)))

            for topic_title, topic_body in topic_pairs:
                if (
                    search_note
                    and search_note not in topic_title.lower()
                    and search_note not in topic_body.lower()
                ):
                    continue
                with st.expander(f"📘 {topic_title}", expanded=False):
                    rendered_note = to_katex(topic_body)
                    st.markdown(rendered_note)
                    safe_fname = "".join(
                        ch if ch.isalnum() else "_" for ch in topic_title.lower()
                    )
                    st.download_button(
                        label=f"⬇️ Download {topic_title} (.md)",
                        data=rendered_note,
                        file_name=f"{safe_fname}.md",
                        mime="text/markdown",
                        key=f"dl_{level_choice}_{safe_fname}",
                    )

    with tab_books:
        st.subheader("Verified Open-Access Physics Textbooks & Curriculum Guides")
        for book in TEXTBOOKS:
            book_title = book.get("title", "Physics Reference")
            book_url = book.get("url", "#")
            book_level = book.get("level", "")
            book_author = book.get("author", "")
            st.markdown(f"- [{book_title}]({book_url}) — {book_level} ({book_author})")

    with tab_cbc:
        st.subheader("🇺🇬 UNEB Competency-Based Curriculum (CBC) Scenario & RACE Self-Grader")
        cbc_topic = st.text_input(
            "Enter Physics Topic for UNEB Scenario",
            value="Heat Transfer & Specific Heat Capacity",
            key="cbc_topic_input",
        )
        if st.button("🎲 Generate New UNEB CBC Scenario", key="cbc_gen_btn"):
            with st.spinner("Building UNEB CBC real-world scenario..."):
                st.session_state.cbc_scenario = to_katex(
                    build_cbc_scenario(cbc_topic, st.session_state.study_level)
                )
                st.session_state.cbc_feedback = ""

        if st.session_state.cbc_scenario:
            st.info(st.session_state.cbc_scenario)
            student_ans = st.text_area(
                "Write your RACE response (Reason, Application, Calculation, Evaluation):",
                height=160,
                key="cbc_student_answer",
            )
            if st.button("✅ Grade My Response (Out of 10)", key="cbc_grade_btn"):
                if not student_ans.strip():
                    st.warning("Write your solution above before grading.")
                else:
                                        with st.spinner("Scoring across Reason, Application, Calculation & Evaluation..."):
                        res = grade_cbc_response(st.session_state.cbc_scenario, student_ans, st.session_state.study_level)
                        st.session_state.cbc_feedback = to_katex(res)

        if st.session_state.cbc_feedback:
            st.markdown("### 📝 RACE Assessment Feedback")
            st.markdown(st.session_state.cbc_feedback)

# ---------------------------------------------------------
# 7. WORKSPACE 3: GLOBAL PHYSICIST CHATROOM
# ---------------------------------------------------------
else:
    rendered = False
    for attr_name in dir(chat_room):
        if attr_name.startswith("_"):
            continue
        candidate = getattr(chat_room, attr_name)
        if callable(candidate) and getattr(candidate, "__module__", "") == "chat_room":
            try:
                candidate(student_name=st.session_state.student_name, student_tag=st.session_state.student_tag, avatar_b64=st.session_state.avatar_b64)
            except TypeError:
                candidate()
            rendered = True
            break

    if not rendered:
        st.title("🌍 Global Physicist Chatroom")
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS global_chat (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, tag TEXT, msg TEXT, ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
            rows = conn.execute("SELECT name, tag, msg, ts FROM global_chat ORDER BY id DESC LIMIT 40").fetchall()

        post_text = st.chat_input("Share a physics insight or question with students worldwide...")
        if post_text:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute("INSERT INTO global_chat (name, tag, msg) VALUES (?, ?, ?)", (st.session_state.student_name, st.session_state.student_tag, post_text))
            st.rerun()

        for r_name, r_tag, r_msg, r_ts in reversed(rows):
            with st.chat_message("user"):
                st.markdown(f"**{r_name}** *({r_tag})* • `{r_ts}`\n\n{to_katex(r_msg)}")

