import base64, os, re, sqlite3
from datetime import datetime, timezone
import streamlit as st
from groq import Groq
from pypdf import PdfReader

st.set_page_config(page_title="Physics Room", page_icon="⚛️", layout="wide")

st.markdown("""
<style>
.stApp, [data-testid="stHeader"] { background-color: #000000 !important; color: #FFFFFF !important; }
[data-testid="stSidebar"], [data-testid="stToolbar"], #MainMenu { display: none !important; }
h1, h2, h3, h4, h5, h6, p, label, span, div { color: #FFFFFF !important; }
.center-brand { text-align: center; font-size: 1.25rem; font-weight: 700; padding-top: 8px; letter-spacing: 0.3px; }
.hero-greeting { text-align: center; font-size: 1.65rem; font-weight: 500; line-height: 1.4; margin-top: 16vh; margin-bottom: 12vh; }
.hero-sub { font-size: 0.95rem; color: #9AA0A6 !important; font-weight: 400; display: block; margin-top: 6px; }
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"], [data-baseweb="popover"] div {
    background-color: #16171A !important; color: #FFFFFF !important; border: 1px solid #2E3035 !important; border-radius: 16px !important;
}
.st-key-menu_toggle { position: fixed !important; top: 10px !important; left: 12px !important; z-index: 999999 !important; width: 46px !important; }
.st-key-menu_toggle button { background-color: transparent !important; border: none !important; font-size: 1.25rem !important; padding: 4px 8px !important; line-height: 1 !important; }
.st-key-plus_btn { position: fixed !important; bottom: 16px !important; left: 12px !important; z-index: 999998 !important; width: 44px !important; }
.st-key-plus_btn button { background-color: #16171A !important; border: 1px solid #2E3035 !important; border-radius: 50% !important; height: 44px !important; width: 44px !important; padding: 0 !important; }
[data-testid="stChatMessage"] { background-color: transparent !important; padding: 6px 0 !important; }
[data-testid="stChatInput"] { background-color: #16171A !important; border: 1px solid #2E3035 !important; border-radius: 32px !important; }
.st-key-study_chat_in [data-testid="stChatInput"] { margin-left: 52px !important; }
.stButton > button { background-color: #16171A !important; border: 1px solid #2E3035 !important; border-radius: 22px !important; color: #FFFFFF !important; }
.inbox-card { display: flex; align-items: center; gap: 10px; background-color: #121316; border: 1px solid #26282C; border-radius: 14px; padding: 8px 12px; margin-bottom: 6px; }
.online-dot { height: 9px; width: 9px; background-color: #22C55E; border-radius: 50%; display: inline-block; margin-left: 5px; }
.wa-avatar { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; border: 1px solid #3C4043; }
.msg-left { background-color: #1E2025; border: 1px solid #2E3035; border-radius: 18px 18px 18px 4px; padding: 10px 14px; margin-bottom: 4px; max-width: 85%; }
.msg-right { background: linear-gradient(135deg, #2563EB, #4F46E5); border-radius: 18px 18px 4px 18px; padding: 10px 14px; margin-bottom: 4px; margin-left: auto; max-width: 85%; }
.wa-sticker { font-size: 2.3rem; display: block; }
</style>
""", unsafe_allow_html=True)

def db():
    conn = sqlite3.connect("physics_room-v2.db")
    cols = [r[1] for r in conn.execute("PRAGMA table_info(chat_history)").fetchall()]
    if cols and "role" not in cols:
        conn.execute("DROP TABLE chat_history")
    conn.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, level TEXT, topic TEXT, role TEXT, content TEXT)")
    gcols = [r[1] for r in conn.execute("PRAGMA table_info(global_room)").fetchall()]
    if gcols and "reactions" not in gcols:
        conn.execute("DROP TABLE global_room")
    conn.execute("CREATE TABLE IF NOT EXISTS global_room (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, country TEXT, level TEXT, tag TEXT, message TEXT, img_b64 TEXT, avatar_b64 TEXT, is_sticker INTEGER, reactions TEXT, ai_reply TEXT, created_at TEXT)")
    conn.commit()
    return conn

def format_katex(text):
    text = re.sub(r'\\\[(.*?)\\\]', r'$$\1$$', text, flags=re.DOTALL)
    text = re.sub(r'\\\((.*?)\\\)', r'$\1$', text, flags=re.DOTALL)
    return re.sub(r'\[\s*(\\.*?)\s*\]', r'$$\1$$', text, flags=re.DOTALL)

api_key = st.secrets.get("GROQ_API_KEY", os.environ.get("GROQ_API_KEY", ""))

def ask_groq(prompt, sys_p, img_b=None, mime="image/jpeg"):
    if not api_key:
        return "⚠️ Missing `GROQ_API_KEY` in Streamlit Secrets."
    try:
        client = Groq(api_key=api_key)
        if img_b:
            b64 = base64.b64encode(img_b).decode()
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}]
            model_id = "meta-llama/llama-4-scout-17b-16e-instruct"
        else:
            msgs = [{"role": "system", "content": sys_p}, {"role": "user", "content": prompt}]
            model_id = "openai/gpt-oss-120b"
        res = client.chat.completions.create(model=model_id, messages=msgs, temperature=0.3)
        return format_katex(res.choices[0].message.content)
    except Exception as e:
        return f"⚠️ API Error: {e}"

SYLLABI = {
    "High School - O-Level": ["Mechanics & Motion", "Work, Energy & Power", "Heat & Thermodynamics", "Waves, Sound & Light", "Electricity & Magnetism", "Modern Physics & Radioactivity"],
    "High School - A-Level": ["Kinematics & Dynamics", "Circular Motion & Gravitation", "Simple Harmonic Motion & Waves", "Optics & Electromagnetic Spectrum", "Thermal Physics & Kinetic Theory", "Electric Fields, Capacitance & Current", "Magnetic Fields & Electromagnetic Induction", "Quantum & Nuclear Physics"],
    "University Physics": ["Classical Mechanics (Lagrangian & Hamiltonian)", "Electromagnetism (Maxwell's Equations)", "Quantum Mechanics (Schrödinger & Operators)", "Statistical Mechanics & Thermodynamics", "Solid State Physics & Superconductivity", "Optics, Relativity & Mathematical Physics"]
}

ALT_BOOKS = {
    "High School - O-Level": ["• **Ordinary Level Physics** — A.F. Abbott", "• **Complete Physics for Cambridge IGCSE** — Stephen Pople", "• **Principles of Physics** — M. Nelkon"],
    "High School - A-Level": ["• **Advanced Level Physics** — Nelkon & Parker", "• **Calculations for A-Level Physics** — T.L. Lowe & J.F. Rounce", "• **University Physics** — Young & Freedman"],
    "University Physics": ["• **Classical Mechanics** — Herbert Goldstein", "• **Introduction to Electrodynamics** — David J. Griffiths", "• **Introduction to Quantum Mechanics** — David J. Griffiths", "• **Solid State Physics** — Charles Kittel"]
}
for k, v in [("page", "study"), ("menu_open", False), ("plus_open", False), ("level", "High School - O-Level"), ("topic", "Mechanics & Motion"), ("user_name", "Student"), ("user_country", "Uganda"), ("avatar_b64", ""), ("active_peer", "All")]:
    if k not in st.session_state:
        st.session_state[k] = v

if st.button("☰", key="menu_toggle"):
    st.session_state.menu_open = not st.session_state.menu_open

if st.session_state.menu_open:
    with st.container(border=True):
        nl = st.selectbox("1️⃣ Study Level:", list(SYLLABI.keys()), index=list(SYLLABI.keys()).index(st.session_state.level))
        if nl != st.session_state.level:
            st.session_state.level, st.session_state.topic, st.session_state.page = nl, SYLLABI[nl][0], "study"
            st.rerun()
        nt = st.selectbox("2️⃣ Topic:", SYLLABI[st.session_state.level], index=SYLLABI[st.session_state.level].index(st.session_state.topic))
        if nt != st.session_state.topic:
            st.session_state.topic, st.session_state.page = nt, "study"
            st.rerun()
        if st.button("3️⃣ 🌍 Global Chat Room", use_container_width=True):
            st.session_state.page, st.session_state.menu_open = "chat_room", False
            st.rerun()
        with st.expander("4️⃣ 📖 Alternative Books"):
            for b in ALT_BOOKS[st.session_state.level]:
                st.markdown(b)
        if st.button("5️⃣ 🗑️ Clear Current Topic Chat", use_container_width=True):
            c = db()
            c.execute("DELETE FROM chat_history WHERE level=? AND topic=?", (st.session_state.level, st.session_state.topic))
            c.commit()
            c.close()
            st.session_state.menu_open = False
            st.rerun()

if st.session_state.page == "chat_room":
    st.markdown("<div class='center-brand'>🌍 Physics Room • Global Chat</div>", unsafe_allow_html=True)
    n1, n2 = st.columns([1, 1])
    if n1.button("← Back to Physics Room", use_container_width=True):
        st.session_state.page = "study"
        st.rerun()
    if n2.button("🔄 Refresh", use_container_width=True):
        st.rerun()

    with st.expander("👤 Your Name, Country & Profile Pic", expanded=False):
        p1, p2 = st.columns(2)
        st.session_state.user_name = p1.text_input("Display Name:", value=st.session_state.user_name, key="wa_name")
        st.session_state.user_country = p2.text_input("Country:", value=st.session_state.user_country, key="wa_country")
        av_file = st.file_uploader("Profile Picture:", type=["png", "jpg", "jpeg"], key="wa_av")
        if av_file is not None:
            st.session_state.avatar_b64 = base64.b64encode(av_file.getvalue()).decode()

    c = db()
    rows = list(reversed(c.execute("SELECT id, sender, country, level, tag, message, img_b64, avatar_b64, is_sticker, reactions, ai_reply, created_at FROM global_room ORDER BY id DESC LIMIT 40").fetchall()))
    c.close()

    col_inbox, col_chat = st.columns([1.15, 1.85], gap="medium")

    with col_inbox:
        with st.container(border=True):
            st.markdown("##### INBOX")
            search_q = st.text_input("Search", placeholder="🔍 Search peers...", label_visibility="collapsed", key="inbox_search")
            if st.button("🌐 All Room Messages", use_container_width=True, key="peer_all"):
                st.session_state.active_peer = "All"
            seen_peers = {}
            for r in rows:
                seen_peers[r[1]] = (r[2], r[5], r[7])
            for idx, (peer_name, (p_country, last_msg, p_av)) in enumerate(seen_peers.items()):
                if search_q.strip().lower() in peer_name.lower() or search_q.strip().lower() in p_country.lower():
                    av_img = f"<img src='data:image/jpeg;base64,{p_av}' class='wa-avatar'/>" if p_av else "<span style='font-size:1.4rem;'>🧑‍🎓</span>"
                    preview = (last_msg[:22] + "...") if len(last_msg) > 22 else last_msg
                    st.markdown(f"<div class='inbox-card'>{av_img}<div><b>{peer_name}</b><span class='online-dot'></span><br><span style='opacity:0.65;font-size:0.75rem;'>{p_country} • {preview}</span></div></div>", unsafe_allow_html=True)
                    if st.button(f"Open {peer_name}", key=f"sel_{idx}", use_container_width=True):
                        st.session_state.active_peer = peer_name

    with col_chat:
        with st.container(border=True):
            header_label = "Global Study Room" if st.session_state.active_peer == "All" else st.session_state.active_peer
            st.markdown(f"**{header_label}** <span class='online-dot'></span>", unsafe_allow_html=True)
            st.markdown("---")
            me = st.session_state.user_name.strip() or "Student"
            filtered = [r for r in rows if st.session_state.active_peer == "All" or r[1] == st.session_state.active_peer]
            for mid, sn, sc, slvl, stag, stxt, simg, sav, sstk, sreact, sair, stm in filtered:
                is_me = (sn == me)
                bubble_cls = "msg-right" if is_me else "msg-left"
                body_html = f"<span class='wa-sticker'>{stxt}</span>" if sstk else stxt
                st.markdown(f"<div class='{bubble_cls}'><span style='font-size:0.72rem;opacity:0.75;'><b>{sn}</b> ({sc}) • {stag} • {stm}</span><br>{body_html}</div>", unsafe_allow_html=True)
                if simg:
                    st.image(base64.b64decode(simg), width=230)
                with st.container(horizontal=True):
                    for emo in ["❤️", "👍"]:
                        cnt = sreact.count(emo) if sreact else 0
                        if st.button(f"{emo}{cnt if cnt else ''}", key=f"re_{emo}_{mid}"):
                            c = db()
                            c.execute("UPDATE global_room SET reactions=? WHERE id=?", ((sreact or "") + emo, mid))
                            c.commit()
                            c.close()
                            st.rerun()
                    if not sstk and not sair:
                        if st.button("⚛️ Verify", key=f"verify_{mid}"):
                            with st.spinner("Verifying..."):
                                img_raw = base64.b64decode(simg) if simg else None
                                v_ans = ask_groq(stxt, f"Expert Physics tutor for {slvl}. Verify or solve concisely using KaTeX ($...$ and $$...$$).", img_raw)
                                c = db()
                                c.execute("UPDATE global_room SET ai_reply=? WHERE id=?", (v_ans, mid))
                                c.commit()
                                c.close()
                                st.rerun()
                if not sstk and sair:
                    st.info(f"⚛️ **AI:** {sair}")

            with st.expander("🎭 Stickers & 📷 Attach Picture", expanded=False):
                gtag = st.selectbox("Tag:", ["❓ Need Help", "💡 Study Tip", "📝 Past Paper"], key="g_tag")
                with st.container(horizontal=True):
                    for idx, stk in enumerate(["⚛️", "🔥", "💡", "👏", "🚀", "🧠"]):
                        if st.button(stk, key=f"stk_{idx}"):
                            c = db()
                            c.execute("INSERT INTO global_room (sender, country, level, tag, message, img_b64, avatar_b64, is_sticker, reactions, ai_reply, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (me, st.session_state.user_country.strip() or "Earth", st.session_state.level, gtag, stk, "", st.session_state.avatar_b64, 1, "", "", datetime.now(timezone.utc).strftime("%H:%M UTC")))
                            c.commit()
                            c.close()
                            st.rerun()
                gpic = st.file_uploader("Gallery Picture:", type=["png", "jpg", "jpeg"], key="g_pic")
                gcam = st.camera_input("Snap Photo:", key="g_cam")

            gmsg = st.chat_input("Type a message...", key="global_chat_in")
            if gmsg:
                active_pic = gcam or gpic
                istr = base64.b64encode(active_pic.getvalue()).decode() if active_pic is not None else ""
                c = db()
                c.execute("INSERT INTO global_room (sender, country, level, tag, message, img_b64, avatar_b64, is_sticker, reactions, ai_reply, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (me, st.session_state.user_country.strip() or "Earth", st.session_state.level, gtag, format_katex(gmsg.strip()), istr, st.session_state.avatar_b64, 0, "", "", datetime.now(timezone.utc).strftime("%H:%M UTC")))
                c.commit()
                c.close()
                st.rerun()
else:
    level, topic = st.session_state.level, st.session_state.topic
    st.markdown("<div class='center-brand'>⚛️ Physics Room</div>", unsafe_allow_html=True)

    c = db()
    hist = c.execute("SELECT role, content FROM chat_history WHERE level=? AND topic=? ORDER BY id ASC", (level, topic)).fetchall()
    c.close()

    if not hist:
        st.markdown(f"<div class='hero-greeting'>Hello, Physicist 👋<span class='hero-sub'>Welcome to {level} • {topic}. Ask any question below!</span></div>", unsafe_allow_html=True)
    else:
        for r, msg_c in hist:
            with st.chat_message(r, avatar="🧑‍🎓" if r == "user" else "⚛️"):
                st.markdown(msg_c, unsafe_allow_html=True)

    attached_file, voice_clip, camera_photo = None, None, None
    if st.session_state.plus_open:
        with st.container(border=True):
            t_file, t_cam, t_mic = st.tabs(["📁 Picture / PDF", "📷 Camera", "🎤 Voice"])
            with t_file:
                attached_file = st.file_uploader("Select Picture (PNG, JPG, JPEG) or PDF:", type=["png", "jpg", "jpeg", "pdf"], key="study_up")
            with t_cam:
                camera_photo = st.camera_input("Take Photo", key="study_cam")
            with t_mic:
                voice_clip = st.audio_input("Record Audio", key="study_mic")

    vtxt = ""
    if voice_clip and api_key:
        try:
            vtxt = Groq(api_key=api_key).audio.transcriptions.create(file=("voice.wav", voice_clip.getvalue()), model="whisper-large-v3-turbo").text
        except Exception:
            pass
    if vtxt:
        st.info(f"🎤 {vtxt}")

    has_media = (camera_photo is not None) or (attached_file is not None) or bool(vtxt)
    if has_media:
        st.caption("📎 Work attached — type instructions or tap **↑** in the search bar to submit.")

    if st.button("➕", key="plus_btn"):
        st.session_state.plus_open = not st.session_state.plus_open
        st.rerun()

    tprompt = st.chat_input("Add instructions or press ↑ to submit..." if has_media else "Ask anything", key="study_chat_in")

    fprompt = None
    if tprompt is not None:
        if tprompt.strip():
            fprompt = tprompt.strip()
        elif vtxt:
            fprompt = vtxt
        elif camera_photo is not None or (attached_file is not None and attached_file.type.startswith("image/")):
            fprompt = "Solve the physics problem shown in this uploaded image step-by-step."
        elif attached_file is not None and attached_file.type == "application/pdf":
            fprompt = "Summarize and solve the key physics problems in this uploaded PDF."

    if fprompt:
        c = db()
        c.execute("INSERT INTO chat_history (level, topic, role, content) VALUES (?,?,?,?)", (level, topic, "user", fprompt))
        c.commit()
        c.close()
        with st.chat_message("user", avatar="🧑‍🎓"):
            st.markdown(fprompt)
        sys_p = f"You are an expert Physics tutor for {level}, specializing in {topic}. Answer every question directly and clearly. KATEX RULE: Use $v = u + at$ inline and $$s = ut + \\frac{{1}}{{2}}at^2$$ for blocks. Never use \\[ \\] or \\( \\). DIAGRAM RULE: When a circuit, projectile, wave, ray diagram, pendulum, or force diagram helps, include a clean labeled dark-background inline <svg width='320' height='180' style='background:#16171A;border-radius:12px;border:1px solid #2E3035'> diagram with white/cyan strokes."
        with st.chat_message("assistant", avatar="⚛️"):
            with st.spinner("Thinking..."):
                img = camera_photo or (attached_file if (attached_file and attached_file.type.startswith("image/")) else None)
                if img:
                    ans = ask_groq(fprompt, sys_p, img.getvalue(), img.type)
                else:
                    notes_txt = "".join([p.extract_text() or "" for p in PdfReader(attached_file).pages[:10]])[:6000] if (attached_file and attached_file.type == "application/pdf") else ""
                    ans = ask_groq(fprompt + (f"\n\nNotes:\n{notes_txt}" if notes_txt else ""), sys_p)
                st.markdown(ans, unsafe_allow_html=True)
                c = db()
                c.execute("INSERT INTO chat_history (level, topic, role, content) VALUES (?,?,?,?)", (level, topic, "assistant", ans))
                c.commit()
                c.close()
                st.session_state.plus_open = False
                st.rerun()
