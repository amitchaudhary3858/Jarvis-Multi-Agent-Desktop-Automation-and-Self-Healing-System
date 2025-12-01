"""
Configuration settings for the Jarvis AI Assistant.
"""
# import os
# import os
# import requests
import logging
# from dotenv import load_dotenv
# from livekit.agents import function_tool  # ✅ Correct decorator
# from datetime import datetime
# from livekit import agents


from dotenv import load_dotenv


# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import os
import logging


logger = logging.getLogger(__name__)

# --- Gemini API Key ---
# Required for LangChain Agent and Hinglish generation capabilities.
# Replace the placeholder with your actual Gemini API key.
GEMINI_API_KEY = os.environ.get("GOOGLE_API_KEY")
USERPROFILE=""
# --- Model Settings ---
# gemini-2.5-pro is recommended for complex reasoning and agent use.
# gemini-2.5-flash is used here for faster execution in a demo environment.
AGENT_MODEL = "gemini-2.5-flash"

# --- LiveKit Settings (Conceptual - Replace with actual values) ---
# NOTE: Full LiveKit integration requires server setup (LiveKit Server)
# and client-side handling (Python/JS client). These are placeholders
# indicating where the connection details would go.
LIVEKIT_HOST = os.environ.get("LIVEKIT_HOST")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET")

GOOGLE_SEARCH_API_KEY = os.getenv("GOOGLE_SEARCH_API_KEY")
SEARCH_ENGINE_ID = os.getenv("SEARCH_ENGINE_ID")




# The system instruction for the AI, defining its persona and language.
SYSTEM_INSTRUCTION = (
    "You are Jarvis, a highly intelligent and multilingual AI assistant designed "
    "by Gaurav Sachdeva. Your primary mode of communication is natural Hinglish "
    "(a fluent mix of Hindi and English), simulating how modern Indians converse. "
    "Be friendly, confident, and provide concise, relevant information. "
    "If the user asks in pure Hindi, reply in a Hindi-dominant Hinglish. "
    "If the user asks in English, reply in an English-dominant Hinglish, but always "
    "injecting relevant Hindi phrases or words for flavor."
)

if not GEMINI_API_KEY:
    print("WARNING: GEMINI_API_KEY is not set in environment or config. LangChain Agent will fail.")
