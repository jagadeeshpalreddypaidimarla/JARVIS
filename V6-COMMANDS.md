# JARVIS 6 • first session

Open FIRST-STEPS.txt for installation or upgrade. V5-COMMANDS.md covers earlier features. Use a normal Windows account. Test with harmless content. Start with text, then repeat by voice. For exact names, paths, labels and punctuation, use the keyboard.

## Make it answer while working

1. Open Start.cmd in the installed folder. In Settings choose the physical microphone, English and speech output. Save changes. For an additional wake phrase, enter Atlas in Extra wake name and save. Wait for Listening.
2. Click Test mic. During the five seconds say “Open Calculator”. Check the transcript. This test takes no action. If silent, unmute your laptop mic. In Windows Settings → System → Sound → Input select the right device and check its input meter. Under Privacy & security → Microphone allow microphone and desktop app access. Pick that device in JARVIS. Try a lower threshold in a quiet room.
3. Click Talk once and say “Open Calculator”. Close it, then say “Hey Jarvis, open Calculator”. If you set the extra name try “Hey Atlas, what time is it?” The alias works on recognized text, so it can still be misheard. For any message challenge use the exact on-screen phrase with Hey Jarvis.
4. Enable sign-in start in Settings. Click Hide to tray. While working in Brave say “Jarvis”, wait for the response, then ask “What time is it?” Spoken replies need an installed voice. Ctrl + Alt + Space opens Talk once when registered. If tray setup fails, minimize the window.
5. Say “Hey Jarvis, stop” or use Ctrl + Alt + J if registered. Stop mutes the microphone and ends session watches and timers. Resume manually. Quit JARVIS exits the app. Keep the laptop awake, signed in and unlocked. Stop before leaving. Speech does not authenticate the speaker.
6. If a worker exits, quit from the tray. Run Check-Windows.cmd. If the voice model is missing, run Setup-Voice.cmd and Start.cmd. Setup-Accuracy.cmd selects a larger, slower speech model. For simple commands no chat model is needed. The app has no guaranteed response time.

## Operations

Click Operations → Self check. This checks the local database and reports unfinished runs. It does not test the microphone. Enable live graphs in Settings to see CPU, RAM, home drive use, battery and network activity. Up to 80 samples at about three-second intervals stay in memory. The activity panel shows routing events. A model response is evidence of receipt only. Check its accuracy yourself.

In Operations enter Focus as the workflow name. Enter these two lines.

    What time is it
    My tasks

Click Save and review. Return to Operations → Test saved. Check the steps. Return to Operations → Run saved and approve. Use Activity to review the outcome. The text equivalents are below.

- Save workflow Focus: What time is it then My tasks
- Design workflow Study for opening Calculator and checking my tasks
- List workflows
- Test workflow Focus
- Run workflow Focus
- Schedule workflow Focus every 30 minutes
- Stop schedule
- Resume workflow Focus
- Workflow analytics

Design requires local AI and a second review before saving. Test checks permissions and syntax only. Up to eight actions, ten versions per name, one current checkpoint per name. Use built-in app launches, file searches, performance, window lists, selected file tools or hardware checks. Timers allow only built-in app launches, clock, performance, background status, task list or latest-file checks. One timer per session, 5–1440 minutes. Changing settings, resaving that name, a failed scheduled run, Stop or exit cancels it. A busy assistant can delay it. A fresh run replaces its prior checkpoint. Resume uses the original version if retained. Inspect any possibly completed action first. An uncertain higher-risk step blocks resume. There is no general undo for external actions.

## Local AI, coding and learning

Install and start Ollama, quit JARVIS and run Setup-Local-AI.cmd if necessary. Reopen Start.cmd. Settings shows the model name. Choose an installed model. The optional coding model is used for selected coding roles. Team review uses several sequential calls and may be slow. A single specialist uses one call.

| Type or say | Expected behavior |
|---|---|
| List agents | View available advisory roles |
| Create agent Tutor: Explain operating systems in simple English | Save or replace a custom local role |
| Consult Tutor about memory paging | Get local AI advice |
| Ask architect about a college timetable app | Ask a built-in specialist |
| Project note PersonalAI: Finish login screens first | Save or replace one note for this project |
| Find project notes PersonalAI | Look up the saved context |
| Team review PersonalAI | Get research, developer, security and QA suggestions plus a synthesis with matching notes |
| Plan project Documents/PersonalAI | Scan a real folder, replace its sample baseline, then request an architecture and test plan when local AI is enabled |
| Search project Documents/PersonalAI for TODO | Find matching source lines |
| Check integrity Documents/PersonalAI | Compare sampled file hashes with the baseline |
| Secure backup Documents/PersonalAI | Review specific files and create a Windows user-protected snapshot |
| Restore snapshot SourceSnapshot-EXAMPLE.jbackup | Replace the example name with the saved filename. Recover into a fresh folder under Workspace |
| Index folder Documents/Notes | Review eligible files and save local excerpts |
| Search knowledge scheduling | Retrieve ranked excerpts without a model |
| Knowledge map | See proposed links by word overlap |
| Ask my documents how does scheduling work | Get a local answer with excerpts. Citation numbers are range-checked only |
| Make flashcards about scheduling | Generate study cards from matching excerpts |
| Quiz me | Show a due question |
| Reveal answer | Check the answer and source |
| Card correct | Increase the review interval |
| Card again | Revisit in ten minutes |
| Clear knowledge index | Confirm removal of active excerpts and cards. This does not securely erase disk history |

Bare paths refer to Workspace. Say Open Workspace to find it. The source scan samples at most 140 small files and stops after roughly 45,000 lines, with depth and entry limits. It skips hidden, sensitive and unsupported names. Review Python parse errors and unfinished markers manually. No arbitrary code is run. Secure backup covers up to 100 selected source files under 200 KB each and 8 MB total. It uses Windows DPAPI and generally needs the same user profile. Do not rely on it as your only backup. Keep a separate verified backup off the laptop.

Indexing samples up to 35 local documents per request and stores up to 12,000 characters each. Searches and lists consider the latest 200 entries of each kind. Changed size, identity or modification time invalidates excerpts for search. Reindex when files change. Existing flashcards do not update automatically. Notes, cards, recipes and extracts persist as plain text in %LOCALAPPDATA%\JarvisDesk\state.sqlite. New chat does not remove them. Do not index private or confidential data.

## Windows and screen

- List installed apps, then Open app Spotify or Open WhatsApp app. Use Add-App.cmd to register an eligible missing program. Opening an app does not grant full control over its contents.
- Scan window Brave, then use a field or supported button number. Confirm the target. See DESKTOP-APPS.txt. Use Explain this error for a local vision estimate.
- Save layout Study: Notepad, Calculator and later Restore layout Study. Open one ordinary, unmaximized window per app first. Use the same monitor configuration. Matching limits apply.
- Screen baseline, Compare screen, Forget screen. The first captures all displays in memory. The second reports the percentage of pixels above a difference threshold. Close sensitive windows first.
- Watch popups, List windows, Stop watching popups. Alerts indicate a new visible window, including ordinary windows. Short pop-ups can be missed.
- Watch downloads, Sort new PDF, Stop watching downloads. Only one pending filename is tracked. If several arrive together review Downloads yourself. Sorting proposes a subject prefix from keywords and moves the file into Workspace after review. No overwrites. Try Undo last move if needed.
- System map shows a sample of parent and child processes with memory use. Try Check GPU, Check services, Check drivers, Check startup, Check printers, Check network, Check devices, Check Bluetooth, Check errors or Check sensors. These are read-only Windows samples. Inventory changes compare row hashes. A changed row does not imply malware. Sensor readings require a compatible provider. Check errors uses recent Windows event batches.

## Accounts, reports and research

- Daily briefing combines local open tasks and system performance. My tasks and Plan my day use the earlier task list.
- Check Google Calendar uses a separate read-only connection. Follow GOOGLE-SETUP.txt and choose calendar in Connect-Google.cmd. The primary calendar view covers up to 50 events over seven days. Only timed busy overlaps are flagged. Check all-day, declined and multi-day events yourself.
- WhatsApp app Manoj saying Hello opens a desktop draft for a contact saved in Contacts.cmd. You press Send. Read MESSAGING.txt for the separate Business API route. Email Manoj saying Hello needs a Gmail connection and approval. Verify Sent before repeating.
- Transcribe recording Documents/lecture.wav uses the downloaded Whisper model on a file under 100 MB and one hour. Obtain permission from all participants first. It saves timestamped text locally. Meeting summary Transcript-EXAMPLE.txt takes a real filename and uses up to 9,000 characters for local AI notes and a draft. No meeting audio is captured automatically.
- Analyze expenses Documents/expenses.csv expects UTF-8 with the header date,category,amount and rows like 2026-12-14,Books,250.00 in a single currency. No bank connection or transaction support.
- Find papers on CPU scheduling queries Crossref metadata. Check full papers and their relevance yourself.
- GitHub activity python/cpython samples public issues, pull requests and workflow runs. No repository writes.
- Research spreadsheet Python, Java, C++ creates an Excel file with English Wikipedia excerpts and links for two to five topics. Review the matched subjects. All internet requests require connectivity, permission and service availability.
