import streamlit as st
import sys
import time
from pathlib import Path

# Ensure project root is on sys.path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from shared.config import get_settings
from frontend.client.api import APIError, register, login, upload_video, create_job, get_job, get_analysis, list_analyses

# Load global settings once for Streamlit configuration
GLOBAL_SETTINGS = get_settings()

# Page config with collapsed sidebar
st.set_page_config(page_title="Sperm Motility Analysis", layout="wide", initial_sidebar_state="collapsed")

# Hide sidebar completely and define custom layout styles
st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        display: none;
    }
    [data-testid="collapsedControl"] {
        display: none;
    }

    /* Stepper styles */
    .stepper-container {
        display: flex;
        justify-content: center;
        align-items: center;
        gap: 2.5rem;
        margin: 1rem 0 1.5rem 0;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    .stepper-item {
        text-align: center;
        font-size: 0.9rem;
        color: #64748b;
    }
    .stepper-circle {
        width: 32px;
        height: 32px;
        border-radius: 999px;
        border: 2px solid #e2e8f0;
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 0.25rem auto;
        font-weight: 600;
        background: #f8fafc;
    }
    .stepper-circle.active {
        background: #4f46e5;
        border-color: #4f46e5;
        color: white;
    }
    .stepper-label.active {
        color: #111827;
        font-weight: 600;
    }

    /* Card and upload area */
    .card {
        background: #ffffff;
        border-radius: 16px;
        padding: 24px 28px;
        box-shadow: 0 10px 25px rgba(15, 23, 42, 0.06);
        border: 1px solid #e5e7eb;
    }
    .note-bar {
        margin-top: 16px;
        background: #eef2ff;
        border-radius: 12px;
        padding: 10px 14px;
        font-size: 0.85rem;
        color: #1f2933;
    }

    /* Auth card and decorative "frame" */
    .auth-card {
        background: #ffffff;
        border-radius: 16px;
        padding: 24px 28px;
        box-shadow: 0 10px 25px rgba(15, 23, 42, 0.06);
        border: 1px solid #e5e7eb;
        position: relative;
        overflow: hidden;
    }
    .auth-frame {
        position: absolute;
        inset: 0;
        border-radius: 16px;
        border: 1px dashed rgba(79, 70, 229, 0.3);
        pointer-events: none;
    }
    .auth-icon {
        font-size: 1.6rem;
        color: #4f46e5;
        margin-right: 0.5rem;
    }
    .auth-header {
        display: flex;
        align-items: center;
        margin-bottom: 0.75rem;
    }
    .auth-subtitle {
        font-size: 0.9rem;
        color: #6b7280;
    }

    /* Hide Streamlit's built-in limit text under the uploader */
    div[data-testid="stFileUploadDropzone"] small,
    div[data-testid="stFileUploadDropzone"] p:nth-of-type(2) {
        display: none !important;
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
if "quality_warning_shown" not in st.session_state:
    st.session_state.quality_warning_shown = False

st.title("🔬 Sperm Motility Analysis")

# Simple 3-step progress indicator matching current phase
current_phase = st.session_state.phase
if current_phase in ("auth", "upload"):
    active_step = 1
elif current_phase == "processing":
    active_step = 2
else:
    active_step = 3

step_labels = ["Upload Video", "Analysis", "Results"]
cols = st.columns(3)
for idx, col in enumerate(cols, start=1):
    with col:
        is_active = idx == active_step
        circle_class = "stepper-circle active" if is_active else "stepper-circle"
        label_class = "stepper-label active" if is_active else "stepper-label"
        st.markdown(
            f"""
            <div class="stepper-item">
                <div class="{circle_class}">{idx}</div>
                <div class="{label_class}">{step_labels[idx-1]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# --- AUTH PHASE ---
if st.session_state.phase == "auth":
    st.markdown("""
    ### Welcome to Sperm Motility Analysis System
    
    This system analyzes sperm motility in video samples using AI-powered tracking and CASA-style kinematic metrics.
    
    **What you'll need:**
    - A video file (MP4, AVI, MOV, MKV, or WEBM format)
    
    **Results provided:**
    - Progressive (PR) motility percentage
    - Non-progressive (NP) motility percentage
    - Immotile (IM) percentage
    """)

    # Centered auth card similar to the upload UI
    col_outer_left, col_outer_center, col_outer_right = st.columns([0.2, 0.6, 0.2])
    with col_outer_center:
        st.markdown("<div class='auth-card'>", unsafe_allow_html=True)
        st.markdown("<div class='auth-frame'></div>", unsafe_allow_html=True)

        # Header with sperm-like icon and subtitle
        st.markdown(
            "<div class='auth-header'><span class='auth-icon'>🧬</span>"
            "<div><strong>Authentication</strong><div class='auth-subtitle'>"
            "Secure access to your CASA analysis workspace.</div></div></div>",
            unsafe_allow_html=True,
        )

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

        st.markdown("</div>", unsafe_allow_html=True)

# --- UPLOAD PHASE ---
elif st.session_state.phase == "upload":
    # Card wrapper similar to the reference UI
    col_outer_left, col_outer_center, col_outer_right = st.columns([0.2, 0.6, 0.2])
    with col_outer_center:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("<h4>📤 Upload Video for Analysis</h4>", unsafe_allow_html=True)
        st.markdown(
            "<p>Upload your sperm motility video. Analysis will start automatically after upload.</p>",
            unsafe_allow_html=True,
        )

        # Native Streamlit uploader centered within the card
        uploaded_file = st.file_uploader(
            "Drag and drop file here",
            type=["mp4", "avi", "mov", "mkv", "webm"],
            help="Upload a video file containing sperm sample for analysis",
        )

        st.markdown(
            f"<div class='note-bar'><strong>Note:</strong> Maximum file size is {GLOBAL_SETTINGS.MAX_UPLOAD_MB}MB. "
            "Supported formats: MP4, AVI, MOV, MKV, WEBM, MPEG4.</div>",
            unsafe_allow_html=True,
        )

        # Align primary action with the uploader within the card
        if st.button("Upload and Start Analysis", type="primary", disabled=uploaded_file is None):
            if uploaded_file is None:
                st.error("Please select a file to upload.")
            else:
                file_bytes = uploaded_file.getvalue()
                with st.spinner("Uploading video..."):
                    try:
                        # Upload video using system-level calibration parameters
                        upload_result = upload_video(
                            st.session_state.token,
                            uploaded_file.name,
                            file_bytes,
                            GLOBAL_SETTINGS.DEFAULT_FPS,
                            GLOBAL_SETTINGS.DEFAULT_UM_PER_PX,
                            None,
                        )
                        st.session_state.video_id = upload_result["video_id"]

                        # Create analysis job
                        job_result = create_job(st.session_state.token, st.session_state.video_id)
                        st.session_state.job_id = job_result["id"]
                        st.session_state.phase = "processing"

                        st.success("Video uploaded! Analysis started.")
                        time.sleep(0.5)
                        st.rerun()
                    except APIError as e:
                        st.error(e.message)

        st.markdown("</div>", unsafe_allow_html=True)  # close card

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

            # Surface quality issues as soon as we know about them
            quality = job_status.get("quality")
            if quality and not quality.get("overall_ok", True) and not st.session_state.quality_warning_shown:
                warnings = quality.get("warnings") or []
                msg_lines = [
                    "Video quality is outside recommended CASA quality ranges for reliable results.",
                ]
                if warnings:
                    msg_lines.append("")
                    msg_lines.extend(f"- {w}" for w in warnings)
                st.warning("\n".join(msg_lines))
                st.session_state.quality_warning_shown = True
            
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

            # Optional: quality warnings in results view as well
            quality = summary.get("quality") if isinstance(summary, dict) else None
            if quality and not quality.get("overall_ok", True):
                warnings = quality.get("warnings") or []
                msg_lines = [
                    "Video quality was outside recommended CASA quality ranges for reliable results.",
                ]
                if warnings:
                    msg_lines.append("")
                    msg_lines.extend(f"- {w}" for w in warnings)
                st.warning("\n".join(msg_lines))
            
            # Extract classification percentages
            pr_percent = summary.get("pr_percent", 0.0)
            np_percent = summary.get("np_percent", 0.0)
            im_percent = summary.get("im_percent", 0.0)
            total_motility = pr_percent + np_percent

            # Optional preview images (frames with detected sperm), embedded as base64 PNGs
            preview_image_b64_1 = summary.get("preview_image_1")
            preview_image_b64_2 = summary.get("preview_image_2")
            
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

            # Kinematic Metrics (formerly "Additional Metrics")
            if "vcl_mean_um_s" in summary:
                st.markdown("### Kinematic Metrics")
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("VCL (Curvilinear Velocity)", f"{summary.get('vcl_mean_um_s', 0):.2f} μm/s")
                    st.metric("VSL (Straight-line Velocity)", f"{summary.get('vsl_mean_um_s', 0):.2f} μm/s")
                    st.metric("VAP (Average Path Velocity)", f"{summary.get('vap_mean_um_s', 0):.2f} μm/s")
                with col2:
                    st.metric("LIN (Linearity)", f"{summary.get('lin_mean', 0):.3f}")
                    st.metric("STR (Straightness)", f"{summary.get('str_mean', 0):.3f}")

            # Example detection frames (at end of results view)
            if preview_image_b64_1 or preview_image_b64_2:
                import base64
                st.markdown("---")
                st.markdown("### Example Detection Frames")

                cols = st.columns(2)

                def _render_preview(col, b64_data, label: str):
                    if not b64_data:
                        return
                    try:
                        img_bytes = base64.b64decode(b64_data)
                        with col:
                            st.image(img_bytes, caption=label)
                    except Exception as e:
                        with col:
                            st.warning(f"Failed to render {label}: {e}")

                _render_preview(cols[0], preview_image_b64_1, "Detection frame 1")
                _render_preview(cols[1], preview_image_b64_2, "Detection frame 2")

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
