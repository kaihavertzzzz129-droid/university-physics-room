import base64
import io
import re
import sqlite3
from datetime import datetime
from PIL import Image
from pypdf import PdfReader

DB_PATH = "physics_room-v2.db"


def init_db():
    """Initialize SQLite database for the Global Physicist Chatroom."""
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL,
                origin TEXT,
                level TEXT NOT NULL,
                avatar_b64 TEXT,
                content TEXT NOT NULL,
                attachment_text TEXT,
                is_ai INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_message(sender, origin, level, avatar_b64, content, attachment_text="", is_ai=0):
    """Insert a new message into SQLite safely."""
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO messages (sender, origin, level, avatar_b64, content, attachment_text, is_ai, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sender,
                origin,
                level,
                avatar_b64,
                content,
                attachment_text,
                is_ai,
                datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            ),
        )
        conn.commit()


def load_messages(level_filter="All", limit=100):
    """Fetch recent messages filtered by study level."""
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        if level_filter == "All":
            c.execute("SELECT * FROM messages ORDER BY id DESC LIMIT ?", (limit,))
        else:
            c.execute(
                "SELECT * FROM messages WHERE level = ? ORDER BY id DESC LIMIT ?",
                (level_filter, limit),
            )
        rows = c.fetchall()
    return list(reversed([dict(r) for r in rows]))


def to_katex(text: str) -> str:
    """Convert LaTeX delimiters \\[...\\] and \\(...\\) into Streamlit KaTeX $$...$$ and $...$."""
    if not text:
        return ""
    text = re.sub(r"\\\[(.*?)\\\]", r"$$\1$$", text, flags=re.DOTALL)
    text = re.sub(r"\\\((.*?)\\\)", r"$\1$", text, flags=re.DOTALL)
    return text


def compress_avatar(uploaded_file) -> str:
    """Resize uploaded avatar to 96x96 JPEG and return Base64 string."""
    if uploaded_file is None:
        return ""
    img = Image.open(uploaded_file).convert("RGB")
    img = img.resize((96, 96), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def extract_pdf_text(uploaded_pdf, max_chars=8000) -> str:
    """Extract text from an uploaded PDF using pypdf."""
    if uploaded_pdf is None:
        return ""
    reader = PdfReader(uploaded_pdf)
    extracted = []
    for idx, page in enumerate(reader.pages):
        page_text = page.extract_text() or ""
        if page_text.strip():
            extracted.append(f"--- Page {idx + 1} ---\n{page_text.strip()}")
        if sum(len(x) for x in extracted) >= max_chars:
            break
    full_text = "\n\n".join(extracted)
    return full_text[:max_chars]


# 20 Undergraduate Physics Courses (Year 1 - Year 3)
COURSES = {
    "Year 1": [
        "PHY 1101: Classical Mechanics & Properties of Matter",
        "PHY 1102: Electricity & Magnetism I",
        "PHY 1103: Geometrical & Physical Optics",
        "PHY 1104: Mathematical Methods for Physicists I",
        "PHY 1201: Thermal Physics & Kinetic Theory",
        "PHY 1202: Waves, Vibrations & Acoustics",
        "PHY 1203: Modern Physics & Special Relativity",
    ],
    "Year 2": [
        "PHY 2101: Classical Electrodynamics",
        "PHY 2102: Quantum Mechanics I",
        "PHY 2103: Mathematical Methods for Physicists II",
        "PHY 2104: Analogue & Digital Electronics",
        "PHY 2201: Thermodynamics & Statistical Mechanics",
        "PHY 2202: Computational Physics & Numerical Methods",
        "PHY 2203: Solid State & Crystal Physics",
    ],
    "Year 3": [
        "PHY 3101: Quantum Mechanics II",
        "PHY 3102: Nuclear & Particle Physics",
        "PHY 3103: Lagrangian & Hamiltonian Dynamics",
        "PHY 3201: Astrophysics & Cosmology",
        "PHY 3202: Plasma Physics & Fluid Dynamics",
        "PHY 3203: Condensed Matter & Semiconductor Devices",
    ],
}


# Textbooks by Study Level
TEXTBOOKS = {
    "O-Level": [
        "Complete Physics for Cambridge IGCSE — Stephen Pople",
        "Principles of Physics (O-Level) — M. Nelkon",
        "NCDC New Lower Secondary Physics Learner's Books 1–4 (Uganda CBC)",
        "Longhorn Secondary Physics (Competency-Based Curriculum)",
    ],
    "A-Level": [
        "Advanced Level Physics — Nelkon & Parker",
        "Calculations for A-Level Physics — T.L. Lowe & J.F. Rounce",
        "University Physics with Modern Physics — Young & Freedman",
        "Principles of Physics — Halliday, Resnick & Walker",
    ],
    "University": [
        "Introduction to Electrodynamics — David J. Griffiths",
        "Introduction to Quantum Mechanics — David J. Griffiths",
        "Classical Mechanics — John R. Taylor",
        "An Introduction to Thermal Physics — Daniel V. Schroeder",
        "Mathematical Methods for Physicists — Arfken, Weber & Harris",
    ],
}


# UNEB Competency-Based Curriculum (CBC) Past Paper Blueprints & Repositories
UNEB_CBC_PAPERS = {
    "O-Level (UCE CBC)": {
        "papers": [
            {
                "code": "535/1 — Physics Theory (2 hrs 30 mins)",
                "structure": "7 scenario-based items; candidates answer 5 items across Light, Sound, Heat, Electricity, Magnetism, Radioactivity, and Space Physics.",
                "sample_prompt": (
                    "Scenario (UCE 535/1 Style): During a heavy thunderstorm in Kisolo, a school's solar inverter system "
                    "trips whenever lightning strikes nearby, and students notice they hear thunder 4.5 seconds after seeing the flash. "
                    "Meanwhile, the school administration wants to install curved security mirrors at a blind corner near the gate. "
                    "Task: Using physics principles, (a) determine the distance of the lightning strike (speed of sound = 330 m/s), "
                    "(b) explain why surge protectors/earthing are critical for the solar setup, and (c) recommend and justify the mirror type."
                ),
            },
            {
                "code": "535/2 — Physics Practical (2 hrs)",
                "structure": "2 real-world investigative scenario items; candidates answer 1 (includes 15-minute planning phase, apparatus setup, data table, and graph analysis).",
                "sample_prompt": (
                    "Scenario (UCE 535/2 Style): A local carpenter needs to verify whether a batch of wooden meter rules is uniform before "
                    "using them as balance beams. Design a practical investigation using a knife-edge pivot and a known 50 g mass to determine "
                    "the mass and center of gravity of the rule, including your variables, procedure, table headers, and graph axes."
                ),
            },
        ],
        "links": [
            ("UNEB Official NLSC Sample Papers", "https://uneb.ac.ug"),
            ("Sharebility Uganda CBC Past Papers", "https://sharebility.net"),
            ("Uganda Papers — UCE Physics Archive", "https://ugandapapers.co.ug"),
        ],
    },
    "A-Level (UACE CBC)": {
        "papers": [
            {
                "code": "P510/1 — Physics Theory (3 hrs)",
                "structure": "4 sections aligned with NCDC Constructs (Force & Motion, Energy & Waves, Charges & Fields, Matter & Particles); answer 1 scenario/analytical question per section.",
                "sample_prompt": (
                    "Scenario (UACE P510/1 Style): Engineers designing a hydroelectric penstock down a steep escarpment must ensure "
                    "the pipe walls withstand hydrostatic surge pressures while maximizing turbine kinetic power. "
                    "Task: Derive the power delivered to the turbine accounting for head loss, evaluate Bernoulli pressure drops at a constriction, "
                    "and explain how step-up transformers minimize transmission losses over 120 km."
                ),
            },
            {
                "code": "P510/2 — Physics Practical (3 hrs 15 mins)",
                "structure": "Laboratory investigation testing experimental design, error propagation, linearization of non-linear laws, and physical constant determination.",
                "sample_prompt": (
                    "Scenario (UACE Practical Style): Given a damped spring-mass oscillator in a viscous fluid, outline how you would "
                    "measure the decay constant $\\lambda$, linearize the amplitude equation $A = A_0 e^{-\\lambda t}$, and compute fractional uncertainty."
                ),
            },
        ],
        "links": [
            ("UNEB Official Sample Papers Portal", "https://uneb.ac.ug"),
            ("Sharebility Uganda A-Level Resources", "https://sharebility.net"),
        ],
    },
}
