import streamlit as st
import requests
from datetime import datetime

# Page config
st.set_page_config(
    page_title="AI Study Companion", 
    page_icon="📚", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Force sidebar to stay open
if 'sidebar_state' not in st.session_state:
    st.session_state.sidebar_state = 'expanded'

# API Configuration
API_URL = "http://localhost:8000"

# Custom CSS - Improved ChatGPT style with Material Icons
st.markdown("""
<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
    /* Main container */
    .stApp {
        background: linear-gradient(135deg, #1e1e2e 0%, #2a2a3e 100%);
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Make sidebar toggle button VERY visible */
    [data-testid="collapsedControl"] {
        position: fixed !important;
        top: 1rem !important;
        left: 1rem !important;
        z-index: 999999 !important;
        background: linear-gradient(135deg, #19C37D 0%, #17B56F 100%) !important;
        color: white !important;
        border-radius: 12px !important;
        padding: 1rem 1.2rem !important;
        box-shadow: 0 8px 24px rgba(25, 195, 125, 0.8) !important;
        font-size: 24px !important;
        width: 60px !important;
        height: 60px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        animation: pulse 2s infinite !important;
    }
    
    [data-testid="collapsedControl"]:hover {
        box-shadow: 0 12px 32px rgba(25, 195, 125, 1) !important;
        transform: scale(1.15) !important;
    }
    
    @keyframes pulse {
        0%, 100% {
            box-shadow: 0 8px 24px rgba(25, 195, 125, 0.8);
        }
        50% {
            box-shadow: 0 8px 32px rgba(25, 195, 125, 1);
        }
    }
    
    /* Material Icons */
    .material-icons {
        font-family: 'Material Icons';
        font-weight: normal;
        font-style: normal;
        font-size: 20px;
        line-height: 1;
        letter-spacing: normal;
        text-transform: none;
        display: inline-block;
        white-space: nowrap;
        word-wrap: normal;
        direction: ltr;
        vertical-align: middle;
    }
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
        padding-top: 1rem;
        border-right: 1px solid #2d2d44;
    }
    
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
        color: #ECECF1;
    }
    
    /* Sidebar buttons - simple text style */
    [data-testid="stSidebar"] .stButton button {
        background: transparent;
        color: #ECECF1;
        border: none;
        border-radius: 6px;
        padding: 0.6rem 0.8rem;
        font-weight: 400;
        text-align: left;
        box-shadow: none;
        transition: all 0.2s ease;
        text-transform: none;
        letter-spacing: normal;
        font-size: 0.95rem;
    }
    
    [data-testid="stSidebar"] .stButton button:hover {
        background: rgba(255, 255, 255, 0.05);
        transform: none;
        box-shadow: none;
    }
    
    [data-testid="stSidebar"] .stButton button[kind="primary"] {
        background: rgba(25, 195, 125, 0.1);
        color: #19C37D;
        font-weight: 500;
    }
    
    [data-testid="stSidebar"] .stButton button[kind="primary"]:hover {
        background: rgba(25, 195, 125, 0.15);
    }
    
    /* Header */
    .app-header {
        padding: 1.5rem 1rem;
        text-align: center;
        border-bottom: 1px solid #2d2d44;
        margin-bottom: 1rem;
    }
    
    .app-header h2 {
        color: #FFFFFF;
        font-size: 1.4rem;
        font-weight: 600;
        margin: 0;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 0.5rem;
    }
    
    .app-header .material-icons {
        font-size: 28px;
        color: #19C37D;
    }
    
    /* Chat messages */
    .user-message {
        background: linear-gradient(135deg, #2d2d44 0%, #3a3a52 100%);
        padding: 1.5rem;
        margin: 1rem 0;
        border-radius: 12px;
        color: #ECECF1;
        max-width: 800px;
        margin-left: auto;
        margin-right: auto;
        border-left: 3px solid #19C37D;
        box-shadow: 0 2px 8px rgba(0,0,0,0.2);
    }
    
    .assistant-message {
        background: linear-gradient(135deg, #3d3d54 0%, #4a4a62 100%);
        padding: 1.5rem;
        margin: 1rem 0;
        border-radius: 12px;
        color: #ECECF1;
        max-width: 800px;
        margin-left: auto;
        margin-right: auto;
        border-left: 3px solid #AB68FF;
        box-shadow: 0 2px 8px rgba(0,0,0,0.2);
    }
    
    .system-message {
        background: rgba(25, 195, 125, 0.1);
        padding: 1rem;
        margin: 1rem 0;
        border-radius: 12px;
        color: #19C37D;
        font-size: 0.9rem;
        max-width: 800px;
        margin-left: auto;
        margin-right: auto;
        border: 1px solid rgba(25, 195, 125, 0.3);
        font-style: italic;
    }
    
    /* Message role labels */
    .message-role {
        font-weight: 600;
        margin-bottom: 0.75rem;
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 1px;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    
    .user-role {
        color: #19C37D;
    }
    
    .assistant-role {
        color: #AB68FF;
    }
    
    /* Input styling */
    .stTextInput input {
        background-color: #2d2d44;
        color: #ECECF1;
        border: 1px solid #3d3d54;
        border-radius: 10px;
        padding: 1rem;
        font-size: 1rem;
        transition: all 0.3s ease;
    }
    
    .stTextInput input:focus {
        border-color: #19C37D;
        box-shadow: 0 0 0 2px rgba(25, 195, 125, 0.2);
        background-color: #353549;
    }
    
    /* Button styling */
    .stButton button {
        background: linear-gradient(135deg, #19C37D 0%, #17B56F 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.6rem 1.2rem;
        font-weight: 600;
        transition: all 0.3s ease;
        box-shadow: 0 2px 6px rgba(25, 195, 125, 0.3);
        text-transform: uppercase;
        letter-spacing: 0.5px;
        font-size: 0.85rem;
    }
    
    .stButton button:hover {
        background: linear-gradient(135deg, #17B56F 0%, #159F62 100%);
        box-shadow: 0 4px 12px rgba(25, 195, 125, 0.4);
        transform: translateY(-1px);
    }
    
    /* File uploader */
    [data-testid="stFileUploader"] {
        background: linear-gradient(135deg, #2d2d44 0%, #3a3a52 100%);
        border: 2px dashed #19C37D;
        border-radius: 12px;
        padding: 3rem;
        transition: all 0.3s ease;
    }
    
    [data-testid="stFileUploader"]:hover {
        border-color: #17B56F;
        box-shadow: 0 4px 20px rgba(25, 195, 125, 0.2);
    }
    
    [data-testid="stFileUploader"] label {
        color: #ECECF1;
        font-weight: 500;
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar {
        width: 10px;
        height: 10px;
    }
    
    ::-webkit-scrollbar-track {
        background: #1a1a2e;
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(135deg, #19C37D 0%, #17B56F 100%);
        border-radius: 5px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: linear-gradient(135deg, #17B56F 0%, #159F62 100%);
    }
    
    /* Source boxes */
    .source-box {
        background: linear-gradient(135deg, #2d2d44 0%, #353549 100%);
        border-left: 4px solid #19C37D;
        padding: 1rem;
        margin: 0.75rem 0;
        border-radius: 8px;
        font-size: 0.85rem;
        color: #C5C5D2;
        box-shadow: 0 2px 6px rgba(0,0,0,0.2);
        transition: all 0.3s ease;
    }
    
    .source-box:hover {
        border-left-color: #17B56F;
        transform: translateX(4px);
    }
    
    .source-box strong {
        color: #19C37D;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin-bottom: 0.5rem;
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar {
        width: 10px;
        height: 10px;
    }
    
    ::-webkit-scrollbar-track {
        background: #1a1a2e;
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(135deg, #19C37D 0%, #17B56F 100%);
        border-radius: 5px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: linear-gradient(135deg, #17B56F 0%, #159F62 100%);
    }
    
    /* Empty state */
    .empty-state {
        text-align: center;
        color: #8E8EA0;
        padding: 4rem 2rem;
        max-width: 800px;
        margin: auto;
    }
    
    .empty-state h1 {
        color: #FFFFFF;
        font-size: 2.5rem;
        margin-bottom: 1.5rem;
        font-weight: 700;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 1rem;
    }
    
    .empty-state h1 .material-icons {
        font-size: 3rem;
        color: #19C37D;
    }
    
    .empty-state p {
        font-size: 1.2rem;
        line-height: 1.8;
        color: #B4B4C6;
        font-weight: 400;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None
if "pdf_uploaded" not in st.session_state:
    st.session_state.pdf_uploaded = False
if "current_file_name" not in st.session_state:
    st.session_state.current_file_name = None

# Helper functions
def create_new_chat(first_message=""):
    """Create a new chat session"""
    try:
        response = requests.post(
            f"{API_URL}/api/chat/create",
            json={"first_message": first_message}
        )
        if response.status_code == 200:
            return response.json().get("chat_id")
    except:
        pass
    return None

def add_message_to_chat(chat_id, role, content, sources=None):
    """Add a message to the chat"""
    try:
        requests.post(
            f"{API_URL}/api/chat/message",
            json={
                "chat_id": chat_id,
                "role": role,
                "content": content,
                "sources": sources
            }
        )
    except:
        pass

def load_chats():
    """Load all chats from backend"""
    try:
        response = requests.get(f"{API_URL}/api/chat/list")
        if response.status_code == 200:
            return response.json().get("chats", [])
    except:
        pass
    return []

def load_chat_history(chat_id):
    """Load chat history from backend"""
    try:
        response = requests.get(f"{API_URL}/api/chat/history/{chat_id}")
        if response.status_code == 200:
            return response.json().get("messages", [])
    except:
        pass
    return []

def delete_chat(chat_id):
    """Delete a chat"""
    try:
        response = requests.delete(f"{API_URL}/api/chat/{chat_id}")
        return response.status_code == 200
    except:
        return False

# Sidebar
with st.sidebar:
    st.markdown("""
    <div class="app-header">
        <h2><span class="material-icons">school</span> AI Study Companion</h2>
    </div>
    """, unsafe_allow_html=True)
    
    # New chat button
    if st.button("+ New Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.current_chat_id = None
        st.session_state.pdf_uploaded = False
        st.session_state.current_file_name = None
        st.rerun()
    
    st.markdown("---")
    
    # Chat history
    st.markdown("<h3 style='color: #ECECF1; font-size: 1rem; display: flex; align-items: center; gap: 0.5rem;'><span class='material-icons' style='font-size: 1.2rem;'>history</span> Recent Chats</h3>", unsafe_allow_html=True)
    
    chats = load_chats()
    for chat in chats:
        chat_id = chat.get("chat_id")
        title = chat.get("title", "New Chat")
        is_active = chat_id == st.session_state.current_chat_id
        
        col1, col2 = st.columns([4, 1])
        with col1:
            # Simple text button
            if st.button(
                title,
                key=f"chat_{chat_id}",
                use_container_width=True,
                type="primary" if is_active else "secondary"
            ):
                st.session_state.current_chat_id = chat_id
                st.session_state.messages = load_chat_history(chat_id)
                st.session_state.pdf_uploaded = True
                st.rerun()
        
        with col2:
            # Trash icon - direct delete
            if st.button("🗑️", key=f"delete_{chat_id}"):
                if delete_chat(chat_id):
                    if st.session_state.current_chat_id == chat_id:
                        st.session_state.messages = []
                        st.session_state.current_chat_id = None
                        st.session_state.pdf_uploaded = False
                        st.session_state.current_file_name = None
                    st.rerun()

# Main chat area
if not st.session_state.messages and not st.session_state.pdf_uploaded:
    # Empty state - show upload
    st.markdown("""
    <div class="empty-state">
        <h1><span class="material-icons">menu_book</span> AI Study Companion</h1>
        <p>Upload a PDF to get started. I'll help you understand complex concepts, summarize chapters, and create study materials.</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Center the uploader
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        uploaded_file = st.file_uploader(
            "Drop your PDF here",
            type=["pdf"],
            label_visibility="collapsed"
        )
        
        if uploaded_file:
            with st.spinner("Processing PDF... (This may take up to a minute for the first upload)"):
                try:
                    # Reset file pointer to beginning
                    uploaded_file.seek(0)
                    
                    # Read file bytes
                    file_bytes = uploaded_file.read()
                    
                    # Prepare multipart form data
                    files = {"file": (uploaded_file.name, file_bytes, "application/pdf")}
                    
                    response = requests.post(f"{API_URL}/api/upload/pdf", files=files, timeout=120)
                    
                    if response.status_code == 200:
                        st.session_state.pdf_uploaded = True
                        st.session_state.current_file_name = uploaded_file.name
                        st.success(f"Success! {uploaded_file.name} uploaded successfully!")
                        st.rerun()
                    else:
                        error_msg = response.json().get("detail", "Unknown error")
                        st.error(f"Failed to upload PDF: {error_msg}")
                except requests.exceptions.ConnectionError:
                    st.error("Cannot connect to backend. Make sure the server is running on port 8000.")
                except requests.exceptions.Timeout:
                    st.error("Upload timed out. File might be too large.")
                except Exception as e:
                    st.error(f"Error: {str(e)}")

else:
    # Chat interface
    # Display file info
    if st.session_state.current_file_name:
        st.markdown(f"<div style='text-align: center; color: #8E8EA0; padding: 1rem; font-size: 0.95rem; display: flex; align-items: center; justify-content: center; gap: 0.5rem;'><span class='material-icons' style='font-size: 1.2rem;'>description</span> {st.session_state.current_file_name}</div>", unsafe_allow_html=True)
    
    # Messages container
    messages_container = st.container()
    
    with messages_container:
        for msg in st.session_state.messages:
            role = msg.get("role")
            content = msg.get("content")
            sources = msg.get("sources", [])
            
            if role == "user":
                st.markdown(f"""
                <div class="user-message">
                    <div class="message-role user-role"><span class="material-icons" style="font-size: 18px;">person</span> You</div>
                    <div>{content}</div>
                </div>
                """, unsafe_allow_html=True)
            
            elif role == "assistant":
                st.markdown(f"""
                <div class="assistant-message">
                    <div class="message-role assistant-role"><span class="material-icons" style="font-size: 18px;">smart_toy</span> Assistant</div>
                    <div>{content}</div>
                </div>
                """, unsafe_allow_html=True)
                
                if sources:
                    for i, source in enumerate(sources, 1):
                        text = source.get("text", "")
                        page = source.get("page", "N/A")
                        st.markdown(f"""
                        <div class="source-box">
                            <strong><span class="material-icons" style="font-size: 16px;">bookmark</span> Source {i}</strong> (Page {page})<br/>
                            {text[:200]}...
                        </div>
                        """, unsafe_allow_html=True)
            
            elif role == "system":
                st.markdown(f"""
                <div class="system-message">
                    {content}
                </div>
                """, unsafe_allow_html=True)
    
    # Input at bottom
    st.markdown("<div style='height: 2rem;'></div>", unsafe_allow_html=True)
    
    question = st.chat_input("Message AI Study Companion...")
    
    if question:
        # Create chat on first question if doesn't exist yet
        if not st.session_state.current_chat_id:
            st.session_state.current_chat_id = create_new_chat(question)
            
            # Add initial system message
            if st.session_state.current_file_name:
                msg = f"I've analyzed {st.session_state.current_file_name}. Ask me anything!"
                add_message_to_chat(st.session_state.current_chat_id, "system", msg)
                st.session_state.messages.append({
                    "role": "system",
                    "content": msg
                })
        
        # Add user message
        st.session_state.messages.append({
            "role": "user",
            "content": question
        })
        
        add_message_to_chat(st.session_state.current_chat_id, "user", question)
        
        # Get answer
        try:
            response = requests.post(
                f"{API_URL}/api/query/ask",
                json={"question": question, "top_k": 3}
            )
            
            if response.status_code == 200:
                data = response.json()
                answer = data.get("answer", "No answer generated")
                sources = data.get("sources", [])
                
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": sources
                })
                
                add_message_to_chat(
                    st.session_state.current_chat_id,
                    "assistant",
                    answer,
                    sources
                )
        except:
            st.session_state.messages.append({
                "role": "assistant",
                "content": "Sorry, I encountered an error processing your question."
            })
        
        st.rerun()
