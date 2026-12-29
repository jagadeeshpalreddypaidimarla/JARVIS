# What was tested

## Completed in the development environment

The portable suite passed **209 tests** on Python 3.12 under Linux. See test-results.txt in this directory. All use throwaway profiles. The command is **python -m unittest discover -s tests -v**. On Windows, use the interpreter inside .venv. Install-and-Start.cmd runs this automatically. A symlink test may be skipped without Windows symlink privileges and local OCR may be skipped when Tesseract is not on PATH.

| Area | Evidence |
| --- | --- |
| Planning and permissions | English command parsing, wake gate, silence segmentation, custom routine validation, limits, unsupported tool rejection, expired approvals, cancellation, emergency stop, whole-plan rejection and checks for files changed during approval. |
| Files | Actual exclusive file creation, scanning, collision protection, checksums, move, copy, rename, organizer, undo, document conversion, SQLite persistence and metadata privacy in temporary folders. |
| Documents | Actual PDF stream and blank-page fixture, DOCX, TXT, Markdown, CSV and XLSX extraction, document generation, tabular conversions, spreadsheet formula escaping and malformed PDF rejection. |
| OCR | Real Tesseract 5.5.0 recognized the expected word in a synthetic image. |
| Models and web | Simulated provider responses checked request construction, cloud permission, fallback, answer handling, local file privacy, offline restrictions, URL checks, Wikipedia parsing, timeout and retry logic. No live model call was made. |
| Windows adapters | Simulated Win32, browser, display and audio responses checked status transitions, refusing ambiguous targets and verification failures. No installed Windows apps were launched. |
| Background operation | Real local subprocess with simulated speech, stop and retry cancellation, restart preferences, tray lifecycle with a simulated window, sign-in toggle with simulated Windows calls, model inventory and HTTP 404 handling. |
| Dashboard | Node executed the actual JavaScript against a simulated DOM connected to the Python bridge through standard input and output. Settings, confirmation, rejection, file creation, journal display, escaping, clearing and Escape passed. A real canvas implementation drew the assistant animation. |

**The Chromium layout test did not run.** The development system had no usable Chromium binary or desktop display. No Windows session, physical microphone, compatible speakers, user model files, cloud key or native UI Automation provider was available here. The app has not been installed or exercised end-to-end on a Windows machine. Dependency resolution on Windows and exact rendering remain unverified.

Tests for version 3 simulate the input gate, window restore, shortcut ownership checks, an installer approval and both WhatsApp paths. No real installer or message was submitted. No speed or accuracy measurements on a Windows laptop are available.

## Verify on a Windows 11 laptop

1. Close the earlier app. Run Install-and-Start.cmd and Check-Windows.cmd. Inspect any CHECK messages for features you plan to use. Start the app. Confirm its window fits and Settings, Assistant and Activity switch normally. With setup consent the mic should show Listening. Type hi with Ollama closed. Hide to tray and try Hey Jarvis, show dashboard. Stop, quit and reopen to verify that the mic stays off. Choose Resume listening. Verify startup at your next Windows sign-in if enabled.
2. Create a folder named Projects. Create a TXT file inside it. Cancel once and confirm no output. Repeat, approve, then say or type Read it. Confirm that a second attempt with the same name is refused.
3. Enable Review every action. Request a new folder. While the review is displayed, press Esc and confirm it was not created. Check Ctrl + Alt + J from another app only if the footer shows that shortcut.
4. Use Open Calculator, Inspect Calculator and a visible supported English button label such as Press Seven in Calculator. Confirm the display changes. Try Minimize, Restore and Close with one matching window. Never test closing a window containing unsaved work.
5. Open a blank Notepad tab and test Open Notepad and write Hello JARVIS. Confirm the text matches. Repeat with nonempty text and confirm refusal. Test a browser URL and compare the address bar with JARVIS’s assessment.
6. If needed repair the voice model with Setup-Voice.cmd. Choose your default input and an installed voice. Test the wake phrase, a separate command, noise threshold, hands-free follow-up and spoken stop. Check for self-triggering. Use headphones if necessary. Test alternate languages separately.
7. Install and start local Ollama. Select Offline only. Disconnect Wi-Fi, ask a factual question and a follow-up, and make a DOCX draft. Confirm file Q&A works with a short test document and that a web action is rejected.
8. Hide sensitive content. Test Take a screenshot and open the result manually. If installed, try local OCR and Describe my screen. Compare their output against visible windows. Test volume or brightness only if you want them changed. Record the current levels first and restore them afterward.
9. Reconnect and choose Automatic. Check the online indicator after a few seconds. Try Research operating systems. For optional cloud testing, use non-private prompts and inspect the exact outbound review. Decline first, then approve only if you accept API use and cost.
10. To test file moves, create a disposable TXT file in Workspace, create a second folder there, move the file and use Undo last move. For Downloads, cancel the preview if it includes personal files. A prior step is never rolled back automatically.

## Optional developer checks

With Node available and the project virtual environment active, run **node tests/dashboard_logic.js**. It uses Python from PATH and needs no network. The optional @napi-rs/canvas package enables actual pixel drawing. The harness uses a stub canvas if absent.

For a real Chromium check install Playwright separately in a development environment and its Chromium runtime, then run **python tests/dashboard_check.py**. It loads the local dashboard and connects the bridge through Playwright. This still does not replace a Windows WebView2 and device test.

## Version 4 checks

Synthetic audio and mocked speech, application controls, window identity checks, parser restrictions, simulated Gmail and Drive operations, contact resolution and account mismatches were tested. Windows hardware, real Google consent, app registration, installation, WhatsApp, live send and actual user-interface automation remain unverified.

## Messaging checks

The 4.1 tests use dummy contact data and simulated sending. Tests cover number-first requests, a named contact, unknown recipients, the personal draft fallback, expired and incomplete spoken confirmation, and a single Gmail or Business submission. No live sender or real Windows speech was used.

## Desktop app checks

V4.2 adds tests for the command parser, local app matching, user install paths, simulated package launch, desktop draft targeting and protection against stale or ambiguous inputs. No live Windows device was available. Test results exclude real application compatibility and speed.

## V5

Real loopback HTTP tests, SQLite tasks and reminders, simulated voice with a hidden window, file checks, real PPTX and XLSX processing and local performance sampling passed in Linux. The AI and web responses in workflow tests are simulated. No live Windows session, WMI provider, installed applications, real mailbox, microphone or speaker was tested.

## V6

Thirty more tests cover project scanning, review routing, protected-snapshot structure with a simulated cryptographic provider, document indexing, card scheduling, failure stops, timer changes, manual recovery, permissions, the speech alias, web and calendar responses, graphs and layout results. Real SQLite, image differences on synthetic frames, local files, spreadsheet generation and task routing were exercised. Run node tests/dashboard_logic.js for the simulated DOM with Python bridge, including save and test workflow. The installed Chromium launcher lacked the browser executable. The Playwright layout check could not start. Native Windows interactions, real Windows encryption, voice accuracy and speed, online credentials and live accounts remain unverified.

Windows acceptance checks

1. Run Check-Windows.cmd from the installed folder. Start JARVIS. Check V6 and Self check. Test mic with a non-sensitive phrase.
2. Use Talk once and then Hide to tray. Say Hey Jarvis, what time is it. Check that Stop mutes across restart and that Resume restores voice. Test sign-in separately.
3. Use the workflow builder with What time is it and My tasks. Save, Test saved and Run saved. Inspect Activity. Try a timer, cancel and wait past its next due time.
4. Use two harmless text files for indexing and change one before searching. Use a disposable Python project for backup and recovery. Compare every recovered file before trusting this feature.
5. Run the screen comparison with private windows closed. Try a layout with ordinary Notepad and Calculator windows. Check actual positions.
6. Test optional services separately with your own test account. Cancel message approval to check the preview without contacting anyone.
V6.1 adds four simulated Ollama tests for preload, opt-out, idle time and duplicate suppression. No real hardware timing was measured.
V6.2 uses synthetic audio and simulated recognizer responses to check weak signals, background noise, repeated transcripts and the calibration phrase. No physical microphone test was possible.
V6.3 covers name matching, ambiguous input, aliases, mock Windows registry and launch requests from voice transcripts and typed commands. Windows launch, physical voice quality and installed app compatibility require device testing.

V6.4 adds 14 automated Store tests with simulated WinGet, launch and URI responses. Windows, real Store accounts, packages, installation and sign-in were not tested. Check-Store.cmd is an optional interactive search to test WinGet on your PC.
