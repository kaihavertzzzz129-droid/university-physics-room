import streamlit as st
from physics_data import (
    compress_avatar,
    extract_pdf_text,
    load_messages,
    save_message,
    to_katex,
)


def render_chat_room(ask_groq_fn):
    """Render Page 2: Global Physicist Chatroom with 3-step registration, filters, attachments, and @AI."""
    st.markdown("## 🌍 Global Physicist Chatroom")
    st.caption("Collaborate with O-Level, A-Level & University physicists worldwide. Tag `@AI` or toggle AI Verification for instant review.")

    # Initialize registration state
    if "chat_reg_step" not in st.session_state:
        st.session_state.chat_reg_step = 1
    if "chat_profile" not in st.session_state:
        st.session_state.chat_profile = {
            "name": "",
            "origin": "",
            "level": "University",
            "avatar_b64": "",
        }

    # 3-Step Sequential Registration
    if st.session_state.chat_reg_step <= 3:
        st.info(f"**Physicist Check-In — Step {st.session_state.chat_reg_step} of 3**")

        if st.session_state.chat_reg_step == 1:
            with st.form("reg_step_1"):
                name = st.text_input("Display Name *", placeholder="e.g., Isaac N. / Sarah K.")
                origin = st.text_input("University / School / Country (Optional)", placeholder="e.g., Makerere University, Uganda")
                if st.form_submit_button("Next → Step 2"):
                    if name.strip():
                        st.session_state.chat_profile["name"] = name.strip()
                        st.session_state.chat_profile["origin"] = origin.strip()
                        st.session_state.chat_reg_step = 2
                        st.rerun()
                    else:
                        st.warning("Please enter your display name to continue.")

        elif st.session_state.chat_reg_step == 2:
            with st.form("reg_step_2"):
                level = st.selectbox("Select Your Primary Study Level *", ["O-Level", "A-Level", "University"])
                col1, col2 = st.columns(2)
                back = col1.form_submit_button("← Back")
                nxt = col2.form_submit_button("Next → Step 3")
                if back:
                    st.session_state.chat_reg_step = 1
                    st.rerun()
                if nxt:
                    st.session_state.chat_profile["level"] = level
                    st.session_state.chat_reg_step = 3
                    st.rerun()

        elif st.session_state.chat_reg_step == 3:
            with st.form("reg_step_3"):
                avatar_file = st.file_uploader("Upload Profile Picture (Optional — auto-compressed to 96×96)", type=["png", "jpg", "jpeg"])
                col1, col2 = st.columns(2)
                back = col1.form_submit_button("← Back")
                enter = col2.form_submit_button("Enter Global Chatroom 🚀")
                if back:
                    st.session_state.chat_reg_step = 2
                    st.rerun()
                if enter:
                    if avatar_file is not None:
                        st.session_state.chat_profile["avatar_b64"] = compress_avatar(avatar_file)
                    st.session_state.chat_reg_step = 4
                    st.rerun()
        return

    # Active Chatroom Controls
    profile = st.session_state.chat_profile
    top_col1, top_col2, top_col3 = st.columns([2, 2, 1])
    with top_col1:
        level_filter = st.selectbox(
            "Filter Room by Level",
            ["All", "O-Level", "A-Level", "University"],
            index=0,
            key="chatroom_level_filter",
        )
    with top_col2:
        ai_verify = st.toggle("🤖 Smart @AI Verification", value=False, key="chatroom_ai_toggle")
    with top_col3:
        if st.button("Edit Profile", key="edit_chat_profile"):
            st.session_state.chat_reg_step = 1
            st.rerun()

    st.divider()

    # Attachment Popover (PDF & KaTeX Equation)
    if "chat_attached_pdf" not in st.session_state:
        st.session_state.chat_attached_pdf = ""
    if "chat_attached_eq" not in st.session_state:
        st.session_state.chat_attached_eq = ""

    with st.popover("➕ Attach PDF or KaTeX Equation"):
        pdf_up = st.file_uploader("Attach Physics PDF", type=["pdf"], key="chatroom_pdf_uploader")
        if pdf_up is not None:
            st.session_state.chat_attached_pdf = extract_pdf_text(pdf_up)
            st.success(f"Loaded PDF: {pdf_up.name}")

        eq_input = st.text_input("Insert LaTeX / KaTeX Equation", placeholder="e.g., \\nabla \\cdot \\mathbf{E} = \\frac{\\rho}{\\varepsilon_0}", key="chatroom_eq_input")
        if eq_input.strip():
            st.session_state.chat_attached_eq = f"$$\n{eq_input.strip()}\n$$"
            st.markdown(st.session_state.chat_attached_eq)

        if st.button("Clear Attachments", key="chatroom_clear_attach"):
            st.session_state.chat_attached_pdf = ""
            st.session_state.chat_attached_eq = ""
            st.rerun()

    # Render Message Feed
    messages = load_messages(level_filter=level_filter, limit=80)
    if not messages:
        st.caption("No messages in this room filter yet. Start the physics discussion below!")

    for msg in messages:
        is_ai = bool(msg.get("is_ai"))
        avatar_b64 = msg.get("avatar_b64", "")
        avatar_arg = "⚛️" if is_ai else (f"data:image/jpeg;base64,{avatar_b64}" if avatar_b64 else "🧑‍🔬")

        with st.chat_message("assistant" if is_ai else "user", avatar=avatar_arg):
            origin_tag = f" • {msg['origin']}" if msg.get("origin") else ""
            st.markdown(f"**{msg['sender']}** `[{msg['level']}{origin_tag}]` · *{msg['created_at']}*")
            st.markdown(to_katex(msg["content"]))
            if msg.get("attachment_text"):
                with st.expander("📎 Attached PDF Extract"):
                    st.text(msg["attachment_text"][:2500])

    # Chat Input
    prompt = st.chat_input("Share a derivation, ask a question, or tag @AI...")
    if prompt:
        full_content = prompt.strip()
        if st.session_state.chat_attached_eq:
            full_content += f"\n\n{st.session_state.chat_attached_eq}"

        pdf_context = st.session_state.chat_attached_pdf

        save_message(
            sender=profile["name"],
            origin=profile["origin"],
            level=profile["level"],
            avatar_b64=profile["avatar_b64"],
            content=full_content,
            attachment_text=pdf_context,
            is_ai=0,
        )

        # Reset one-time attachments
        st.session_state.chat_attached_pdf = ""
        st.session_state.chat_attached_eq = ""

        # Trigger AI response if @AI is mentioned or toggle is active
        if ai_verify or "@ai" in prompt.lower():
            ai_prompt = (
                f"You are the Physics Room AI Moderator reviewing a student post in the {profile['level']} room.\n"
                f"Student ({profile['name']}): {full_content}\n"
            )
            if pdf_context:
                ai_prompt += f"\nAttached PDF Reference:\n{pdf_context[:4000]}\n"
            ai_prompt += "\nVerify the physics reasoning, correct any errors, and provide clear step-by-step KaTeX equations."

            with st.spinner("⚛️ Physics AI is verifying..."):
                ai_reply = ask_groq_fn(ai_prompt, level=profile["level"])

            save_message(
                sender="Physics Room AI",
                origin="Groq Verifier",
                level=profile["level"],
                avatar_b64="",
                content=ai_reply,
                attachment_text="",
                is_ai=1,
            )

        st.rerun()
