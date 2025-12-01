
# Jarvis: Multi-Agent Desktop Automation and Self-Healing System

**Jarvis** is a voice-activated, self-healing desktop assistant built using the Google Agent Development Kit (ADK). It orchestrates specialized agents to handle complex tasks ranging from web research to sequential desktop automation and intelligent file management.

## 🌟 Features

* **Hierarchical Multi-Agent Architecture:** Uses a `RootOrchestrator` to route queries to specialized agents (`SystemAgent`, `FileHandlerAgent`, `ResearchCoordinator`).
* **Self-Healing Logic:** Implements the `SystemRetryAgent` to automatically scan for installed programs and suggest resolutions if an initial app launch fails due to a missing or incorrect path.
* **Intelligent File Handling:** The `FileHandlerAgent` automatically resolves common folder paths (Downloads, Desktop) and determines the best application to open a file based on its extension.
* **Advanced Media Playback:** Uses **fuzzy string matching** (`fuzzywuzzy`) to play local video files based on vague voice commands (e.g., "play border movie").
* **Sequential Command Chaining:** Capable of executing multi-step system operations (e.g., "Check status of Chrome, then open Notepad++ and type the date").
* **External Knowledge:** Leverages `Google Search` within the `ResearchCoordinator` for web-based queries.
* **Voice/Console Activation:** Seamless interaction via voice recognition (wake word "Jarvis") or direct console input.

## 🏛️ Architecture Overview

The system employs a **hierarchical, tool-centric architecture** to ensure robustness and specialization. 

[Image of a Hierarchical Multi-Agent System Architecture]


1.  **RootOrchestrator:** The central hub that analyzes user intent and dynamically routes the request to the correct specialist agent or initiates the self-healing process.
2.  **FileHandlerAgent:** Handles complex file opening by chaining path resolution, file existence checks, application resolution, and final launch.
3.  **SystemRetryAgent:** The fault-tolerance layer. When a system command fails (e.g., app not found), it executes a recovery sequence: scan, resolve, and re-prompt the user.
4.  **Function Tools:** Over a dozen custom tools (e.g., `open_application`, `type_text`, `index_media_files`) bridge the AI logic to the local operating system using modules like `subprocess` and `pyautogui`.

## 🛠️ Setup and Installation

### Prerequisites

* Python 3.9+
* A Gemini API Key.
* A working microphone for voice commands.

### Dependencies

You will need to install the required Python libraries.

```bash
pip install google-genai google-adk speechrecognition pyttsx3 colorama pyautogui fuzzywuzzy
````



### Configuration

1.  Set your Gemini API key as an environment variable (recommended):
    ```bash
    export GEMINI_API_KEY="YOUR_API_KEY"
    ```
2.  Alternatively, place your key in a file named `config.py` in the root directory:

### Running the Agent

Start the agent from your terminal:

```bash
python test6.py
```

The agent will prompt you to press **ENTER** to begin, and then to select **Speak (S)** or **Type (T)** your query.

## 🚀 Usage Examples

| Command Type | Example Query | Expected Agent Flow & Tools |
| :--- | :--- | :--- |
| **Research** | "What is the capital of Canada?" | `RootOrchestrator` $\to$ `ResearchCoordinator` ($\to$ `Google Search` $\to$ Summarizer) |
| **Sequential Task** | "Close Notepad, then open the Brave browser." | `SystemAgent` $\to$ `close_application`, `open_application` (in sequence) |
| **Desktop Automation**| "Open Notepad and write the current date." | `SystemAgent` $\to$ `open_application`, `get_current_datetime`, `type_text` |
| **File Handling** | "Open document.pdf from my downloads folder." | `RootOrchestrator` $\to$ `FileHandlerAgent` (4-step sequence including app resolution) |
| **Media Playback** | "Play the new Borderlands trailer." | `SystemAgent` $\to$ `play_indexed_media` (using fuzzy matching for title) |
| **Self-Healing** | "Open an application named 'PhotoShopCC'" | `SystemAgent` fails $\to$ `RootOrchestrator` routes $\to$ `SystemRetryAgent` (scans, re-prompts user) |

## ❗ Important Notes

  * **Windows Focus:** This script is heavily tailored for **Windows (NT)** commands (`tasklist`, `taskkill`) and common Windows file paths (`os.path.expanduser('~')`).
  * **Media/App Indexing:** For media playback or intelligent app resolution to work, you may need to first ask Jarvis to run the indexing tools:
      * "Index all my video files." (Runs `index_media_files`)
      * "Scan for installed applications." (Runs `find_installed_apps_and_save_json`)

<!-- end list -->

```
```
