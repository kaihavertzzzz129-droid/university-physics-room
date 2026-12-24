    # Display Auto-Graded KaTeX Quiz if generated
    if st.session_state.quiz_data:
        with st.container(border=True):
            st.markdown("### 📝 Auto-Graded KaTeX Practice Quiz")
            blocks = [b.strip() for b in st.session_state.quiz_data.split("Q") if b.strip()]
            user_answers = {}
            parsed_questions = []

            for blk in blocks:
                lines = [l.strip() for l in blk.splitlines() if l.strip()]
                if len(lines) >= 6:
                    q_text = "Q" + lines[0]
                    options = [l for l in lines[1:5] if l[:2] in ("A)", "B)", "C)", "D)")]
                    ans_line = next((l for l in lines if l.startswith("ANSWER:")), "ANSWER: A")
                    exp_line = next((l for l in lines if l.startswith("EXPLANATION:")), "")
                    correct_letter = ans_line.replace("ANSWER:", "").strip()[:1]
                    parsed_questions.append((q_text, options, correct_letter, exp_line))

            if parsed_questions:
                for idx, (q_text, options, correct_letter, exp_line) in enumerate(parsed_questions):
                    st.markdown(to_katex(q_text))
                    choice = st.radio(
                        f"Select answer for Q{idx + 1}",
                        options,
                        key=f"quiz_radio_{idx}",
                        label_visibility="collapsed",
                    )
                    user_answers[idx] = (choice[:1], correct_letter, exp_line)

                if st.button("Grade My Quiz ✅", key="grade_quiz_btn"):
                    score = sum(1 for v in user_answers.values() if v[0] == v[1])
                    st.success(f"**Score: {score} / {len(parsed_questions)}**")
                    for idx, (picked, correct, exp) in user_answers.items():
                        if picked == correct:
                            st.markdown(f"✅ **Q{idx + 1}: Correct ({correct})** — {to_katex(exp)}")
                        else:
                            st.markdown(f"❌ **Q{idx + 1}: You picked {picked}, Correct is {correct}** — {to_katex(exp)}")
            else:
                st.markdown(to_katex(st.session_state.quiz_data))

            if st.button("Close Quiz", key="close_quiz_btn"):
                st.session_state.quiz_data = None
                st.rerun()

    # Attachment Popover (PDFs & KaTeX Equations)
    with st.popover("➕ Attach PDF or KaTeX Equation"):
        priv_pdf = st.file_uploader("Upload Past Paper or Notes (PDF)", type=["pdf"], key="priv_pdf_up")
        if priv_pdf is not None:
            st.session_state.priv_attached_pdf = extract_pdf_text(priv_pdf)
            st.success(f"PDF Ready: {priv_pdf.name}")

        priv_eq = st.text_input(
            "Compose KaTeX Equation",
            placeholder="e.g., i\\hbar\\frac{\\partial}{\\partial t}\\Psi = \\hat{H}\\Psi",
            key="priv_eq_in",
        )
        if priv_eq.strip():
            st.session_state.priv_attached_eq = f"$$\n{priv_eq.strip()}\n$$"
            st.markdown(st.session_state.priv_attached_eq)

        if st.button("Clear Private Attachments", key="priv_clear_att"):
            st.session_state.priv_attached_pdf = ""
            st.session_state.priv_attached_eq = ""
            st.rerun()

    # Display Private Chat History
    for msg in st.session_state.private_chat:
        with st.chat_message(msg["role"], avatar="🧑‍🔬" if msg["role"] == "user" else "⚛️"):
            st.markdown(to_katex(msg["content"]))

    # Handle Queued Prompts (from Sidebar Courses or UNEB CBC Dash) or Direct Chat Input
    typed_prompt = st.chat_input("Ask any O-Level, A-Level, or University physics question...")
    active_prompt = st.session_state.queued_prompt or typed_prompt

    if active_prompt:
        st.session_state.queued_prompt = ""
        user_display = active_prompt.strip()
        if st.session_state.priv_attached_eq:
            user_display += f"\n\n{st.session_state.priv_attached_eq}"

        ai_input = user_display
        if st.session_state.priv_attached_pdf:
            ai_input += f"\n\n[Attached PDF Context]:\n{st.session_state.priv_attached_pdf[:5000]}"

        # Reset one-time attachments
        st.session_state.priv_attached_pdf = ""
        st.session_state.priv_attached_eq = ""

        st.session_state.private_chat.append({"role": "user", "content": user_display})
        with st.chat_message("user", avatar="🧑‍🔬"):
            st.markdown(to_katex(user_display))

        with st.chat_message("assistant", avatar="⚛️"):
            with st.spinner("Deriving solution..."):
                reply = ask_groq(
                    ai_input,
                    level=st.session_state.study_level,
                    history=st.session_state.private_chat[:-1],
                )
                st.markdown(reply)

        st.session_state.private_chat.append({"role": "assistant", "content": reply})
        st.rerun()
