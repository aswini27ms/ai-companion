# app.py
import streamlit as st
import requests
import json
import os
from streamlit_lottie import st_lottie
from streamlit_extras.colored_header import colored_header
from streamlit_extras.card import card
import base64
import time

# Page config
st.set_page_config(
    page_title="Orivox AI - Study Companion",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Constants ---
BACKEND_URL = "http://localhost:5000"
AI_ENGINE_URL = "http://localhost:8000"

# --- Helper Functions ---
def load_lottie_file(filepath: str):
    with open(filepath, "r") as f:
        return json.load(f)

def upload_file(file):
    try:
        # Check if file is a PDF
        if file.type != "application/pdf":
            return {"error": "Only PDF files are allowed"}
            
        files = {'syllabus': ('syllabus.pdf', file, 'application/pdf')}
        response = requests.post(
            f"{BACKEND_URL}/api/syllabus/upload",
            files=files
        )
        return response.json()
    except Exception as e:
        return {"error": str(e)}

# --- UI Components ---
def display_header():
    col1, col2 = st.columns([1, 2])
    with col1:
        st.title("📚 Orivox AI")
        st.markdown("### Your AI-Powered Study Companion")
    with col2:
        lottie_animation = load_lottie_file("static/study_animation.json")
        st_lottie(lottie_animation, height=200, key="header_animation")

def upload_section():
    with st.expander("📤 Upload Your Syllabus", expanded=True):
        uploaded_file = st.file_uploader(
            "Upload your PDF syllabus (max 10MB)",
            type=['pdf'],
            accept_multiple_files=False
        )
        
        if uploaded_file is not None:
            # Check file type
            if uploaded_file.type != "application/pdf":
                st.error("❌ Please upload a valid PDF file")
                return
                
            if st.button("Process Syllabus", use_container_width=True):
                with st.spinner("Processing your syllabus..."):
                    result = upload_file(uploaded_file)
                    if "error" in result:
                        st.error(result["error"])
                    else:
                        st.session_state['topics'] = result.get('topics', [])
                        st.session_state['questions'] = result.get('questions', [])
                        st.session_state['pdf_url'] = result.get('pdfUrl', '')
                        st.rerun()

def display_topics():
    if 'topics' in st.session_state and st.session_state['topics']:
        st.markdown("### 📋 Extracted Topics")
        for i, topic in enumerate(st.session_state['topics'], 1):
            with st.expander(f"Topic {i}: {topic}"):
                if 'questions' in st.session_state and st.session_state['questions']:
                    q = st.session_state['questions'][i-1].get('questions', '')
                    st.markdown(f"**Questions:**\n\n{q}")

def download_section():
    if 'pdf_url' in st.session_state and st.session_state['pdf_url']:
        if st.button("📥 Download Questions PDF", use_container_width=True):
            response = requests.get(f"{BACKEND_URL}{st.session_state['pdf_url']}")
            if response.status_code == 200:
                st.download_button(
                    label="Click to download",
                    data=response.content,
                    file_name="study_questions.pdf",
                    mime="application/pdf"
                )

# --- Main App ---
def main():
    # Initialize session state
    if 'topics' not in st.session_state:
        st.session_state['topics'] = []
    if 'questions' not in st.session_state:
        st.session_state['questions'] = []
    if 'pdf_url' not in st.session_state:
        st.session_state['pdf_url'] = ''

    # Display UI
    display_header()
    st.divider()
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        upload_section()
    
    with col2:
        if st.session_state['topics']:
            download_section()
    
    if st.session_state['topics']:
        display_topics()

if __name__ == "__main__":
    main()