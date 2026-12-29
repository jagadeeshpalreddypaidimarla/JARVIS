# JARVIS · Windows personal assistant

A Python desktop assistant for Windows 11. Type a command or use a wake word to open applications, work with documents and run approved automations. Local commands can run without an AI service. Optional integrations include Ollama, Google Workspace and n8n.

## Quick start

1. Install Python 3.12 (64-bit) with the Windows Python launcher. Download the repository ZIP and extract it to a writable folder, or clone the repository.
2. Run **Install-and-Start.cmd**. Read the prompts before installing dependencies.
3. Type **Check my laptop performance**. For voice setup follow [First steps](FIRST-STEPS.txt). For a local test of browser controls open [Practice.html](Practice.html) and follow the [desktop and n8n guide](N8N-AND-DESKTOP.txt).
4. Use **Stop** to cancel pending work. Closing the dashboard may keep the assistant in the tray. Use **Quit JARVIS** to exit.

| Area | Example | Guide |
| --- | --- | --- |
| Windows applications | Open app Spotify | [Desktop apps](DESKTOP-APPS.txt) |
| Projects | Create Python API project named DemoAPI | [Command studio](STUDIO-7.md) |
| Study | Create exam notes on hashing | [Study and productivity](V5-COMMANDS.md) |
| Workflows | List n8n workflows | [Connection instructions](N8N-AND-DESKTOP.txt) |
| Google | Search Drive for notes | [Google setup](GOOGLE-SETUP.txt) |

## Development and privacy

Read the [architecture](docs/Architecture.md) and [test guide](docs/Testing.md). Run `python -m unittest discover -s tests -v` in the project environment with optional Office dependencies installed. Tests include simulated integrations. Verify microphone, Windows controls and connected accounts on the target PC.

Only connect accounts and workflows you trust. Keep local OAuth JSON, tokens, contact lists, databases, recordings and backups out of Git. Review the staged files before each push. External services can retain data and incur costs. A stop request cannot recall a submitted external action.

Windows accessibility support varies by application. The assistant does not support arbitrary desktop commands or guarantee that all actions succeed. Check results marked unverified.

## Earlier release notes and detailed setup

Read FIRST-STEPS.txt and DESKTOP-APPS.txt for the app launcher update. Use Open WhatsApp Web to request the website. Open WhatsApp now requests the desktop application.

# JARVIS 6

Start with [First steps](FIRST-STEPS.txt), [New commands](V6-COMMANDS.md) and [Coverage](FEATURES.md). The checked updater accepts original V4, V4.1, V4.2 and V5 files. The sections below cover earlier tools that remain available.

## Version 5

Open [First steps](FIRST-STEPS.txt) and [V5 commands](V5-COMMANDS.md). V5 accepts updates from V4, 4.1 and 4.2. The existing JARVIS 4 shortcut name is intentional. Background voice still needs the process running. PowerPoint support is optional.

## Version 4

Start with [APPS-AND-VOICE.txt](APPS-AND-VOICE.txt) for the mic test, installed apps, accessible fields and named contacts. See [GOOGLE-SETUP.txt](GOOGLE-SETUP.txt) for optional account connections. Accounts and contacts are separate from the activity log.

## Voice and shortcut update

Follow START-HERE.txt for the microphone meter, Talk once, keyboard shortcuts and automatic sign-in. Use Repair-Shortcuts.cmd for the new JARVIS 4 links. See docs/Commands.md for reviewed WhatsApp drafts, Business API sends, WinGet and browser controls. The microphone is optional after setup. Changing the selected device, language or threshold restarts recognition.

## Install once

1. Right-click the ZIP, select **Extract All** and keep the project in a writable local folder such as `C:\Users\YourName\JARVIS`. Keep the folder together. Avoid a synced folder or a removable drive. Show file extensions from File Explorer's **View → Show → File name extensions**. Run as a normal user.
2. Install Python **3.12, 64-bit** with the Windows launcher. Use a current patched 3.12 runtime from [Python for Windows](https://www.python.org/downloads/windows/). With the Python install manager you can use `py install 3.12`. Check with `py -3.12 --version` in Command Prompt. The app also requires [Microsoft Edge WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) and the Windows .NET Framework. If an import reports a missing DLL, check Microsoft's [Visual C++ x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
3. Close the previous version. Extract this release into its own folder. Run **Install-and-Start.cmd** and confirm with Y. Setup installs desktop, tray and voice dependencies, downloads Whisper base and enables the microphone. It asks separately before adding a Startup shortcut or downloading the optional local AI model. Use Y for automatic startup when you sign in.
4. Setup launches the app automatically. Wait until the mic says Listening. Try **Hey Jarvis, open Calculator**, then **Hide to tray**. In future use the new **Start.cmd** to launch or reopen it. It uses pythonw without a console window. The old Start menu shortcut may still point to the previous version.
5. Double-click **Check-Windows.cmd** for a read-only check of imports, the Windows helper process, default app paths, WebView2, SAPI voice count, audio format, network indicator and locally installed Ollama models. It also runs the automated test suite in temporary folders. It does not speak, record audio or move your personal files.

If you prefer a manual setup, open Command Prompt in this folder and run the following. Once installed, starting the app works without internet.

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip --isolated install --index-url https://pypi.org/simple --prefer-binary -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe app.py
```

## Background controls

| Action | Behavior |
| --- | --- |
| **Hide to tray** or × when the tray is ready | Leaves the listener running. Without a working tray, use Minimize. |
| **Show dashboard** | Say “Hey Jarvis, show dashboard”, click the tray icon or run Start.cmd again. |
| **Stop** or **Ctrl + Alt + J** when registered | Cancels active work, releases the microphone and remembers the pause. Sign-in startup skips a paused session. |
| **Resume listening** | Enables voice again. Available in the tray and in the dashboard. |
| **Quit JARVIS** | Exits this process and releases audio. Sign-in start remains as configured. |
| **Settings → Start at Windows sign-in** | Controls a per-user shortcut in the Windows Startup folder. Disable it before moving or removing the installation. |

JARVIS runs within your signed-in Windows session while your laptop is awake. It does not run while Windows is asleep or powered off. If the laptop is left unattended, press Stop first. A locked session can leave the microphone active while Windows blocks desktop controls. The tray indicator changes color with microphone state. A requested approval shows the dashboard. For safety the assistant will not grant its own approvals.

## Enable speech

The combined installer installs sounddevice and faster-whisper. **Setup-Voice.cmd** repairs the multilingual Systran base model if needed. The app runs transcription locally and tries compatible installed Windows Speech recognition if Whisper cannot initialize. The fallback depends on an installed desktop speech pack. When neither is ready the app shows a warning and retries with delays up to 60 seconds. Stop cancels the retry loop.

- In Windows **Settings → Privacy & security → Microphone**, allow microphone access for desktop apps. Choose the default input in **System → Sound**. Start JARVIS, select **Resume listening** if paused, wait for Listening and say “Hey Jarvis, open Calculator.” Pause briefly after speaking.
- You can also say “Hey Jarvis” alone and give the command within 10 seconds. **Hands-free follow-ups** is optional. When enabled, it listens for another command for 10 seconds after each task or spoken reply. It accepts nearby speech during that interval. JARVIS remembers your mic choice separately from settings. Saving a language or noise threshold change restarts recognition only when the mic was already on.
- For Hindi or Telugu, change **Recognition language** to Hindi, Telugu or Auto-detect. Keep the wake phrase at the beginning. With a suitable multilingual model, try “Hey Jarvis, క్యాల్కులేటర్ ఓపెన్ చేయి”. English is the deterministic command language. Transcription quality depends on the language, microphone, accent, model and room. The wake phrase is detected in local transcripts, so there is a pause while it recognizes the phrase. CPU use and latency vary.
- Windows SAPI reads short replies. Select an installed SAPI voice in Settings. Some Windows voices and languages are unavailable through SAPI. A fitting voice and language pack must be installed separately. Sensitive results such as screen contents and file previews are shown in the UI. No voice cloning is included.
- Use **Stop**, **Esc** with the app focused or **Ctrl + Alt + J** if shown in the footer. When listening, say **“Emergency stop”** or **“Hey Jarvis, stop”**. Voice recognition can miss or delay a stop, particularly over speaker audio. Prefer the keyboard for urgent interruptions. Stop interrupts speech, mutes the mic and cancels pending work. It cannot undo earlier steps or recall a request already sent.
- Offline recognition uses a short in-memory buffer. Audio is never saved by the recorder. A wake word cannot verify who spoke. Mute the mic in shared spaces or enable **Review every action**. Headphones reduce the chance of the assistant hearing its own speech.

## Add local intelligence

1. Install [Ollama for Windows](https://ollama.com/download/windows) and open it. Use its normal local service on 127.0.0.1 port 11434. Do not expose this service to other computers.
2. For strictly local operation, create the user environment variable `OLLAMA_NO_CLOUD` with value `1` and restart Ollama. See [Ollama local-only settings](https://docs.ollama.com/faq). JARVIS uses the local service and rejects model names containing “cloud”. Ollama has its own settings, logs and model behavior. Use trusted locally installed models only.
3. If needed, quit JARVIS using the tray menu and run **Setup-Local-AI.cmd**. It asks before downloading [qwen2.5:3b](https://ollama.com/library/qwen2.5:3b), then offers [moondream](https://ollama.com/library/moondream) for image descriptions. If Ollama is installed elsewhere, run `ollama pull qwen2.5:3b` and optionally `ollama pull moondream` from Command Prompt. Allow several GB of free space. These small models are a starting point for a 16 GB laptop. They can be slow or make planning mistakes. Larger models may need more memory.
4. Leave Ollama running. In **Settings** enable Local AI, keep the installed model names and select **Offline only** to test. Try “Explain a computer network in simple terms.” Then ask a follow-up. Once the models are cached, internet is unnecessary for these calls. You can change either local model name in Settings. Use a model supporting JSON for planning and an image-capable model for vision.

## Optional online intelligence

The app works without an OpenAI key. When cloud AI is enabled, API usage can incur costs under your API account. Keep credentials out of chat, source, screenshots, logs and shared files.

1. Obtain a key for your own [OpenAI API project](https://platform.openai.com/api-keys). Open **Edit environment variables for your account** in Windows. Under user variables create `OPENAI_API_KEY` with the key as the value. Relaunch JARVIS from a fresh session. User environment variables are accessible to processes running as you. Only use this option on a trusted personal account. To revoke it remove the variable and rotate or revoke the key at the provider.
2. Select **Settings → Automatic**, enable OpenAI requests and save. Pick a [Chat Completions model](https://developers.openai.com/api/docs/models/gpt-5.4-mini) supporting JSON output. The default is `gpt-5.4-mini`. Availability depends on the provider and account.
3. JARVIS first handles known commands locally. For open-ended requests it checks Windows connectivity. When cloud AI is configured and online, it shows the proposed prompt including relevant recent conversation before sending anything. Only approve public, non-sensitive text. If the request fails and local AI is enabled, JARVIS attempts the local model. Declining cancels the request. A timeout can occur after the provider accepted a request.
4. File Q&A and image descriptions are local only. Extractive summaries do not need a model. A report with the exact same topic as the last Wikipedia research request uses those extracts and local Ollama. An independent report uses a model’s existing knowledge. All generated text can be inaccurate. Review a draft before relying on it.

## What works offline

| Feature | Requirement |
| --- | --- |
| Typed English commands, study apps, routines, file tools, timers for approvals and activity history | Installed desktop app |
| Windows automation, screenshots, volume, brightness | An unlocked desktop and compatible installed apps, drivers and controls |
| Spoken responses | A Windows SAPI voice |
| Wake phrase and voice transcription | Combined setup and working audio input, or a compatible Windows Speech recognizer |
| Free-form planning, multilingual questions, draft reports and document questions | Local Ollama model, or an approved online provider for eligible tasks |
| Read my screen and image OCR | Optional Tesseract with English language data |
| Describe my screen or describe an image | Local Ollama vision model |
| Public website summaries, browser searches and Wikipedia research | Internet and Web permission |
| Optional OpenAI requests | Internet, key, model access, cloud setting and explicit approval |

Automatic mode checks the Windows network status every six seconds. It can be wrong behind a captive portal or proxy. Offline only disables JARVIS web and cloud tools. Other apps opened by JARVIS, Windows services and the local model server manage their own network connections. Disconnect the device for a physically offline test.

## Files, permissions and limits

- The default workspace is `%LOCALAPPDATA%\JarvisDesk\Files`. An approved path starts with Workspace, Documents, Downloads or Desktop. Use forward slashes or backslashes. Other locations, hidden items, links, hard-linked files, common credential filenames and unrecognized extensions are blocked. Some OneDrive folders are reparse points. Use a normal local copy in Workspace instead.
- File creation uses exclusive writes. Transfers are preflighted and verified with SHA-256. An interrupted copy can leave a partial new file. Examine it manually before retrying. A cross-volume move can fail. Use a copy to a fresh name and inspect it. No permanent deletion or overwrite tool is available.
- Organization covers up to 50 recognized top-level files at a time in Downloads. The preview shows every move. It stops on name collisions. Undo covers the most recent group of moves or renames in this session. A new move group replaces the previous undo list. Undo does not reverse copies, creations, application changes, existing folder structures or network traffic.
- Reading supports text PDFs, DOCX, XLSX and UTF-8 TXT, CSV and MD. No password-protected or macro-enabled documents. File size limit is 15 MiB for reading. Extraction is bounded at 32,000 characters, 40 PDF pages or 8 worksheets with up to 1,000 rows and 40 columns per sheet. The chat preview shows 7,000 characters. Model Q&A uses the first 11,000. Extraction can omit tables, images, formulas without cached values, headers and layout. Conversion preserves text or table values, not the original formatting. Spreadsheet strings that could run as formulas are escaped.
- Windows controls use named app processes, Windows messages and UI Automation. JARVIS never types into an arbitrary foreground window. Dictation targets one blank Notepad editor. In addition to Calculator and Notepad there is reviewed cross-app input for selected accessible fields and buttons. Accessibility names and window classes can change with Windows updates. Controls in a higher-privilege app may be inaccessible. Do not run JARVIS as administrator as a workaround.
- A review expires after two minutes. Say or type “stop” to cancel. For a Whisper messaging request you can also repeat the one-time phrase shown on screen. See MESSAGING.txt. Commands execute one at a time with up to eight steps. Model proposals are checked against the registry. Document and website content is never interpreted as new commands. Task execution stops if a step cannot be verified.
- There is no function for unrestricted scripts, downloads and execution, purchasing, deleting files or replacing existing files. Setup scripts run separately when initiated by you. Research extracts introductions from English Wikipedia with links. A browser search opens Google. A website summary reads a public static HTTPS page without redirects, login or JavaScript. Browser handoff does not guarantee that a webpage loaded.
- **Activity** shows the latest 50 of 600 metadata events stored with preferences in `%LOCALAPPDATA%\JarvisDesk\state.sqlite`. Routine definitions are plaintext preferences. The event log omits command bodies and personal paths. New chat clears the in-memory conversation and last-file reference. It leaves the journal and current move undo list intact. Screenshots save all visible displays as PNG files. Hide personal content before approving. Credential detection is best effort and cannot identify every private value.
- To uninstall, disable sign-in start in Settings, choose Stop and Quit JARVIS, then remove any old Start menu shortcut and extracted folder yourself. Back up your created files before removing the app data folder. Ollama models, the Python runtime, external OCR and API credentials are managed separately.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Python unavailable | Install the 64-bit 3.12 runtime with launcher, reopen Command Prompt and retry Setup. |
| Package or import error | Run Check-Windows, verify internet for setup and check the Visual C++ x64 runtime. Project dependency ranges are not a full lockfile. |
| Empty window | Check the WebView2 Evergreen runtime, use Check-Windows.cmd, then try launching app.py with the project interpreter in Command Prompt. Avoid opening dashboard.html directly. |
| No voice trigger | Run Setup-Voice, check the default mic and Windows permissions. Try English and lower the Settings threshold slightly. |
| Model refused or timeout | Start Ollama, check `ollama list`, match model names in Settings and try a smaller model. If you get a 404, choose an installed name under Settings or run Setup-Local-AI.cmd after quitting JARVIS. Built-in commands work without a model. |
| OCR unavailable | Use a trusted [Tesseract Windows installation](https://tesseract-ocr.github.io/tessdoc/Installation.html) at `C:\Program Files\Tesseract-OCR\tesseract.exe` with English data. |
| App missing | Only standard install locations are registered. Edit Study mode to list installed apps. |
| UI action unverified | Inspect the target before retrying. Use one visible window, a blank Notepad tab and English control labels. |
| Duplicate or refused file | Choose a new name. Use a local file without links, or open Workspace and inspect the parent folder. |

## Implementation choices

Python 3.12 provides Windows package support, a built-in SQLite database, isolated worker processes and standard HTTPS clients. [pywebview](https://pywebview.flowrl.com/guide/web_engine) keeps the interface in a desktop window with local code. [Microsoft UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-controlpatternsoverview) through pywinauto and pywin32 provides named controls and state read-back. Pycaw and screen-brightness-control expose device-level read-back. [faster-whisper](https://github.com/SYSTRAN/faster-whisper) runs local multilingual transcription with CPU quantization. SAPI uses installed voices. Pillow handles display captures and image limits. pypdf, python-docx and openpyxl read structured files without needing Office to be installed. Ollama and OpenAI each have a restricted client. There is no unrestricted shell tool.
