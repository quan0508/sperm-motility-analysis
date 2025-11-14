import time
import streamlit as st
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from frontend.client import api

st.title("Jobs")

if "token" not in st.session_state or not st.session_state["token"]:
    st.warning("Please login on the Auth page.")
else:
    job_id = st.text_input("Job ID", value=st.session_state.get("last_job_id", ""))
    auto_refresh = st.checkbox("Auto refresh", value=True)

    if st.button("Check Status") and job_id:
        try:
            job = api.get_job(st.session_state["token"], job_id)
            st.write(job)
        except Exception as e:
            st.error(str(e))

    if auto_refresh and job_id:
        ph = st.empty()
        for _ in range(30):  # ~30 seconds
            try:
                job = api.get_job(st.session_state["token"], job_id)
                ph.write(job)
                if job["status"] in ("succeeded", "failed"):
                    break
            except Exception as e:
                ph.error(str(e))
                break
            time.sleep(1.0)
