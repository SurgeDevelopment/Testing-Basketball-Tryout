import io
import json
import hashlib
from typing import List

import streamlit as st
from PIL import Image
from streamlit.components.v1 import html

st.set_page_config(page_title="Training Camp — Athlete Notes", layout="wide")

# ---------- Helpers ----------
def file_sha1(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(data)
    return h.hexdigest()

def load_image(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")

def init_state():
    if "images" not in st.session_state:
        st.session_state.images = []  # [{'name': str, 'data': bytes, 'hash': str}]
    if "idx" not in st.session_state:
        st.session_state.idx = 0
    if "notes" not in st.session_state:
        st.session_state.notes = {}  # {hash: "note text"}
    if "dirty" not in st.session_state:
        st.session_state.dirty = False

def add_images(files: List[st.runtime.uploaded_file_manager.UploadedFile]):
    new = 0
    for f in files:
        data = f.read()
        h = file_sha1(data)
        # Avoid duplicates by hash
        if all(img["hash"] != h for img in st.session_state.images):
            st.session_state.images.append({"name": f.name, "data": data, "hash": h})
            new += 1
    if new:
        st.session_state.dirty = True

def ensure_idx_in_bounds():
    if not st.session_state.images:
        st.session_state.idx = 0
        return
    st.session_state.idx = max(0, min(st.session_state.idx, len(st.session_state.images) - 1))

def goto(i: int):
    st.session_state.idx = i
    ensure_idx_in_bounds()

def prev_img():
    if st.session_state.images:
        st.session_state.idx = (st.session_state.idx - 1) % len(st.session_state.images)

def next_img():
    if st.session_state.images:
        st.session_state.idx = (st.session_state.idx + 1) % len(st.session_state.images)

def delete_current():
    if st.session_state.images:
        h = st.session_state.images[st.session_state.idx]["hash"]
        # Remove image
        st.session_state.images.pop(st.session_state.idx)
        # Remove associated note
        st.session_state.notes.pop(h, None)
        ensure_idx_in_bounds()

def export_notes_json() -> str:
    payload = {
        "notes": st.session_state.notes,
        "images": [
            {"name": img["name"], "hash": img["hash"]}
            for img in st.session_state.images
        ],
        "meta": {"app": "bball-notes", "version": 1},
    }
    return json.dumps(payload, indent=2)

def import_notes_json(text: str):
    try:
        payload = json.loads(text)
        if isinstance(payload, dict) and "notes" in payload:
            if isinstance(payload["notes"], dict):
                st.session_state.notes.update(payload["notes"])
                st.session_state.dirty = False
                st.success("Notes imported.")
            else:
                st.error("Invalid notes format in JSON.")
        else:
            st.error("Invalid JSON: missing 'notes' key.")
    except Exception as e:
        st.error(f"Failed to import JSON: {e}")

# ---------- App ----------
init_state()

st.title("🏀 Training Camp — Athlete Photo Notes")
st.caption("Upload player photos, take notes per athlete, and flip through up to 18 players.")

with st.sidebar:
    st.header("Upload & Data")
    files = st.file_uploader(
        "Upload athlete images (JPG/PNG/WebP). You can add more later.",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
    )
    if files:
        add_images(files)
        st.success(f"Added {len(files)} file(s).")

    st.write("---")
    st.subheader("Notes Backup")
    json_text = export_notes_json()
    st.download_button("⬇️ Download notes (JSON)", data=json_text, file_name="athlete_notes.json", mime="application/json")

    imported = st.text_area("Paste previously exported notes JSON to restore", height=120, placeholder='{\n  "notes": { "sha1hash": "Your note..." }\n}')
    if st.button("Import notes"):
        import_notes_json(imported)

    st.write("---")
    st.subheader("Session")
    st.toggle("Wrap note text", value=True, key="wrap_text")
    if st.button("🗑️ Delete current athlete"):
        delete_current()

# Early exit if no images
if not st.session_state.images:
    st.info("Upload athlete images in the sidebar to get started.")
    st.stop()

ensure_idx_in_bounds()
total = len(st.session_state.images)
current = st.session_state.images[st.session_state.idx]
img = load_image(current["data"])

# ---------- Keyboard navigation (← →) ----------
html(
    '''
    <script>
    const doc = window.parent.document;
    function sendClick(label) {
        const buttons = Array.from(doc.querySelectorAll('button'));
        const target = buttons.find(b => b.innerText.trim() === label);
        if (target) target.click();
    }
    doc.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowLeft')  { sendClick('⬅️ Prev'); }
        if (e.key === 'ArrowRight') { sendClick('Next ➡️'); }
    });
    </script>
    ''',
    height=0,
)

# ---------- Layout ----------
left, right = st.columns([7,5], gap="large")

with left:
    st.markdown(f"**Athlete {st.session_state.idx + 1} of {total}**  \n`{current['name']}`")
    st.image(img, use_column_width=True, clamp=True)

    c1, c2, c3 = st.columns([1, 3, 1])
    with c1:
        if st.button("⬅️ Prev"):
            prev_img()
            st.experimental_rerun()
    with c3:
        if st.button("Next ➡️"):
            next_img()
            st.experimental_rerun()

    # Quick thumbnail row (first 10)
    st.write("")
    thumbs = st.container()
    with thumbs:
        max_thumbs = min(10, total)
        cols = st.columns(max_thumbs)
        for i in range(max_thumbs):
            idx = (st.session_state.idx + i) % total
            im = load_image(st.session_state.images[idx]["data"]).copy()
            im.thumbnail((160, 160))
            with cols[i]:
                if st.button(f"{idx+1}", help=st.session_state.images[idx]["name"]):
                    goto(idx)
                    st.experimental_rerun()
                st.image(im, use_column_width=True)

with right:
    st.subheader("Notes")
    key = current["hash"]
    existing = st.session_state.notes.get(key, "")
    note = st.text_area(
        "Write your observations for this athlete (auto-saved).",
        value=existing,
        height=300,
        key=f"note_{key}",
    )
    if note != existing:
        st.session_state.notes[key] = note
        st.session_state.dirty = True

    st.caption("Tips: Use the **Left/Right arrow keys** to flip athletes. Download your notes in the sidebar to back them up.")

# Footer
st.write("---")
st.write("Built for training camp: simple, fast, and local to your session. Export notes to keep them.")
