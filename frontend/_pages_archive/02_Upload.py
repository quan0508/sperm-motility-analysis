import streamlit as st
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from frontend.client import api

st.title("Upload & Analyze")

if "token" not in st.session_state or not st.session_state["token"]:
    st.warning("Please login on the Auth page.")
else:
    file = st.file_uploader("Video file", type=["mp4","avi","mov","mkv","webm"]) 
    fps = st.number_input("Frame rate (fps)", min_value=1.0, value=50.0)
    um_per_px = st.number_input("Microns per pixel", min_value=0.001, value=0.2, format="%.4f")
    notes = st.text_input("Notes", value="")

    if st.button("Upload & Create Job") and file is not None:
        try:
            up = api.upload_video(st.session_state["token"], file.name, file.getvalue(), fps, um_per_px, notes or None)
            st.success(f"Uploaded video. ID: {up['video_id']}")
            job = api.create_job(st.session_state["token"], up["video_id"]) 
            st.session_state["last_job_id"] = job["id"]
            st.info(f"Job queued: {job['id']}")
        except Exception as e:
            st.error(str(e))

    if "last_job_id" in st.session_state:
        st.write(f"Last job id: {st.session_state['last_job_id']}")
