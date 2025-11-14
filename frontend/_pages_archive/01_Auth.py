import streamlit as st
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from frontend.client import api

st.title("Auth")

if "token" not in st.session_state:
    st.session_state["token"] = None

mode = st.radio("Mode", ["Login", "Register"], horizontal=True)
email = st.text_input("Email")
password = st.text_input("Password", type="password")

if st.button(mode):
    try:
        if mode == "Register":
            api.register(email, password)
            st.success("Registered. Please login.")
        else:
            res = api.login(email, password)
            st.session_state["token"] = res["access_token"]
            st.success("Logged in.")
    except Exception as e:
        st.error(str(e))

if st.session_state["token"]:
    st.info("You are logged in.")
