import streamlit as st
import sys
import time
from pathlib import Path

# Ensure project root is on sys.path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from frontend.client.api import APIError, register, login, upload_video, create_job, get_job, get_analysis, list_analyses

# Page config with collapsed sidebar
st.set_page_config(page_title="Sperm Motility Analysis", layout="wide", initial_sidebar_state="collapsed")

# Hide sidebar completely with CSS
st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        display: none;
    }
    [data-testid="collapsedControl"] {
        display: none;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# Initialize session state
if "phase" not in st.session_state:
    st.session_state.phase = "auth"  # auth, upload, processing, results
if "token" not in st.session_state:
    st.session_state.token = None
if "video_id" not in st.session_state:
    st.session_state.video_id = None
if "job_id" not in st.session_state:
    st.session_state.job_id = None
if "analysis_id" not in st.session_state:
    st.session_state.analysis_id = None

st.title("🔬 Sperm Motility Analysis")

# --- AUTH PHASE ---
if st.session_state.phase == "auth":
    st.markdown("""
    ### Welcome to Sperm Motility Analysis System
    
    This system analyzes sperm motility in video samples using AI-powered tracking and WHO-based classification.
    
    **What you'll need:**
    - A video file (MP4, AVI, MOV, MKV, or WEBM format)
    - Frame rate (FPS) of your video
    - Microns per pixel calibration value for accurate measurements
    
    **Results provided:**
    - Progressive (PR) motility percentage
    - Non-progressive (NP) motility percentage
    - Immotile (IM) percentage
    - Comparison with WHO 2010 reference limits
    """)
    
    st.markdown("---")
    st.subheader("Authentication")
    
    mode = st.radio("Choose action:", ["Login", "Register"], horizontal=True)
    
    col1, col2 = st.columns(2)
    with col1:
        email = st.text_input("Email", key="auth_email")
    with col2:
        password = st.text_input("Password", type="password", key="auth_password")
    
    if mode == "Register":
        confirm_password = st.text_input("Confirm Password", type="password", key="auth_confirm")
        
        if st.button("Register", type="primary"):
            if not email or not password:
                st.error("Email and password are required")
            elif len(password) < 8:
                st.error("Password must be at least 8 characters")
            elif password != confirm_password:
                st.error("Passwords do not match")
            else:
                try:
                    register(email, password)
                    st.success("Registration successful! Please login.")
                    time.sleep(1)
                    st.rerun()
                except APIError as e:
                    st.error(e.message)
    else:
        if st.button("Login", type="primary"):
            if not email or not password:
                st.error("Email and password are required")
            else:
                try:
                    result = login(email, password)
                    st.session_state.token = result["access_token"]
                    st.session_state.phase = "upload"
                    st.success("Login successful!")
                    time.sleep(0.5)
                    st.rerun()
                except APIError as e:
                    st.error(e.message)

# --- UPLOAD PHASE ---
elif st.session_state.phase == "upload":
    st.subheader("📤 Upload Video for Analysis")
    
    st.markdown("""
    Upload your sperm motility video and provide the required calibration parameters.
    Analysis will start automatically after upload.
    """)
    
    uploaded_file = st.file_uploader(
        "Choose video file",
        type=["mp4", "avi", "mov", "mkv", "webm"],
        help="Upload a video file containing sperm sample for analysis"
    )
    
    col1, col2 = st.columns(2)
    with col1:
        fps = st.number_input(
            "Frame Rate (FPS)",
            min_value=1.0,
            max_value=240.0,
            value=50.0,
            step=1.0,
            help="The frame rate at which the video was recorded"
        )
    with col2:
        microns_per_pixel = st.number_input(
            "Microns per Pixel",
            min_value=0.001,
            max_value=10.0,
            value=0.2,
            step=0.01,
            format="%.4f",
            help="Calibration value for converting pixels to microns"
        )
    
    notes = st.text_input("Notes (optional)", help="Any additional notes about this sample")
    
    if st.button("Upload and Start Analysis", type="primary", disabled=uploaded_file is None):
        if fps <= 0 or microns_per_pixel <= 0:
            st.error("FPS and Microns per Pixel must be greater than zero")
        else:
            with st.spinner("Uploading video..."):
                try:
                    # Upload video
                    upload_result = upload_video(
                        st.session_state.token,
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        fps,
                        microns_per_pixel,
                        notes if notes else None
                    )
                    st.session_state.video_id = upload_result["video_id"]
                    
                    # Create analysis job
                    job_result = create_job(st.session_state.token, st.session_state.video_id)
                    st.session_state.job_id = job_result["id"]
                    st.session_state.phase = "processing"
                    
                    st.success(f"Video uploaded! Analysis started.")
                    time.sleep(0.5)
                    st.rerun()
                except APIError as e:
                    st.error(e.message)
    
    if st.button("Logout"):
        st.session_state.clear()
        st.rerun()

# --- PROCESSING PHASE ---
elif st.session_state.phase == "processing":
    st.subheader("⚙️ Analysis in Progress")
    
    st.info(f"**Job ID:** `{st.session_state.job_id}`")
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # Poll job status
    max_polls = 600  # 10 minutes max
    poll_count = 0
    
    while poll_count < max_polls:
        try:
            job_status = get_job(st.session_state.token, st.session_state.job_id)
            
            progress = job_status.get("progress", 0)
            status = job_status.get("status", "queued")
            
            progress_bar.progress(progress / 100.0)
            status_text.markdown(f"**Status:** {status.upper()} | **Progress:** {progress}%")
            
            if status == "succeeded":
                st.session_state.analysis_id = job_status.get("analysis_id")
                
                # Fallback: if no analysis_id, try to find it via list
                if not st.session_state.analysis_id and st.session_state.video_id:
                    try:
                        analyses = list_analyses(st.session_state.token, st.session_state.video_id)
                        if analyses:
                            st.session_state.analysis_id = analyses[0]["id"]
                    except:
                        pass
                
                st.session_state.phase = "results"
                st.success("✅ Analysis complete!")
                time.sleep(1)
                st.rerun()
                break
            elif status == "failed":
                error_msg = job_status.get("error", "Unknown error")
                st.error(f"❌ Analysis failed: {error_msg}")
                if st.button("Start Over"):
                    st.session_state.phase = "upload"
                    st.rerun()
                break
            
            time.sleep(1)
            poll_count += 1
            
        except APIError as e:
            st.error(f"Error checking job status: {e.message}")
            break
    
    if poll_count >= max_polls:
        st.warning("Analysis is taking longer than expected. Please check back later.")

# --- RESULTS PHASE ---
elif st.session_state.phase == "results":
    st.subheader("📊 Analysis Results")
    
    if not st.session_state.analysis_id:
        st.error("No analysis ID available. Please try running analysis again.")
        if st.button("Start Over"):
            st.session_state.phase = "upload"
            st.rerun()
    else:
        try:
            analysis = get_analysis(st.session_state.token, st.session_state.analysis_id)
            summary = analysis.get("summary", {})
            
            # Extract classification percentages
            pr_percent = summary.get("pr_percent", 0.0)
            np_percent = summary.get("np_percent", 0.0)
            im_percent = summary.get("im_percent", 0.0)
            total_motility = pr_percent + np_percent
            
            # Display results in columns
            st.markdown("### Motility Classification")
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Progressive (PR)", f"{pr_percent:.1f}%")
            with col2:
                st.metric("Non-Progressive (NP)", f"{np_percent:.1f}%")
            with col3:
                st.metric("Immotile (IM)", f"{im_percent:.1f}%")
            with col4:
                st.metric("Total Motility", f"{total_motility:.1f}%")
            
            st.markdown("---")
            
            # WHO 2010 reference comparison
            st.markdown("### WHO 2010 Reference Comparison")
            
            # WHO 2010 lower reference limits: PR ≥ 32%, Total motility ≥ 40%
            pr_meets = pr_percent >= 32.0
            total_meets = total_motility >= 40.0
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**Progressive Motility (PR)**")
                st.markdown(f"Reference: ≥ 32%")
                if pr_meets:
                    st.success(f"✅ **Meets reference** ({pr_percent:.1f}% ≥ 32%)")
                else:
                    st.error(f"❌ **Below reference** ({pr_percent:.1f}% < 32%)")
            
            with col2:
                st.markdown("**Total Motility (PR + NP)**")
                st.markdown(f"Reference: ≥ 40%")
                if total_meets:
                    st.success(f"✅ **Meets reference** ({total_motility:.1f}% ≥ 40%)")
                else:
                    st.error(f"❌ **Below reference** ({total_motility:.1f}% < 40%)")
            
            st.markdown("---")
            
            # Overall interpretation
            st.markdown("### Interpretation")
            if pr_meets and total_meets:
                st.success("""
                **Normal sperm motility** according to WHO 2010 criteria. 
                Both progressive motility and total motility meet or exceed the lower reference limits.
                """)
            elif total_meets and not pr_meets:
                st.warning("""
                **Borderline sperm motility**. Total motility meets the reference limit, but progressive motility is below the threshold.
                Consider clinical context and other semen parameters.
                """)
            else:
                st.error("""
                **Below reference limits**. Sperm motility parameters are below WHO 2010 lower reference limits.
                Clinical correlation and further evaluation are recommended.
                """)
            
            # Additional metrics if available
            if "vcl_mean_um_s" in summary:
                st.markdown("---")
                st.markdown("### Additional Metrics")
                with st.expander("Show detailed velocity and trajectory metrics"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("VCL (Curvilinear Velocity)", f"{summary.get('vcl_mean_um_s', 0):.2f} μm/s")
                        st.metric("VSL (Straight-line Velocity)", f"{summary.get('vsl_mean_um_s', 0):.2f} μm/s")
                        st.metric("VAP (Average Path Velocity)", f"{summary.get('vap_mean_um_s', 0):.2f} μm/s")
                    with col2:
                        st.metric("LIN (Linearity)", f"{summary.get('lin_mean', 0):.3f}")
                        st.metric("STR (Straightness)", f"{summary.get('str_mean', 0):.3f}")
                        st.metric("WOB (Wobble)", f"{summary.get('wob_mean', 0):.3f}")
            
            # Debug info
            st.markdown("---")
            with st.expander("Debug Information"):
                st.code(f"Video ID: {st.session_state.video_id}")
                st.code(f"Job ID: {st.session_state.job_id}")
                st.code(f"Analysis ID: {st.session_state.analysis_id}")
                st.code(f"Total tracks analyzed: {summary.get('n_tracks', 0)}")
            
            # Actions
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Analyze Another Video"):
                    st.session_state.phase = "upload"
                    st.session_state.video_id = None
                    st.session_state.job_id = None
                    st.session_state.analysis_id = None
                    st.rerun()
            with col2:
                if st.button("Logout"):
                    st.session_state.clear()
                    st.rerun()
                    
        except APIError as e:
            st.error(f"Failed to load analysis results: {e.message}")
            if st.button("Start Over"):
                st.session_state.phase = "upload"
                st.rerun()
