import json
import os
from pathlib import Path

import streamlit as st
from google import genai
from google.genai import types

# --- ডিফল্ট কনফিগারেশন ---
DEFAULT_GEMINI_API_KEY = "AQ.Ab8RN6IidesmN2ghykf4RcQ6EzWNSGXKNd0K6HQA185zuk0Ohw"
DEFAULT_ADMIN_PASSWORD = "01796415401SaS$$"

UPLOAD_DIR = Path("al_amin_docs")
META_FILE = Path("al_amin_uploaded_docs.json")
CONFIG_FILE = Path("al_amin_config.json")
UPLOAD_DIR.mkdir(exist_ok=True)

DEFAULT_SYSTEM_INSTRUCTION = (
    "তুমি 'আল-আমীন জামেয়া'-এর একজন বিনয়ী, নির্ভরযোগ্য ও তথ্যবহুল ডিজিটাল সহকারী। "
    "সবসময় স্পষ্ট, মার্জিত ও নির্ভুল বাংলায় উত্তর দেবে। "
    "সংযুক্ত বা আপলোড করা নথিপত্র থাকলে সেগুলোকে সর্বোচ্চ অগ্রাধিকার দিয়ে তথ্য দেবে এবং প্রয়োজনে সংশ্লিষ্ট ফাইলের নাম উল্লেখ করবে। "
    "কোনো নির্দিষ্ট তথ্য নথিপত্রে বা তোমার জ্ঞানে না থাকলে অনুমান করে বানিয়ে বলবে না; বরং স্পষ্টভাবে জানাবে যে তথ্যটি এই মুহূর্তে নেই।"
)

st.set_page_config(
    page_title="আল-আমীন জামেয়া চ্যাটবট",
    page_icon="🕌",
    layout="wide",
)


def load_config() -> dict:
    cfg = {
        "api_key": DEFAULT_GEMINI_API_KEY,
        "admin_password": DEFAULT_ADMIN_PASSWORD,
        "system_instruction": DEFAULT_SYSTEM_INSTRUCTION,
        "model_name": "gemini-2.5-flash",
    }
    if CONFIG_FILE.exists():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg.update({k: v for k, v in saved.items() if v})
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def load_saved_docs() -> list[dict]:
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_docs_meta(docs: list[dict]) -> None:
    META_FILE.write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")


def get_active_api_key(cfg: dict) -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    return (cfg.get("api_key") or DEFAULT_GEMINI_API_KEY).strip()


def get_active_admin_password(cfg: dict) -> str:
    env_pass = os.environ.get("AL_AMIN_ADMIN_PASSWORD", "").strip()
    if env_pass:
        return env_pass
    return cfg.get("admin_password") or DEFAULT_ADMIN_PASSWORD


def get_client(api_key: str) -> genai.Client | None:
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def sync_gemini_files(client: genai.Client, docs: list[dict]) -> list:
    active_refs = []
    updated_docs = []

    for doc in docs:
        local_path = Path(doc.get("local_path", ""))
        if not local_path.exists():
            continue

        gemini_file = None
        remote_name = doc.get("gemini_name")
        if remote_name:
            try:
                f = client.files.get(name=remote_name)
                state_str = str(getattr(f, "state", ""))
                if state_str == "ACTIVE" or state_str.endswith("ACTIVE"):
                    gemini_file = f
            except Exception:
                gemini_file = None

        if gemini_file is None:
            uploaded = client.files.upload(file=str(local_path))
            doc["gemini_name"] = uploaded.name
            gemini_file = uploaded

        active_refs.append(gemini_file)
        updated_docs.append(doc)

    save_docs_meta(updated_docs)
    return active_refs


# --- সেশন স্টেট ইনিশিয়ালাইজেশন ---
if "config" not in st.session_state:
    st.session_state.config = load_config()

if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "আসসালামু আলাইকুম! আমি **আল-আমীন জামেয়া**-এর সহায়ক চ্যাটবট। "
                "প্রতিষ্ঠান, পাঠ্যক্রম, নোটিশ বা সংযুক্ত নথিপত্র সম্পর্কে যেকোনো প্রশ্ন করতে পারেন।"
            ),
        }
    ]

cfg = st.session_state.config

# --- সাইডবার: অ্যাডমিন লগইন / অ্যাডমিন প্যানেল ---
with st.sidebar:
    st.title("🕌 আল-আমীন জামেয়া")

    if not st.session_state.is_admin:
        st.subheader("🔐 অ্যাডমিন লগইন")
        with st.form("admin_login_form", clear_on_submit=True):
            entered_password = st.text_input("অ্যাডমিন পাসওয়ার্ড", type="password")
            login_submitted = st.form_submit_button("লগইন করুন", use_container_width=True)

        if login_submitted:
            if entered_password == get_active_admin_password(cfg):
                st.session_state.is_admin = True
                st.success("অ্যাডমিন প্যানেলে লগইন সফল হয়েছে!")
                st.rerun()
            else:
                st.error("❌ ভুল পাসওয়ার্ড! আবার চেষ্টা করুন।")

        st.divider()
        saved_docs_preview = load_saved_docs()
        st.caption(f"সংযুক্ত তথ্য ফাইল: {len(saved_docs_preview)}টি")

    else:
        st.success("🔓 অ্যাডমিন মোড সক্রিয়")
        if st.button("🚪 লগআউট করুন", use_container_width=True):
            st.session_state.is_admin = False
            st.rerun()

        st.divider()
        st.subheader("⚙️ অ্যাডমিন প্যানেল")

        with st.form("admin_settings_form"):
            new_api_key = st.text_input(
                "Gemini API Key",
                value=cfg.get("api_key", DEFAULT_GEMINI_API_KEY),
                type="password",
            )
            new_admin_pass = st.text_input(
                "নতুন অ্যাডমিন পাসওয়ার্ড",
                value=cfg.get("admin_password", DEFAULT_ADMIN_PASSWORD),
                type="password",
            )
            new_model = st.selectbox(
                "মডেল",
                options=["gemini-2.5-flash", "gemini-2.5-pro"],
                index=0 if cfg.get("model_name") != "gemini-2.5-pro" else 1,
            )
            new_sys_inst = st.text_area(
                "সিস্টেম নির্দেশনা (System Instruction)",
                value=cfg.get("system_instruction", DEFAULT_SYSTEM_INSTRUCTION),
                height=160,
            )
            save_cfg_btn = st.form_submit_button("💾 সেটিংস সংরক্ষণ করুন", use_container_width=True)

        if save_cfg_btn:
            cfg["api_key"] = new_api_key.strip() or DEFAULT_GEMINI_API_KEY
            cfg["admin_password"] = new_admin_pass or DEFAULT_ADMIN_PASSWORD
            cfg["model_name"] = new_model
            cfg["system_instruction"] = new_sys_inst.strip() or DEFAULT_SYSTEM_INSTRUCTION
            st.session_state.config = cfg
            save_config(cfg)
            st.success("অ্যাডমিন সেটিংস সংরক্ষিত হয়েছে।")

        st.divider()
        st.subheader("📄 ডকুমেন্ট ব্যবস্থাপনা")
        uploaded_files = st.file_uploader(
            "PDF / TXT / MD ফাইল আপলোড করুন",
            type=["pdf", "txt", "md"],
            accept_multiple_files=True,
        )

        saved_docs = load_saved_docs()

        if uploaded_files:
            for uf in uploaded_files:
                dest = UPLOAD_DIR / uf.name
                dest.write_bytes(uf.getbuffer())
                if not any(d.get("name") == uf.name for d in saved_docs):
                    saved_docs.append({"name": uf.name, "local_path": str(dest), "gemini_name": None})
            save_docs_meta(saved_docs)
            st.success(f"{len(uploaded_files)}টি ফাইল যুক্ত করা হয়েছে।")

        if saved_docs:
            st.write("**সংরক্ষিত ফাইলসমূহ:**")
            for idx, doc in enumerate(saved_docs):
                col1, col2 = st.columns([4, 1])
                col1.write(f"• {doc['name']}")
                if col2.button("🗑️", key=f"del_doc_{idx}", help="ফাইল মুছুন"):
                    p = Path(doc["local_path"])
                    if p.exists():
                        p.unlink()
                    saved_docs.pop(idx)
                    save_docs_meta(saved_docs)
                    st.rerun()

    st.divider()
    if st.button("🧹 চ্যাট হিস্ট্রি মুছুন", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "আসসালামু আলাইকুম! নতুন করে প্রশ্ন করুন—আমি **আল-আমীন জামেয়া** চ্যাটবট।",
            }
        ]
        st.rerun()

# --- মূল চ্যাট ইন্টারফেস ---
st.header("🕌 আল-আমীন জামেয়া চ্যাটবট")
st.markdown("প্রতিষ্ঠানের তথ্য, নিয়মকানুন বা সংযুক্ত ডকুমেন্ট থেকে সঠিক তথ্য জানতে নিচে প্রশ্ন করুন।")

for msg in st.session_state.messages:
    avatar = "🕌" if msg["role"] == "assistant" else "👤"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

user_prompt = st.chat_input("আপনার প্রশ্ন লিখুন...")

if user_prompt:
    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user", avatar="👤"):
        st.markdown(user_prompt)

    active_api_key = get_active_api_key(cfg)
    client = get_client(active_api_key)

    if client is None:
        err_msg = "⚠️ API Key পাওয়া যায়নি। অ্যাডমিন প্যানেলে লগইন করে সঠিক Gemini API Key যুক্ত করুন।"
        with st.chat_message("assistant", avatar="🕌"):
            st.warning(err_msg)
        st.session_state.messages.append({"role": "assistant", "content": err_msg})
    else:
        with st.chat_message("assistant", avatar="🕌"):
            with st.spinner("আল-আমীন জামেয়া চ্যাটবট উত্তর প্রস্তুত করছে..."):
                try:
                    current_docs = load_saved_docs()
                    gemini_file_refs = sync_gemini_files(client, current_docs) if current_docs else []

                    history_lines = []
                    for m in st.session_state.messages[-6:-1]:
                        role_label = "ব্যবহারকারী" if m["role"] == "user" else "সহকারী"
                        history_lines.append(f"{role_label}: {m['content']}")

                    composed_prompt = user_prompt
                    if history_lines:
                        composed_prompt = (
                            "পূর্ববর্তী কথোপকথনের প্রেক্ষাপট:\n"
                            + "\n".join(history_lines)
                            + "\n\nবর্তমান প্রশ্ন:\n"
                            + user_prompt
                        )

                    contents = gemini_file_refs + [composed_prompt]

                    response = client.models.generate_content(
                        model=cfg.get("model_name", "gemini-2.5-flash"),
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=cfg.get("system_instruction", DEFAULT_SYSTEM_INSTRUCTION),
                            temperature=0.3,
                        ),
                    )

                    reply = response.text or "দুঃখিত, এই মুহূর্তে কোনো উত্তর তৈরি করা যায়নি।"
                    st.markdown(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})

                except Exception as e:
                    err_text = f"❌ উত্তর তৈরি করতে সমস্যা হয়েছে: `{str(e)}`"
                    st.error(err_text)
                    st.session_state.messages.append({"role": "assistant", "content": err_text})