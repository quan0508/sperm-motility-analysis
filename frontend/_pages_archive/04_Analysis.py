import streamlit as st
import pandas as pd
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from frontend.client import api

st.title("Analysis")

if "token" not in st.session_state or not st.session_state["token"]:
    st.warning("Please login on the Auth page.")
else:
    analysis_id = st.text_input("Analysis ID")
    if st.button("Load Analysis") and analysis_id:
        try:
            a = api.get_analysis(st.session_state["token"], analysis_id)
            st.subheader("Summary")
            st.json(a["summary"])
        except Exception as e:
            st.error(str(e))

    st.markdown("---")
    st.info("Use the Jobs page to get job status. When succeeded, list analyses via an API client or add a listing UI.")
