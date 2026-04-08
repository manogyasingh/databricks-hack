"""
AI PDF Form Filler with Voice Support - Databricks App

A Streamlit application that:
- Accepts PDF uploads and stores them in Unity Catalog Volumes
- Uses vision LLMs to detect form fields
- Supports voice input via Sarvam AI (Indian language TTS/STT)
- Overlays user-provided text onto detected form field locations
- Logs all submissions to Delta Lake tables
- Provides analytics dashboard

Indian AI Models Used:
- Sarvam AI (TTS/STT for 10+ Indian languages)

Built for Databricks Free Edition hackathon.
"""

import streamlit as st
import os
import io
import tempfile
import base64
import time
import json
from datetime import datetime

# Local utils
from utils.pdf_processor import (
    pdf_to_images, 
    pdf_bytes_to_images,
    overlay_text, 
    draw_bounding_boxes,
    get_pdf_page_count
)
from utils.llm_helper import detect_form_fields
from utils.sarvam_helper import (
    speak_text, 
    transcribe_audio_bytes, 
    clean_transcribed_value,
    SUPPORTED_LANGUAGES,
    SUPPORTED_VOICES,
    get_prompt_text
)
from utils.databricks_storage import (
    upload_pdf_to_volume,
    upload_bytes_to_volume,
    download_pdf_from_volume,
    generate_submission_id,
    log_submission,
    log_form_fields,
    log_audit_event,
    get_submission_stats,
    get_language_breakdown,
    get_recent_submissions,
    get_submissions_by_day,
    get_current_user,
    UPLOADS_VOLUME,
    FILLED_VOLUME,
)

# Page configuration
st.set_page_config(
    page_title="AI PDF Form Filler", 
    page_icon="📄",
    layout="wide"
)

# ============ SESSION STATE INITIALIZATION ============

if "form_data" not in st.session_state:
    st.session_state.form_data = {}  # {page_idx: [fields]}
if "voice_mode" not in st.session_state:
    st.session_state.voice_mode = False
if "current_voice_field" not in st.session_state:
    st.session_state.current_voice_field = 0
if "voice_field_values" not in st.session_state:
    st.session_state.voice_field_values = {}
if "submission_id" not in st.session_state:
    st.session_state.submission_id = None
if "pdf_volume_path" not in st.session_state:
    st.session_state.pdf_volume_path = None
if "processing_start_time" not in st.session_state:
    st.session_state.processing_start_time = None


# ============ HELPER FUNCTIONS ============

def play_audio_in_browser(audio_bytes: bytes):
    """Play audio in the browser using HTML5 audio element."""
    b64_audio = base64.b64encode(audio_bytes).decode()
    audio_html = f'''
    <audio autoplay>
        <source src="data:audio/wav;base64,{b64_audio}" type="audio/wav">
    </audio>
    '''
    st.markdown(audio_html, unsafe_allow_html=True)


def get_all_fields_flat():
    """Get all fields as a flat list with page info."""
    all_fields = []
    for page_idx, fields in st.session_state.form_data.items():
        for j, field in enumerate(fields):
            field_copy = field.copy()
            field_copy["page"] = page_idx
            field_copy["field_index"] = j
            all_fields.append(field_copy)
    return all_fields


def check_api_keys():
    """Check if required API keys are configured."""
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "")
    sarvam_key = os.environ.get("SARVAM_API_KEY", "")
    return openrouter_key, sarvam_key


# ============ SIDEBAR ============

with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/6/63/Databricks_Logo.png", width=150)
    st.title("Configuration")
    
    # Check for API keys
    openrouter_key, sarvam_key = check_api_keys()
    
    if openrouter_key:
        st.success("OpenRouter API configured")
    else:
        st.warning("OpenRouter API key not found")
        openrouter_key = st.text_input("OpenRouter API Key", type="password")
        if openrouter_key:
            os.environ["OPENROUTER_API_KEY"] = openrouter_key
    
    if sarvam_key:
        st.success("Sarvam AI configured (Indian TTS/STT)")
    else:
        st.warning("Sarvam API key not found")
        sarvam_key = st.text_input("Sarvam API Key", type="password")
        if sarvam_key:
            os.environ["SARVAM_API_KEY"] = sarvam_key
    
    st.divider()
    
    # Voice settings
    st.subheader("Voice Settings")
    voice_language = st.selectbox(
        "Language",
        options=list(SUPPORTED_LANGUAGES.keys()),
        format_func=lambda x: SUPPORTED_LANGUAGES[x],
        index=0,
        help="Language for Text-to-Speech and Speech-to-Text"
    )
    
    voice_speaker = st.selectbox(
        "TTS Voice",
        options=SUPPORTED_VOICES,
        index=0,
        help="Voice for Text-to-Speech"
    )
    
    st.divider()
    
    # User info
    user_info = get_current_user()
    st.caption(f"User: {user_info['username']}")
    
    st.divider()
    
    # About section
    with st.expander("About"):
        st.markdown("""
        **AI PDF Form Filler** 
        
        Built for Databricks Hackathon
        
        **Indian AI Models:**
        - Sarvam AI (TTS/STT)
        
        **Features:**
        - Vision LLM form detection
        - Voice input (10+ Indian languages)
        - Delta Lake logging
        - Unity Catalog storage
        """)


# ============ MAIN TABS ============

tab1, tab2, tab3 = st.tabs(["📄 Form Filler", "📊 Analytics", "ℹ️ Help"])

# ============ TAB 1: FORM FILLER ============

with tab1:
    st.title("AI PDF Form Filler with Voice")
    st.markdown("Upload a PDF, let AI find the blanks, fill them in using **voice** or text, and download the result!")
    
    # File uploader
    uploaded_file = st.file_uploader("Upload a PDF", type=["pdf"])
    
    if uploaded_file:
        # Generate submission ID if not exists
        if st.session_state.submission_id is None:
            st.session_state.submission_id = generate_submission_id()
            st.session_state.processing_start_time = time.time()
        
        # Save to temp file for processing
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = tmp.name
        
        # Analyze button
        col1, col2 = st.columns([1, 3])
        with col1:
            analyze_btn = st.button("📄 Analyze PDF", type="primary")
        
        if analyze_btn:
            with st.spinner("Converting PDF to images and analyzing with AI..."):
                try:
                    # Upload to Volume (if Databricks is configured)
                    try:
                        uploaded_file.seek(0)
                        volume_path = upload_pdf_to_volume(
                            uploaded_file, 
                            st.session_state.submission_id
                        )
                        st.session_state.pdf_volume_path = volume_path
                        log_audit_event(
                            st.session_state.submission_id,
                            "upload",
                            json.dumps({"path": volume_path})
                        )
                    except Exception as e:
                        st.warning(f"Could not upload to Volume (running locally?): {e}")
                        st.session_state.pdf_volume_path = tmp_path
                    
                    # Convert to images
                    images = pdf_to_images(tmp_path)
                    st.session_state.form_data = {}
                    st.session_state.pdf_path = tmp_path
                    st.session_state.current_voice_field = 0
                    st.session_state.voice_field_values = {}
                    
                    progress_bar = st.progress(0)
                    
                    for i, img in enumerate(images):
                        st.text(f"Processing page {i+1}/{len(images)}...")
                        
                        # Save image temporarily for LLM
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as img_tmp:
                            img.save(img_tmp.name)
                            img_path = img_tmp.name
                        
                        # Call LLM for field detection
                        fields = detect_form_fields(img_path)
                        
                        st.session_state.form_data[i] = fields
                        progress_bar.progress((i + 1) / len(images))
                        
                        os.unlink(img_path)
                    
                    log_audit_event(
                        st.session_state.submission_id,
                        "analyze",
                        json.dumps({
                            "pages": len(images),
                            "total_fields": sum(len(f) for f in st.session_state.form_data.values())
                        })
                    )
                    
                    st.success("Analysis Complete!")
                    
                    if not st.session_state.form_data or all(not v for v in st.session_state.form_data.values()):
                        st.warning("No fields were detected. Check your LLM's vision capabilities.")
                
                except Exception as e:
                    st.error(f"Error processing PDF: {e}")
        
        # Display form if we have data
        if st.session_state.get("form_data"):
            st.divider()
            
            # Voice mode toggle
            col_header1, col_header2 = st.columns([2, 1])
            with col_header1:
                st.subheader("Fill in the Details")
            with col_header2:
                voice_enabled = st.toggle(
                    "Voice Fill Mode", 
                    value=st.session_state.voice_mode,
                    disabled=not sarvam_key
                )
                st.session_state.voice_mode = voice_enabled
                if not sarvam_key and voice_enabled:
                    st.warning("Add Sarvam API key in sidebar")
            
            # ============ VOICE FILL MODE ============
            if st.session_state.voice_mode and sarvam_key:
                st.info("**Voice Fill Mode Active** - Follow the prompts to fill each field by speaking!")
                
                all_fields = get_all_fields_flat()
                
                if all_fields:
                    current_idx = st.session_state.current_voice_field
                    
                    if current_idx < len(all_fields):
                        current_field = all_fields[current_idx]
                        field_label = current_field.get("label", f"Field {current_idx + 1}")
                        
                        st.markdown(f"### Field {current_idx + 1} of {len(all_fields)}: **{field_label}**")
                        
                        col1, col2 = st.columns([1, 1])
                        
                        with col1:
                            # Play TTS prompt
                            if st.button("Play Prompt", key=f"tts_{current_idx}"):
                                with st.spinner("Generating voice prompt..."):
                                    try:
                                        prompt_text = get_prompt_text(field_label, voice_language)
                                        audio_bytes = speak_text(
                                            prompt_text, 
                                            language=voice_language, 
                                            speaker=voice_speaker
                                        )
                                        play_audio_in_browser(audio_bytes)
                                        st.success("Prompt played!")
                                    except Exception as e:
                                        st.error(f"TTS Error: {e}")
                            
                            # Audio recorder
                            try:
                                from audio_recorder_streamlit import audio_recorder
                                
                                st.markdown("**Record your response** (auto-transcribes when done):")
                                audio_data = audio_recorder(
                                    text="",
                                    recording_color="#e74c3c",
                                    neutral_color="#3498db",
                                    icon_size="3x",
                                    key=f"recorder_{current_idx}"
                                )
                                
                                if audio_data is not None and len(audio_data) > 1000:
                                    audio_hash = hash(audio_data)
                                    last_hash_key = f"last_audio_hash_{current_idx}"
                                    
                                    if st.session_state.get(last_hash_key) != audio_hash:
                                        st.session_state[last_hash_key] = audio_hash
                                        
                                        st.audio(audio_data, format="audio/wav")
                                        
                                        with st.spinner("Transcribing and formatting..."):
                                            try:
                                                raw_transcript = transcribe_audio_bytes(
                                                    audio_data, 
                                                    language=voice_language
                                                )
                                                st.info(f"Raw transcription: *{raw_transcript}*")
                                                
                                                cleaned_value = clean_transcribed_value(
                                                    raw_text=raw_transcript,
                                                    field_label=field_label
                                                )
                                                
                                                st.session_state.voice_field_values[current_idx] = cleaned_value
                                                st.success(f"Cleaned value: **{cleaned_value}**")
                                                
                                                # Log field fill
                                                log_audit_event(
                                                    st.session_state.submission_id,
                                                    "fill_field_voice",
                                                    json.dumps({
                                                        "field": field_label,
                                                        "raw": raw_transcript,
                                                        "cleaned": cleaned_value,
                                                        "language": voice_language
                                                    })
                                                )
                                                
                                            except Exception as e:
                                                st.error(f"Error: {e}")
                                    else:
                                        if current_idx in st.session_state.voice_field_values:
                                            st.audio(audio_data, format="audio/wav")
                                            st.success(f"Value: **{st.session_state.voice_field_values[current_idx]}**")
                                elif audio_data is not None:
                                    st.warning("Recording too short. Please record again.")
                            
                            except ImportError:
                                st.warning("Audio recorder not available. Using text input.")
                                manual_input = st.text_input(
                                    f"Enter value for {field_label}", 
                                    key=f"manual_{current_idx}"
                                )
                                if manual_input:
                                    st.session_state.voice_field_values[current_idx] = manual_input
                            
                            # Show current value
                            if current_idx in st.session_state.voice_field_values:
                                st.info(f"Current value: **{st.session_state.voice_field_values[current_idx]}**")
                            
                            # Navigation
                            nav_col1, nav_col2, nav_col3 = st.columns(3)
                            with nav_col1:
                                if st.button("Previous", disabled=current_idx == 0):
                                    st.session_state.current_voice_field = max(0, current_idx - 1)
                                    st.rerun()
                            with nav_col2:
                                if st.button("Next"):
                                    st.session_state.current_voice_field = min(len(all_fields) - 1, current_idx + 1)
                                    st.rerun()
                            with nav_col3:
                                if st.button("Done"):
                                    st.session_state.current_voice_field = len(all_fields)
                                    st.rerun()
                        
                        with col2:
                            # Show current page with field highlighted
                            page_idx = current_field["page"]
                            if "pdf_path" in st.session_state:
                                images = pdf_to_images(st.session_state.pdf_path)
                                if page_idx < len(images):
                                    img_with_boxes = draw_bounding_boxes(
                                        images[page_idx], 
                                        [current_field]
                                    )
                                    st.image(
                                        img_with_boxes, 
                                        caption=f"Page {page_idx+1} - Current Field", 
                                        use_container_width=True
                                    )
                    
                    else:
                        # All fields done
                        st.success("All fields completed! Review and generate your PDF below.")
                        
                        st.markdown("### Review Values:")
                        for idx, field in enumerate(all_fields):
                            value = st.session_state.voice_field_values.get(idx, "")
                            label = field.get("label", f"Field {idx + 1}")
                            st.write(f"- **{label}**: {value if value else '(empty)'}")
                        
                        if st.button("Start Over"):
                            st.session_state.current_voice_field = 0
                            st.session_state.voice_field_values = {}
                            st.rerun()
            
            # ============ MANUAL/TEXT MODE ============
            else:
                all_user_inputs = []
                
                for page_idx, fields in st.session_state.form_data.items():
                    if not fields:
                        st.info(f"No fields detected on page {page_idx + 1}")
                        continue
                        
                    with st.expander(f"Page {page_idx + 1}", expanded=True):
                        col1, col2 = st.columns([1, 1])
                        
                        with col2:
                            if "pdf_path" in st.session_state:
                                images = pdf_to_images(st.session_state.pdf_path)
                                if page_idx < len(images):
                                    img_with_boxes = draw_bounding_boxes(images[page_idx], fields)
                                    st.image(
                                        img_with_boxes, 
                                        caption=f"Page {page_idx+1} (Detected Fields)", 
                                        use_container_width=True
                                    )
                        
                        with col1:
                            for j, field in enumerate(fields):
                                label = field.get("label", f"Field {j+1}")
                                user_val = st.text_input(label, key=f"p{page_idx}_f{j}")
                                
                                field["value"] = user_val
                                field["page"] = page_idx
                                all_user_inputs.append(field)
            
            # Generate Button
            st.divider()
            if st.button("Generate Filled PDF", type="primary"):
                if "pdf_path" in st.session_state:
                    with st.spinner("Generating PDF..."):
                        # Collect all inputs
                        if st.session_state.voice_mode:
                            all_fields = get_all_fields_flat()
                            for idx, field in enumerate(all_fields):
                                field["value"] = st.session_state.voice_field_values.get(idx, "")
                                field["input_method"] = "voice"
                            final_inputs = all_fields
                        else:
                            final_inputs = []
                            for page_idx, fields in st.session_state.form_data.items():
                                for j, field in enumerate(fields):
                                    key = f"p{page_idx}_f{j}"
                                    field["value"] = st.session_state.get(key, "")
                                    field["page"] = page_idx
                                    field["input_method"] = "text"
                                    final_inputs.append(field)
                        
                        # Generate filled PDF
                        output_path = st.session_state.pdf_path.replace(".pdf", "_filled.pdf")
                        final_path = overlay_text(st.session_state.pdf_path, final_inputs, output_path)
                        
                        # Calculate processing time
                        processing_time = time.time() - (st.session_state.processing_start_time or time.time())
                        
                        # Upload filled PDF to Volume
                        try:
                            with open(final_path, "rb") as f:
                                filled_bytes = f.read()
                            filled_volume_path = upload_bytes_to_volume(
                                filled_bytes,
                                f"{st.session_state.submission_id}_filled.pdf",
                                "filled"
                            )
                        except Exception as e:
                            filled_volume_path = final_path
                        
                        # Log to Delta
                        try:
                            user_info = get_current_user()
                            log_submission(
                                submission_id=st.session_state.submission_id,
                                user_id=user_info["user_id"],
                                original_pdf_path=st.session_state.pdf_volume_path or "",
                                filled_pdf_path=filled_volume_path,
                                num_pages=len(st.session_state.form_data),
                                num_fields=len(final_inputs),
                                voice_mode_used=st.session_state.voice_mode,
                                language_used=voice_language,
                                processing_time_seconds=processing_time
                            )
                            log_form_fields(st.session_state.submission_id, final_inputs)
                        except Exception as e:
                            st.warning(f"Could not log to Delta: {e}")
                        
                        # Download button
                        with open(final_path, "rb") as f:
                            st.download_button(
                                label="Download Filled PDF",
                                data=f,
                                file_name="filled_form.pdf",
                                mime="application/pdf",
                                type="primary"
                            )
                        
                        st.success("PDF generated successfully!")
                        
                        # Reset for new submission
                        st.session_state.submission_id = None
                else:
                    st.error("Session expired, please re-upload.")


# ============ TAB 2: ANALYTICS ============

with tab2:
    st.title("Form Submission Analytics")
    st.markdown("Insights from Delta Lake tables - powered by Databricks Lakehouse")
    
    # Refresh button
    if st.button("Refresh Analytics"):
        st.cache_data.clear()
        st.rerun()
    
    # Get stats
    stats_df = get_submission_stats()
    
    if stats_df is not None and not stats_df.empty:
        # Summary metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "Total Submissions", 
                int(stats_df["total_submissions"].iloc[0]) if "total_submissions" in stats_df.columns else 0
            )
        
        with col2:
            st.metric(
                "Voice Submissions",
                int(stats_df["voice_submissions"].iloc[0]) if "voice_submissions" in stats_df.columns else 0
            )
        
        with col3:
            st.metric(
                "Total Fields Filled",
                int(stats_df["total_fields_filled"].iloc[0]) if "total_fields_filled" in stats_df.columns else 0
            )
        
        with col4:
            avg_time = stats_df["avg_processing_time"].iloc[0] if "avg_processing_time" in stats_df.columns else 0
            st.metric(
                "Avg Processing Time",
                f"{avg_time:.1f}s" if avg_time else "N/A"
            )
        
        st.divider()
        
        # Charts
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Submissions by Language")
            lang_df = get_language_breakdown()
            if lang_df is not None and not lang_df.empty:
                st.bar_chart(lang_df.set_index("language_used")["count"])
            else:
                st.info("No language data available yet")
        
        with col2:
            st.subheader("Daily Submissions")
            daily_df = get_submissions_by_day()
            if daily_df is not None and not daily_df.empty:
                st.line_chart(daily_df.set_index("date")["submissions"])
            else:
                st.info("No daily data available yet")
        
        st.divider()
        
        # Recent submissions
        st.subheader("Recent Submissions")
        recent_df = get_recent_submissions(10)
        if recent_df is not None and not recent_df.empty:
            st.dataframe(recent_df, use_container_width=True)
        else:
            st.info("No submissions yet")
    
    else:
        st.info("""
        **No analytics data available yet.**
        
        This could mean:
        - No forms have been submitted yet
        - Delta Lake tables haven't been created (see Help tab)
        - SQL Warehouse is not configured
        
        Submit a form to start seeing analytics!
        """)
        
        # Demo mode
        st.subheader("Demo Analytics Preview")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Submissions", "0")
        with col2:
            st.metric("Voice Submissions", "0")
        with col3:
            st.metric("Text Submissions", "0")
        with col4:
            st.metric("Avg Time", "N/A")


# ============ TAB 3: HELP ============

with tab3:
    st.title("Help & Setup Guide")
    
    st.markdown("""
    ## About This App
    
    **AI PDF Form Filler** is a Streamlit application built for Databricks that:
    
    1. **Detects form fields** using Vision LLMs (via OpenRouter)
    2. **Supports voice input** in 10+ Indian languages (via Sarvam AI)
    3. **Stores PDFs** in Unity Catalog Volumes
    4. **Logs submissions** to Delta Lake tables
    5. **Provides analytics** on form usage
    
    ## Indian AI Models Used
    
    This app uses **Sarvam AI** for speech-to-text and text-to-speech capabilities.
    Sarvam AI is an Indian company specializing in AI for Indian languages.
    
    **Supported Languages:**
    - Hindi, English (India), Tamil, Telugu
    - Kannada, Malayalam, Marathi, Bengali
    - Gujarati, Punjabi
    
    ## Setup Requirements
    
    ### 1. API Keys
    
    Configure these as Databricks Secrets or environment variables:
    
    ```
    OPENROUTER_API_KEY - For vision LLM (form field detection)
    SARVAM_API_KEY - For Indian language TTS/STT
    SQL_WAREHOUSE_HTTP_PATH - For Delta Lake operations
    ```
    
    ### 2. Unity Catalog Setup
    
    Create the following in your Databricks workspace:
    
    ```sql
    -- Create schema (using 'workspace' catalog on Free Edition)
    CREATE SCHEMA IF NOT EXISTS workspace.pdf_forms;
    
    -- Create volumes for PDF storage
    CREATE VOLUME IF NOT EXISTS workspace.pdf_forms.uploads;
    CREATE VOLUME IF NOT EXISTS workspace.pdf_forms.filled;
    
    -- Create Delta tables (see setup SQL)
    ```
    
    ### 3. Delta Tables
    
    Run the setup SQL in `setup/create_tables.sql` to create the required tables.
    
    ## Troubleshooting
    
    **"OpenRouter API key not found"**
    - Add OPENROUTER_API_KEY to Databricks Secrets
    - Or enter it manually in the sidebar
    
    **"Sarvam API key not found"**  
    - Get a key from dashboard.sarvam.ai
    - Add SARVAM_API_KEY to Databricks Secrets
    
    **"Could not upload to Volume"**
    - Ensure Unity Catalog is configured
    - Check volume permissions
    
    **"No analytics data"**
    - Run the setup SQL to create Delta tables
    - Configure SQL_WAREHOUSE_HTTP_PATH
    """)
