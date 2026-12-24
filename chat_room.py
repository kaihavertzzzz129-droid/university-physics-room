import html
import sqlite3
import streamlit as st
from physics_data import DB_PATH, init_db, to_katex, compress_image


def load_global_messages(limit: int = 60):
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT id, username, country, avatar_b64, message, timestamp
            FROM global_chat
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = c.fetchall()
    return list(reversed(rows))


def save_global_message(username: str, country: str, avatar_b64: str, message: str):
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO global_chat (username, country, avatar_b64, message)
            VALUES (?, ?, ?, ?)
            """,
            (username, country, avatar_b64, message),
        )
        conn.commit()


def render_global_chatroom(client=None):
    st.markdown(
        """
        <div class="hero-box">
            <div class="hero-title">🌍 Global Physicist Chatroom</div>
            <p class="hero-sub">
                Discuss O-Level, A-Level, UNEB CBC & University physics with students worldwide • Full LaTeX supported
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "chat_username" not in st.session_state:
        st.session_state.chat_username = "Physicist"
    if "chat_country" not in st.session_state:
        st.session_state.chat_country = ""
    if "chat_avatar_b64" not in st.session_state:
        st.session_state.chat_avatar_b64 = ""

    with st.expander("🪪 Your Student Profile & Avatar", expanded=False):
        p_col1, p_col2 = st.columns(2)
        st.session_state.chat_username = p_col1.text_input(
            "Display Name",
            value=st.session_state.chat_username,
            max_chars=30,
        )
        st.session_state.chat_country = p_col2.text_input(
            "University / School / Country (optional)",
            value=st.session_state.chat_country,
            placeholder="e.g., Makerere • Uganda",
            max_chars=40,
        )
        avatar_file = st.file_uploader(
            "Upload Profile Picture (auto-compressed to 96×96 JPEG)",
            type=["png", "jpg", "jpeg", "webp"],
            key="global_avatar_upload",
        )
        if avatar_file is not None:
            st.session_state.chat_avatar_b64 = compress_image(avatar_file, max_size=96)
            st.success("Profile picture updated!")

    s_col, r_col = st.columns([5, 1])
    chat_search = s_col.text_input(
        "🔍 Search global messages",
        placeholder="Search topics, formulas, or students...",
        label_visibility="collapsed",
    )
    if r_col.button("🔄 Refresh", use_container_width=True):
        st.rerun()

    messages = load_global_messages(limit=60)
    if not messages:
        st.info("No messages yet. Start the physics discussion below!")

    for _, uname, ucountry, uavatar, umsg, utime in messages:
        if chat_search and (
            chat_search.lower() not in (umsg or "").lower()
            and chat_search.lower() not in (uname or "").lower()
            and chat_search.lower() not in (ucountry or "").lower()
        ):
            continue

        safe_name = html.escape(uname or "Physicist")
        safe_country = html.escape(ucountry or "")
        safe_time = html.escape(str(utime or ""))
        badge = f" • <span style='color:#00E5FF;'>{safe_country}</span>" if safe_country else ""

        with st.container(border=True):
            top_c1, top_c2 = st.columns([1, 11])
            with top_c1:
                if uavatar:
                    st.markdown(
                        f'<img src="data:image/jpeg;base64,{uavatar}" '
                        f'style="width:40px;height:40px;border-radius:50%;object-fit:cover;border:1px solid #333;">',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown("⚛️")
            with top_c2:
                st.markdown(
                    f"**{safe_name}**{badge} <span style='color:#777;font-size:0.8rem;'>({safe_time})</span>",
                    unsafe_allow_html=True,
                )
                st.markdown(to_katex(umsg or ""))

    ask_ai_in_room = st.checkbox("🤖 Also ask Physics Room AI to reply in chat", value=False)
    new_msg = st.chat_input("Share a physics question, derivation, or insight with the room...")

    if new_msg:
        clean_name = (st.session_state.chat_username or "Physicist").strip() or "Physicist"
        clean_country = (st.session_state.chat_country or "").strip()
        save_global_message(
            clean_name,
            clean_country,
            st.session_state.chat_avatar_b64,
            new_msg.strip(),
        )

        if ask_ai_in_room and client:
            try:
                res = client.chat.completions.create(
                    model="openai/gpt-oss-120b",
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are Physics Room AI participating in a global student study chatroom. "
                                "Give a concise, helpful physics answer using $...$ and $$...$$ LaTeX."
                            ),
                        },
                        {"role": "user", "content": new_msg.strip()},
                    ],
                    temperature=0.3,
                    max_tokens=1024,
                )
                ai_reply = res.choices[0].message.content or ""
                if ai_reply:
                    save_global_message("⚛️ Physics Room AI", "Global Tutor", "", ai_reply)
            except Exception as e:
                st.error(f"AI reply error: {e}")

        st.rerun()
