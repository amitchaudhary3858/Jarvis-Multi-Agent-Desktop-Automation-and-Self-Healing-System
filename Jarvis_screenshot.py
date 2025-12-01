import pyautogui
import os
from google.adk.tools import FunctionTool, google_search
import logging
from datetime import datetime
import asyncio

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create a directory to save screenshots if it doesn't exist
SCREENSHOT_DIR = "screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

import psutil


import pyperclip

@FunctionTool
async def copy_to_clipboard(text: str) -> str:
    """
    Copies the given text to the system clipboard.
    Use this when the user wants to 'copy X to clipboard' or 'save this text for later'.
    """
    pyperclip.copy(text)
    return "✅ Text copied to clipboard."

@FunctionTool
async def paste_from_clipboard() -> str:
    """
    Retrieves text from the system clipboard.
    Use this when the user asks 'what's on my clipboard?' or 'paste clipboard content'.
    """
    return f"Clipboard content: {pyperclip.paste()}"


@FunctionTool
async def get_system_performance() -> str:
    """
    Provides current system performance metrics like CPU usage, RAM usage, and disk space.
    Use this when the user asks about computer performance, 'how is my PC running?', or 'check system resources'.
    """
    cpu_percent = psutil.cpu_percent()
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    return (f"System Performance:\n"
            f"- CPU Usage: {cpu_percent}%\n"
            f"- RAM Usage: {mem.percent}% ({mem.used / (1024**3):.2f} GB / {mem.total / (1024**3):.2f} GB)\n"
            f"- Disk Usage: {disk.percent}% ({disk.used / (1024**3):.2f} GB / {disk.total / (1024**3):.2f} GB)")

@FunctionTool
async def take_screenshot() -> str:
    """
    Captures a screenshot of the current screen and saves it as a PNG file.

    Use this tool when the user asks to "take a screenshot", "screenshot lelo",
    "screen ki photo lelo", or wants to capture what's on the screen.
    The screenshot is saved in the 'screenshots' directory with a timestamp.

    Returns:
        str: A success or failure message.
    """

    try:
        # Generate a unique filename with a timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"screenshot_{timestamp}.png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)

        # PyAutoGUI screenshot function
        # A small delay to avoid capturing the command window itself
        await asyncio.sleep(1)

        pyautogui.screenshot(filepath)

        logger.info(f"✅ Screenshot saved: {filepath}")
        return f"✅ Screenshot le liya hai, aur isse {filepath} me save kar diya hai."

    except Exception as e:
        logger.error(f"❌ Screenshot lene me error aayi: {e}")
        return f"❌ Screenshot lene me error aayi hai. Error: {e}"