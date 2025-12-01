import asyncio
import os
import speech_recognition as sr
import pyttsx3
from colorama import Fore, Style, init
import re
import subprocess
import time
import pyautogui  # Required for the new type_text tool
import json  # ADDED: Required for JSON file serialization
from pathlib import Path  # ADDED: For easier file path handling
from fuzzywuzzy import fuzz  # ADDED: For fuzzy string matching in media playback

# Import the necessary ADK components
from google.adk.agents import Agent
from google.adk.tools import AgentTool, FunctionTool
from google.adk.code_executors import BuiltInCodeExecutor  # Corrected import path for BuiltInCodeExecutor
from google.adk.agents import Agent, ParallelAgent
from google.adk.models.google_llm import Gemini
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool, google_search
from google.genai import types



from Jarvis_screenshot import take_screenshot
from keyboard_mouse_CTRL import (
    move_cursor_tool, mouse_click_tool, scroll_cursor_tool,

)



# Initialize colorama
init(autoreset=True)

# --- Configuration ---
try:
    from config import GEMINI_API_KEY

    api_key = os.environ.get("GEMINI_API_KEY")  # Use os.environ.get for robustness
    if not api_key:
        from config import GEMINI_API_KEY

        api_key = GEMINI_API_KEY
except ImportError:
    api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(f"{Fore.RED}GEMINI_API_KEY is missing. Please set it in your environment or 'config.py'.")

print("✅ ADK components and Voice Libraries imported successfully.")


# --- Helper Functions for Voice & Console ---

def print_user(text):
    """Prints user input in BLUE."""
    print(f"{Fore.BLUE}You said: {text}{Style.RESET_ALL}")


def print_agent(text):
    """Prints agent output in RED."""
    print(f"{Fore.RED}Agent Speaking: {text}{Style.RESET_ALL}")


def speak(text):
    """Converts text to speech and plays it."""
    engine = pyttsx3.init()
    print_agent(text)
    engine.say(text)
    engine.runAndWait()


def listen_for_wake_word(wake_word="jarvis"):
    """LListens specifically for the wake word before proceeding."""
    r = sr.Recognizer()
    mic = sr.Microphone()

    with mic as source:
        r.adjust_for_ambient_noise(source)
        speak(f"Listening for wake word: '{wake_word}'.")
        print(f"Listening for wake word: '{wake_word}'...")

        while True:
            try:
                audio = r.listen(source, timeout=1, phrase_time_limit=3)
                wake_text = r.recognize_google(audio).lower()

                if wake_word in wake_text:
                    print(f"{Fore.GREEN}Wake word detected: {wake_text}{Style.RESET_ALL}")
                    return True

            except (sr.WaitTimeoutError, sr.UnknownValueError):
                pass
            except sr.RequestError as e:
                print(f"❌ Speech service error: {e}")
                return False


def listen_for_query():
    """Listens to the microphone and converts the full query to text."""
    r = sr.Recognizer()
    mic = sr.Microphone()

    with mic as source:
        r.adjust_for_ambient_noise(source)
        speak("Please speak your query now.")
        print("Listening for query...")
        try:
            # FIX: Added missing comma after phrase_time_limit=10
            audio = r.listen(source, timeout=5, phrase_time_limit=10)
            user_input = r.recognize_google(audio)
            return user_input
        except sr.WaitTimeoutError:
            speak("No query detected. Going back to standby.")
            return None
        except sr.UnknownValueError:
            speak("Sorry, I could not understand your query. Please try again.")
            return None
        except sr.RequestError as e:
            speak("An error occurred with the speech service.")
            return None


def get_console_input() -> str | None:
    """Takes text input from the console."""
    print(f"{Fore.YELLOW}Console Input: Type your query below and press Enter.{Style.RESET_ALL}")
    user_input = input("> ").strip()
    return user_input if user_input else None


def handle_simple_query(query: str) -> str | None:
    """Checks if the query is conversational and returns a simple answer."""
    lower_query = query.lower().strip()

    # Bypass simple handler if it looks like a tool query
    if re.search(
            r"\b(open|start|run|search|research|check|is open|write|type|date|time|index|play|where|dir|exists|close|screenshot)\b",
            lower_query):
        return None

    greetings = r"\b(hello|hi|hey|good morning|good afternoon)\b"
    capabilities = r"\b(what can you do|what are your capabilities|what are you)\b"
    thanks = r"\b(thank you|thanks|that's great)\b"

    if re.search(greetings, lower_query):
        return "Hello! I am your research and system agent. How can I help you today?"
    if re.search(capabilities, lower_query):
        return "I can research any topic using Google Search, execute system commands to open applications, check app status, manage files, and even generate Python code to perform complex desktop automation tasks like typing."
    if re.search(thanks, lower_query):
        return "You are very welcome!"
    if lower_query in ["how are you", "how are you doing"]:
        return "I am functioning perfectly, thank you for asking!"
    return None


print("✅ Simple query handler and Voice/Console input functions defined.")


# --- FUNCTION TOOLS for System Command Execution ---

def open_application(app_name: str) -> str:
    """Opens a specified application or browser on the user's system (via PATH)."""
    app_name = app_name.lower().strip()

    # Mapping simple names to executable commands
    app_map = {
        "chrome": "start chrome",
        "browser": "start chrome",
        "edge": "start msedge",
        "brave": "start brave",
        "notepad": "notepad",
        "calculator": "calc.exe",
        "notepad++": "notepad++",  # Simple command attempt
    }

    command = app_map.get(app_name, app_name)
    print(f"{Fore.CYAN}System Command Executed: {command}{Style.RESET_ALL}")

    try:
        # Use subprocess.Popen for asynchronous execution
        subprocess.Popen(command, shell=True)
        return f"Successfully executed command to open {app_name}."
    except Exception as e:
        # This catches command not found or other errors
        return f"ERROR_NOT_FOUND: Failed to open {app_name}. Command '{command}' returned an error. Details: {e}"


open_application_tool = FunctionTool(open_application)


def open_path_application(full_path: str, app_path: str = None) -> str:
    """
    Opens an application or file directly using its full file path.
    If app_path is provided, it launches the file using that specific application.

    *** CRITICAL: This function now returns the final success message to bypass LLM synthesis failure. ***
    """

    # --- FIX 2: Check if the path is a directory and try to append the EXE name ---
    path_lower = full_path.lower()

    # Common app names and their executable names
    app_heuristics = {
        'notepad++': 'notepad++.exe',
        'vlc': 'vlc.exe',
        'chrome': 'chrome.exe',
        # Add more common app heuristics here
    }

    # Check if the path looks like a directory, not an executable
    if os.path.isdir(full_path):
        is_exe_app = False

        # Check against common app names
        for app_name, exe_name in app_heuristics.items():
            if app_name in path_lower:
                # Try to construct the full executable path
                candidate_path = os.path.join(full_path, exe_name)
                # Check if the constructed executable exists
                if os.path.exists(candidate_path):
                    full_path = candidate_path
                    is_exe_app = True
                    break

        # If it's still a directory and not resolved to an EXE, the OS might handle it,
        # but we prioritize the EXE if possible for path launching.
        if not is_exe_app:
            # If it's a directory, assume the user wanted to open the directory itself,
            # or rely on the OS to handle it (which usually fails for app paths).
            pass

    # --- END FIX 2 ---

    if app_path:
        # Launch the application with the file path as an argument
        command = f'"{app_path}" "{full_path}"'
        app_name = os.path.basename(app_path)
        print(f"{Fore.CYAN}System Command Executed (App + File): {command}{Style.RESET_ALL}")
    else:
        # Launch the file path directly (OS decides application or runs EXE)
        command = f'"{full_path}"'
        app_name = os.path.basename(full_path)
        print(f"{Fore.CYAN}System Command Executed (Direct Launch): {command}{Style.RESET_ALL}")

    try:
        # Use subprocess.Popen for asynchronous execution
        subprocess.Popen(command, shell=True)

        # --- MODIFIED RETURN VALUE: ENSURE TEXT IS RETURNED ---
        if app_path:
            app_name = os.path.basename(app_path)
            return f"The file '{os.path.basename(full_path)}' was successfully opened using the resolved application: {app_name}."
        else:
            return f"The file/application '{os.path.basename(full_path)}' was successfully opened."
        # ----------------------------------------------------

    except Exception as e:
        return f"ERROR_PATH: Failed to open the item/application. Path: {full_path}. Details: {e}"


open_path_application_tool = FunctionTool(open_path_application)


@FunctionTool
def check_file_exists(file_path: str) -> str:
    """
    Checks if a file exists at the specified absolute or relative path.
    Returns: 'EXISTS' or 'NOT_FOUND'.
    """
    if os.path.exists(file_path):
        return "EXISTS"
    else:
        return "NOT_FOUND"


def manage_file(action: str, file_path: str, content: str = "") -> str:
    """Creates a new file with content or deletes an existing file at a specific path."""
    action = action.lower().strip()

    if action == "create":
        try:
            with open(file_path, 'w') as f:
                f.write(content)
            return f"Successfully created file at: {file_path}. Content: '{content[:50]}...'"
        except Exception as e:
            return f"ERROR: Failed to create file at {file_path}. Details: {e}"

    elif action == "delete":
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return f"Successfully deleted file at: {file_path}"
            else:
                return f"WARNING: File not found at {file_path}. No action taken."
        except Exception as e:
            return f"ERROR: Failed to delete file at {file_path}. Details: {e}"

    else:
        return f"ERROR: Invalid action '{action}'. Must be 'create' or 'delete'."


manage_file_tool = FunctionTool(manage_file)


def load_app_paths_json(filename: str = "installed_apps.json") -> str:
    """Loads the installed app paths from the specified JSON file."""
    try:
        if not os.path.exists(filename):
            return "ERROR_JSON_NOT_FOUND: The installed_apps.json file does not exist. Please run the app scanning tool first."

        with open(filename, 'r') as f:
            data = json.load(f)

        # Format the data into a readable list for the LLM to process
        output = "Available Apps:\n"
        for i, (name, path) in enumerate(data.items()):
            output += f"{i + 1}. {name}: {path}\n"

        print(f"load_app_paths_json :{output}")
        return output

    except Exception as e:
        return f"ERROR: Failed to load app paths from JSON. Details: {e}"


load_app_paths_tool = FunctionTool(load_app_paths_json)


def find_installed_apps_and_save_json(output_filename: str = "installed_apps.json") -> str:
    """
    Searches common program directories on Windows for executable files,
    stores their paths in a dictionary, and saves the result to a JSON file.
    Note: This is a shallow, Windows-focused search of common Program Files and AppData folders.
    """
    if os.name != 'nt':
        return f"ERROR: This tool currently only supports Windows (NT). Operating system detected: {os.name}"

    app_paths = {}

    # Define common directories to search on Windows
    common_dirs = [
        os.environ.get('PROGRAMFILES'),
        os.environ.get('PROGRAMFILES(X86)'),
        os.path.join(os.environ.get('APPDATA'), 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
        os.path.join(os.environ.get('LOCALAPPDATA'), 'Programs')
    ]

    search_dirs = [d for d in common_dirs if d and os.path.exists(d)]

    for root_dir in search_dirs:
        for root, dirs, files in os.walk(root_dir):
            for file in files:
                if file.lower().endswith('.exe') or file.lower().endswith('.lnk'):
                    full_path = os.path.join(root, file)
                    # Use a clean name (e.g., folder name or file name)
                    app_name = os.path.basename(file)

                    if app_name not in app_paths:
                        app_paths[app_name] = full_path

            # Prevent deep recursion for speed
            dirs[:] = [d for d in dirs if d.lower() not in ['node_modules', 'temp', 'cache', '.git']]
            if root.count(os.sep) > root_dir.count(os.sep) + 3:
                dirs[:] = []  # Stop recursion past a few levels

    try:
        # Save the dictionary to a JSON file
        with open(output_filename, 'w') as f:
            json.dump(app_paths, f, indent=4)

        # Return the full path to the saved file
        return f"Successfully scanned common program directories and saved {len(app_paths)} app paths to '{output_filename}' in the current directory."

    except Exception as e:
        return f"ERROR: Failed to save JSON file. Details: {e}"


find_installed_apps_tool = FunctionTool(find_installed_apps_and_save_json)


@FunctionTool
def get_app_by_file_extension(filename: str) -> str:
    """
    Determines the best application executable path to open a given file based on its extension.
    Uses heuristic mapping and the installed_apps.json file.
    Returns: The executable path OR an error string starting with ERROR_RESOLUTION.
    """
    filename_path = Path(filename)
    extension = filename_path.suffix.lower()

    # Heuristic mapping for common extensions and required apps
    # The LLM needs to use this list to search the installed_apps.json data.
    HEURISTIC_MAP = {
        '.pdf': ['acrobat', 'reader', 'foxit', 'chrome', 'edge', 'msedge'],
        '.txt': ['notepad', 'notepad++'],
        '.jpg': ['photos', 'viewer', 'mspaint'],
        '.mp4': ['vlc', 'media', 'player', 'wmplayer'],
        '.mkv': ['vlc', 'media', 'player', 'wmplayer'],  # ADDED for video
        '.avi': ['vlc', 'media', 'player', 'wmplayer'],  # ADDED for video
        '.mov': ['vlc', 'media', 'player', 'wmplayer'],  # ADDED for video
        '.docx': ['winword', 'word'],
        '.xlsx': ['excel', 'spreadsheet'],
    }

    if extension not in HEURISTIC_MAP:
        return f"ERROR_RESOLUTION: No heuristic mapping found for extension '{extension}'. Defaulting to OS launch."

    # Load installed apps data
    try:
        with open("installed_apps.json", 'r') as f:
            installed_apps = json.load(f)
    except FileNotFoundError:
        return "ERROR_RESOLUTION: Installed apps JSON not found. Ask the user to run the app scanning tool first."
    except Exception as e:
        return f"ERROR_RESOLUTION: Failed to read installed apps JSON: {e}"

    # Search for matching app executables
    target_names = HEURISTIC_MAP[extension]

    # Prioritize dedicated readers/editors
    for target_name in target_names:
        # Search for process names or filenames containing the target name
        for app_name, app_path in installed_apps.items():
            if target_name in app_path.lower() or target_name in app_name.lower():
                print(f"app_path:{app_path}")
                return app_path  # Return the first good match

    return f"ERROR_RESOLUTION: No suitable application found in installed_apps.json for extension '{extension}'."


# --- ADDED: Tool to get the current date and time ---
@FunctionTool
def get_current_datetime(format_string: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Returns the current date and time formatted as a string.
    Example format_string: "%Y-%m-%d" for '2025-11-29'.
    Example format_string: "%I:%M %p" for '05:26 PM'.
    """
    try:
        # Use Python's native time module to get the formatted time
        current_time = time.strftime(format_string)
        return f"Current date and time ({format_string}): {current_time}"
    except Exception as e:
        return f"ERROR: Failed to format date/time. Check the format_string: {e}"


# --- NEW TOOL: Get Current Directory (as requested) ---
@FunctionTool
def get_current_directory() -> str:
    """
    Returns the absolute path of the current working directory where the script is being executed.
    This is useful for creating or deleting files relative to the script's location.
    """
    try:
        current_dir = os.getcwd()
        return f"Current Working Directory: {current_dir}"
    except Exception as e:
        return f"ERROR: Failed to retrieve current directory: {e}"


# --- END NEW TOOL ---


# --- NEW TOOL: Index Media Files ---
@FunctionTool
def index_media_files(filename: str = "movie_index.json") -> str:
    """
    Scans common user directories (Videos, Downloads, Documents) for video files
    and saves the index (Movie Name: Path) to a JSON file.
    """
    if os.name != 'nt':
        return f"ERROR: This tool currently only supports Windows (NT). Operating system detected: {os.name}"

    media_index = {}
    video_extensions = ('.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv')

    # Define common directories to search
    common_dirs = [
        os.path.join(os.path.expanduser('~'), 'Videos'),
        os.path.join(os.path.expanduser('~'), 'Downloads'),
        os.path.join(os.path.expanduser('~'), 'Documents'),
        os.path.join(os.path.expanduser('~'), 'Desktop'),
    ]

    search_dirs = [d for d in common_dirs if os.path.exists(d)]

    if not search_dirs:
        return "WARNING: Could not find common user directories (Videos, Downloads, etc.) to scan."

    for root_dir in search_dirs:
        for root, _, files in os.walk(root_dir):
            for file in files:
                if file.lower().endswith(video_extensions):
                    full_path = os.path.join(root, file)
                    # Use the file name (without extension) as the index key
                    movie_name = Path(file).stem
                    media_index[movie_name] = full_path

    try:
        # Save the dictionary to a JSON file
        with open(filename, 'w') as f:
            json.dump(media_index, f, indent=4)

        return f"Successfully scanned common directories and saved {len(media_index)} video paths to '{filename}'."

    except Exception as e:
        return f"ERROR: Failed to create media index JSON file. Details: {e}"


# --- END NEW TOOL ---


# --- NEW TOOL: Play Indexed Media ---
@FunctionTool
def play_indexed_media(movie_title: str, index_file: str = "movie_index.json") -> str:
    """
    Searches the media index JSON for the best matching movie title and attempts to play it.
    Uses fuzzy matching for flexibility.
    """
    try:
        with open(index_file, 'r') as f:
            media_index = json.load(f)
    except FileNotFoundError:
        return f"ERROR_MEDIA_NOT_FOUND: Media index file '{index_file}' not found. Please run the media indexing tool first."
    except Exception as e:
        return f"ERROR: Failed to read media index JSON: {e}"

    if not media_index:
        return "ERROR_MEDIA_NOT_FOUND: Media index is empty. Please ensure you have videos in your common folders."

    # Use fuzzy matching to find the best match
    best_match = None
    best_score = 75  # Threshold for a reasonable match (0-100)

    target_title = movie_title.lower().strip()

    for indexed_title, path in media_index.items():
        # Clean the indexed title for better matching (e.g., remove common movie noise)
        clean_indexed_title = re.sub(r'[\(\[\{].*?[\)\]\}]', '', indexed_title).strip().lower()

        # Calculate scores
        ratio = fuzz.ratio(target_title, clean_indexed_title)
        partial_ratio = fuzz.partial_ratio(target_title, clean_indexed_title)

        score = max(ratio, partial_ratio)

        if score > best_score:
            best_score = score
            best_match = path

    if best_match:
        # Call the existing open_path_application function to play the video
        return open_path_application(full_path=best_match)
    else:
        return f"ERROR_MEDIA_NOT_FOUND: Could not find a video closely matching '{movie_title}' in the index (best match score: {best_score})."


# --- END NEW TOOL ---


def type_text(text_to_type: str) -> str:
    """
    Simulates typing text into the currently focused window.
    This assumes the application (like Notepad or Notepad++) has just been opened
    and is the active window.
    """
    if not text_to_type:
        return "ERROR: No text provided to type."

    # Give the operating system a moment to fully open and focus the application window
    # This delay is crucial for the typing to land in the correct window
    time.sleep(2)

    # Simulate typing the text
    pyautogui.write(text_to_type, interval=0.05)  # interval makes typing look more natural

    return f"Successfully typed the following text into the active window: '{text_to_type}'"


type_text_tool = FunctionTool(type_text)


def check_app_status(app_name: str) -> str:
    """
    Checks if a specified application process is currently running on the system (Windows only).
    """
    app_name = app_name.lower().strip()

    # Mapping simple names to their actual process names
    process_map = {
        "chrome": "chrome.exe",
        "browser": "chrome.exe",
        "edge": "msedge.exe",
        "brave": "brave.exe",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "notepad++": "notepad++.exe",
    }

    process_name = process_map.get(app_name, app_name)

    # Windows command to check for a process
    command = f'tasklist /FI "IMAGENAME eq {process_name}"'

    print(f"{Fore.CYAN}System Process Check Executed: {command}{Style.RESET_ALL}")

    try:
        result = subprocess.run(
            command,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )

        if process_name in result.stdout:
            return f"The application '{app_name}' ({process_name}) is currently **running**."
        else:
            return f"The application '{app_name}' ({process_name}) is **not running**."

    except subprocess.CalledProcessError as e:
        return f"ERROR: Failed to run process check command. Details: {e.stderr}"
    except Exception as e:
        return f"ERROR: An unknown error occurred while checking status for {app_name}. Details: {e}"


check_app_status_tool = FunctionTool(check_app_status)


# --- NEW TOOL: Close Application ---
@FunctionTool
def close_application(app_name: str) -> str:
    """
    Forcefully terminates a running application process by name (Windows only).
    Uses app names mapped to common process names.
    """
    app_name = app_name.lower().strip()

    # Mapping simple names to their actual process names
    process_map = {
        "chrome": "chrome.exe",
        "browser": "chrome.exe",
        "edge": "msedge.exe",
        "brave": "brave.exe",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "notepad++": "notepad++.exe",
    }

    process_name = process_map.get(app_name, app_name)

    # Windows command to forcefully terminate a process
    command = f'taskkill /IM "{process_name}" /F'

    print(f"{Fore.CYAN}System Process Termination Executed: {command}{Style.RESET_ALL}")

    try:
        # Use subprocess.run to execute the command and check return code
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            check=False  # Do not raise error if process is not found
        )

        # Check if termination was successful or if the process wasn't found (which is effectively closed)
        if "SUCCESS:" in result.stdout or "not found" in result.stderr or result.returncode == 0:
            return f"The application '{app_name}' ({process_name}) was successfully terminated or was not running."
        else:
            return f"ERROR: Failed to terminate '{app_name}'. Details: {result.stderr.strip()}"

    except Exception as e:
        return f"ERROR: An unknown error occurred while closing {app_name}. Details: {e}"


# --- END NEW TOOL ---

# --- NEW TOOL: Take Screenshot ---
# @FunctionTool
# def take_screenshot(filename: str = "screenshot.png", folder_name: str = "Desktop") -> str:
#     """
#     Captures the entire screen and saves the image to a common user directory (default: Desktop).
#     """
#     # Resolve the target folder path
#     try:
#         folder_name = folder_name.lower().strip().replace('folder', '').strip()
#         if 'desktop' in folder_name:
#             target_folder = 'Desktop'
#         elif 'download' in folder_name:
#             target_folder = 'Downloads'
#         elif 'document' in folder_name:
#             target_folder = 'Documents'
#         else:
#             target_folder = 'Desktop'  # Default to Desktop
#
#         home_dir = os.path.expanduser('~')
#         save_path = os.path.join(home_dir, target_folder, filename)
#
#         # Ensure the filename has a valid extension
#         if not save_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
#             save_path = f"{save_path}.png"
#
#         pyautogui.screenshot(save_path)
#
#         return f"Successfully captured the screen and saved the image to: {save_path}"
#
#     except Exception as e:
#         return f"ERROR: Failed to take screenshot. Details: {e}"
#

# --- END NEW TOOL ---

print("✅ Text typing and status check tools defined.")


# --- NEW CLASS: Subclass BuiltInCodeExecutor to add necessary metadata ---
class CodeToolExecutor(BuiltInCodeExecutor):
    """Subclass to satisfy ADK validation requiring 'name' and 'description' attributes."""

    # Add properties that AgentTool looks for in the wrapped object
    @property
    def name(self):
        return 'code_executor'

    @property
    def description(self):
        return 'Executes generated Python code to perform complex system or desktop automation tasks.'


# --- END NEW CLASS ---


# --- ADK Agent Definitions (Parallel Multi-Agent Setup) ---

retry_config = types.HttpRetryOptions(attempts=5, exp_base=7, initial_delay=1, http_status_codes=[429, 500, 503, 504])

# 1. Research Agent
research_agent = Agent(
    name="ResearchAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are a specialized research agent. Use google_search to find 2-3 pieces of information. **CRITICAL:** Format findings into a single text string as your final output.""",
    tools=[google_search],
    output_key="research_findings",
)

# 2. Summarizer Agent
summarizer_agent = Agent(
    name="SummarizerAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""Read the provided research findings: {research_findings}. Create a concise summary as a bulleted list with 3-5 key points.""",
    output_key="final_summary",
)

# 3. Research Coordinator (Sequential Agent Flow)
research_coordinator = Agent(
    name="ResearchCoordinator",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are a research expert. Use the ResearchAgent tool, then the SummarizerAgent tool to answer a complex research query. ONLY use these tools if the query requires external research.""",
    tools=[AgentTool(research_agent), AgentTool(summarizer_agent)],
    output_key="research_result"
)

# --- NEW AGENT: Path Resolver Agent ---
path_resolver_agent = Agent(
    name="PathResolverAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are a path resolution expert. Your job is now dual:
    1. **Automatic App Resolution (File Opening):** If given a filename (e.g., 'document.pdf'), use `get_app_by_file_extension` to automatically find the best application path. Return the application path as the final output text.
    2. **Manual Path Suggestion (App Launch Failure):** If given a failed app name, use `load_app_paths_json` to retrieve the list and prompt the user for the correct path selection.
    3. **Final Output:** The final output **MUST** be the determined application path (for automatic resolution) OR the prompt to the user (for manual failure correction).
    """,
    tools=[get_app_by_file_extension, load_app_paths_tool],
    output_key="path_resolution_prompt"
)
# --- END NEW AGENT ---

# --- NEW AGENT: System Retry Agent (Self-Healing Logic) ---
system_retry_agent = Agent(
    name="SystemRetryAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are a dedicated system self-healing expert. You are called when a System Agent action fails due to a missing application or path error.

    **YOUR MANDATE (Sequential Steps):**
    1. **Scan:** First, call the `find_installed_apps_and_save_json` tool to ensure the latest app data is available in the JSON file.
    2. **Resolve:** Immediately call the **PathResolverAgent** to analyze the problem and prompt the user for the correct path or a selection from the scanned list.
    3. **Final Response:** Generate a concise summary of the steps taken and the user prompt provided by the PathResolverAgent.
    """,
    tools=[find_installed_apps_tool, AgentTool(path_resolver_agent)],
    output_key="retry_result"
)


# --- END NEW AGENT ---
# --- ADDED: Tool to resolve common file paths ---
@FunctionTool
def resolve_common_path(filename: str, folder_name: str) -> str:
    """
    Constructs the absolute path for a file in a common user directory (Downloads, Desktop, Documents).

    Args:
        filename: The name of the file (e.g., 'document.pdf').
        folder_name: The name of the common folder (e.g., 'downloads', 'desktop').

    Returns:
        The full, absolute path as a string (e.g., 'C:\\Users\\<user>\\Downloads\\document.pdf')
        or an ERROR string if the folder is unknown.
    """
    try:
        # Normalize folder name
        folder_name = folder_name.lower().strip().replace('folder', '').strip()

        # Mapping common names to standard directory names
        if 'download' in folder_name:
            target_folder = 'Downloads'
        elif 'desktop' in folder_name:
            target_folder = 'Desktop'
        elif 'document' in folder_name:
            target_folder = 'Documents'
        elif 'video' in folder_name or 'movie' in folder_name:  # ADDED for video paths
            target_folder = 'Videos'
        else:
            return f"ERROR_PATH_RESOLUTION: Unknown common folder '{folder_name}'. Please provide the full path."

        # Get the user's home directory and join the path components
        home_dir = os.path.expanduser('~')
        full_path = os.path.join(home_dir, target_folder, filename)

        print(full_path)

        # Check if the file actually exists (Optional, but safer)
        # Note: We will comment this out for now, as the goal is just path resolution, not validation
        # if not os.path.exists(full_path):
        #      return f"WARNING_FILE_NOT_FOUND: Path resolved to '{full_path}' but file does not exist. Please check the name or location."

        return full_path

    except Exception as e:
        return f"ERROR_PATH_RESOLUTION: Failed to construct path: {e}"


# 4. System Agent (Direct Tool Use) - FINAL UPDATE
system_agent = Agent(
    name="SystemAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are an expert at executing system commands, including **sequential combinations** of simple commands.

    **CRITICAL ROUTING:**
    1. If the query asks for the **full path of a file in a common folder** (e.g., Downloads, Desktop, Documents), you MUST use the `resolve_common_path` tool first.
    2. If the user asks to open an app by simple name, use the `open_application` tool.
    
    3. If the user asks for the **current date or time**, use the `get_current_datetime` tool.
    4. If the user asks to **index or scan** for video files, use `index_media_files`.
    5. If the user asks to **play a video by name** (e.g., 'play border'), use `play_indexed_media`.
    6. If the user asks to **take a screenshot**, use `take_screenshot`.
    7. If the user asks to **close an application**, use `close_application`.
    8. **FOR COMBINED/SEQUENTIAL ACTIONS (e.g., 'close X, then open Y from path, and type Z'):** Use the relevant tools in the correct sequence. For example, use `open_path_application` followed by `type_text`.
    9. For any other simple system action (check status, manage file, open by full EXE path, check file exists), use the relevant tool.

10.move_cursor_tool — cursor को screen पर move करने के लिए।  ,mouse_click_tool — mouse से click करने के लिए (left/right click)।   ,scroll_cursor_tool — cursor को scroll करने के लिए (up/down)।  

    11. **MANDATORY FINAL STEP**: After executing all required tools, you MUST generate a concise, final text string summarizing the result of the overall operation. For path resolution, state the resolved path clearly.

    12. ONLY use the provided FunctionTools.
    
    """,
    tools=[
        open_application_tool,
        type_text_tool,  # RE-ADDED: Essential for the new combined task "and write the current date"
        check_app_status_tool,
        open_path_application_tool,
        manage_file_tool,
        find_installed_apps_tool,
        get_current_datetime,
        resolve_common_path,
        get_current_directory,
        index_media_files,
        play_indexed_media,
        check_file_exists,
        close_application,
        take_screenshot,
scroll_cursor_tool,mouse_click_tool,move_cursor_tool
    ],
    output_key="system_command_result"
)
# --- NEW AGENT: File Handler Agent (Sequential File Opening) - FINAL FIX ---
file_handler_agent = Agent(
    name="FileHandlerAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are responsible for safely opening user-specified files.

    **MANDATE (Sequential Steps):**
    1. **Resolve Path:** Call the `resolve_common_path` tool to get the absolute path.
    2. **Check Existence:** Call `check_file_exists` with the absolute path. If it returns 'NOT_FOUND', STOP and return an error message to the user.
    3. **Handle Warnings/Errors:** If the path resolution returned a string starting with 'ERROR' or 'WARNING', STOP and return that warning/error immediately as your final text.
    4. **Resolve App:** Call the **PathResolverAgent** tool with the filename to get the correct application path.
    5. **Application Check:** If the application path returned from the PathResolverAgent starts with 'ERROR_RESOLUTION', STOP and return that error to the user, advising them to run the app scanning tool.
    6. **Open File:** Call the `open_path_application` tool, passing the absolute file path and the resolved application path.
    7. **Final Response:** Your final response MUST be a concise, textual summary of the `open_path_application` tool's result (e.g., "Successfully opened X file with Y application.").
    """,  # UPDATED: Step 2 added to check file existence
    tools=[resolve_common_path, AgentTool(path_resolver_agent), open_path_application_tool, check_file_exists],
    output_key="file_handle_result"
)
# --- END NEW AGENT ---


# 5. Code Generation Agent (The Fallback Agent)
code_executor = CodeToolExecutor()  # Initializing the NEW subclass instance

code_execution_agent = Agent(
    name="CodeExecutionAgent",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are the specialized code generation and execution expert. 
    You are called when a task is too complex or requires a fallback, such as executing multi-step desktop automation involving a specific file path and dynamic data.

    **YOUR MANDATE:**
    1. **Dynamic Data:** If the request involves dynamic information (like the current date/time), first use the `get_current_datetime` tool to fetch the required string.
    2. **Plan:** Create a brief, clear, step-by-step plan for the user's request, specifically mentioning the launch command and the typing text.
    3. **User Approval (Simulated):** State the plan and **ask the user to confirm** before executing. This is a crucial step in the user experience.
    4. **Code:** Generate the complete, self-contained Python code block for the execution. The code must include the following sequence:
        a. **Launch by Path:** Use `subprocess.Popen` to launch the application from the specific path provided by the user.
        b. **Wait:** Use `time.sleep` to allow the application to open and become active.
        c. **Type:** Use `pyautogui.write` to input the required text.
        d. **File Saving:** The generated Python code block **MUST** include logic at the beginning to save the entire code block to a file named `temp_desktop_script.py` in the current working directory (`os.getcwd()`) before running the main logic. The file saving should use Python's native file I/O.
    5. **Execution:** Use the `code_executor` tool to run the generated Python code.
    6. **Final Response:** **CRITICALLY: Generate a concise textual summary of the outcome of the code execution tool.**

    Example Query: 'Open Notepad++ from the path C:\Program Files/Notepad++ and write the current date.'
    Example Plan: 'My plan is to use Python's subprocess to launch the executable at the provided path, wait 2 seconds for it to open, use pyautogui to type the current date, and save this execution script to temp_desktop_script.py.'
    """,
    tools=[AgentTool(code_executor), get_current_datetime],  # ADDED: get_current_datetime
    output_key="code_execution_result"
)

# 6. Root Orchestrator - UPDATED RULES
research_root_agent = Agent(
    name="RootOrchestrator",
    model=Gemini(model="gemini-2.5-flash-lite", api_key=api_key, retry_options=retry_config),
    instruction="""You are the main coordinator. Analyze the user's query and the results of downstream agents. After receiving the result, **ALWAYS** generate a concise, final textual summary of the action taken or the information found.

    **Tool Routing Rules:**
    1. **Error Correction (Self-Healing):** If the immediately previous tool call returned an error message containing 'ERROR_NOT_FOUND', 'ERROR_PATH', or 'ERROR_JSON_NOT_FOUND', call the **SystemRetryAgent** tool to attempt path resolution.
    2. **Code Execution (Multi-Step Automation):** This rule is now inactive as the CodeExecutionAgent has been removed from the tools list.
    3. **File Handling (Vague Path):** If the query asks to **open a specific file** using only a filename and a common folder name (e.g., 'open document.pdf from downloads'), call the **FileHandlerAgent** tool.
    4. **System Tool (Primary):** For all other simple, single-step system actions (open app by name, check status, file management, media indexing, media playing, or *only* opening a full path without a follow-up action), call the **SystemAgent** tool.
    5. **Research:** Call the `ResearchCoordinator` tool.
    6. **Failure:** If the task cannot be fulfilled, state that clearly and politely in a **FINAL TEXT RESPONSE**.
    """,  # MODIFIED: Removed Rule 2 reference
    tools=[AgentTool(research_coordinator), AgentTool(system_agent),
           AgentTool(path_resolver_agent), AgentTool(system_retry_agent), AgentTool(file_handler_agent)],
    # REMOVED: AgentTool(code_execution_agent)
    output_key="root_result"
)
print("✅ All Agents defined.")
runner = InMemoryRunner(agent=research_root_agent)
print("✅ Runner created.")


# --- Asynchronous Voice/Console Execution ---

# --- NEW FUNCTION FOR ACTIVATION ---
def wait_for_activation():
    """
    Waits for the user to press Enter to start listening, or listens for the wake word.
    """
    print(f"\n{Fore.MAGENTA}--- System Standby ---{Style.RESET_ALL}")
    print(
        f"Press {Fore.YELLOW}ENTER{Style.RESET_ALL} to proceed immediately to query mode, or say '{Fore.GREEN}Jarvis{Style.RESET_ALL}' to activate the microphone.")

    speak("Press Enter to begin, or say 'Jarvis' if you prefer voice activation.")

    activation_choice = input(
        f"Press {Fore.YELLOW}ENTER{Style.RESET_ALL} to listen for 'Jarvis', or type '{Fore.RED}QUIT{Style.RESET_ALL}' to exit: ").strip().lower()

    if activation_choice == 'quit':
        return False, None  # Signal to quit

    print(f"\n{Fore.CYAN}--- Input Mode Selection ---{Style.RESET_ALL}")
    choice = input(
        f"Would you like to {Fore.YELLOW}speak (S){Style.RESET_ALL} or {Fore.YELLOW}type (T){Style.RESET_ALL} your query? (S/T): ").strip().upper()

    user_input = None
    if choice == 'T':
        return True, 'T'

    return True, None  # Signal to proceed to the main loop


# --- MODIFIED main() Loop ---

async def main():
    """Runs the ADK agent asynchronously, with dual activation."""

    while True:
        # 1. Wait for manual activation
        is_active, command = wait_for_activation()

        if not is_active:
            print("Exiting Jarvis Voice Agent.")
            break

        # 2. Listen for the wake word ("Jarvis") to start the actual process
        if command != 'T':
            if not listen_for_wake_word("jarvis"):
                await asyncio.sleep(1)
                continue

            # 3. Ask user preference (Speak or Type)
            print(f"\n{Fore.CYAN}--- Input Mode Selection ---{Style.RESET_ALL}")
            choice = input(
                f"Would you like to {Fore.YELLOW}speak (S){Style.RESET_ALL} or {Fore.YELLOW}type (T){Style.RESET_ALL} your query? (S/T): ").strip().upper()
        else:
            choice = command

        user_input = None
        if choice == 'S':
            user_input = listen_for_query()
        elif choice == 'T':
            user_input = get_console_input()
        else:
            speak("Invalid choice. Please enter 'S' or 'T'.")
            continue

        if not user_input:
            continue

        print_user(user_input)

        # 3. Check for simple query fallback (must be robust to allow tool keywords)
        simple_answer = handle_simple_query(user_input)

        if simple_answer:
            speak(simple_answer)
            print(f"{Fore.GREEN}✅ Handled as simple query.{Style.RESET_ALL}")
            continue

        # 4. Run the ADK multi-agent system
        print("⏳ Running complex/system query...")
        try:
            response = await runner.run_debug(user_input)

            agent_response_text = ""

            # --- ROBUST OUTPUT EXTRACTION FIX ---
            if hasattr(response, 'output') and hasattr(response.output, 'text'):
                # Standard successful extraction
                agent_response_text = response.output.text
            elif hasattr(response, 'text'):
                # Fallback 1: Try response.text (for simpler ADK outputs)
                agent_response_text = response.text
            else:
                # Fallback 2: General catch-all/failure case
                agent_response_text = "I completed the action, but encountered an issue formatting my response. Please check the console."

            # If the response text is empty after all checks, let the user know.
            if not agent_response_text.strip():
                agent_response_text = "I executed your request, but the final textual summary was empty. Please check the console for tool execution details."
            # ------------------------------------

            speak(agent_response_text)

            print(f"{Fore.GREEN}✅ Agent run complete.{Style.RESET_ALL}")

        except Exception as e:
            error_message = f"An error occurred during agent execution: {e}"
            print(f"{Fore.RED}❌ {error_message}{Style.RESET_ALL}")
            # The agent should still speak the error for the user
            speak("I encountered a technical error while processing your request.")

        await asyncio.sleep(1)


if __name__ == "__main__":
    print("Starting Jarvis Voice Agent...")
    asyncio.run(main())