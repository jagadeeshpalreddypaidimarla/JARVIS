# JARVIS 7.1 | Command studio

Start with FIRST-STEPS.txt. On an existing installation, quit the tray app and run Update-to-7.1.cmd from the new folder. Select the old installation, confirm, and start from the old folder. For a fresh installation use Install-and-Start.cmd. Keep the extracted folder. Settings, history and other local data remain in your user profile.

## Five-minute Windows check

1. Open Operations → Command studio → choose a command → Edit in chat. Edit placeholders and press Enter. Run new Studio commands individually. Say “Hey Jarvis” first for voice. Type file paths and URLs.
2. Try **Create budget for 20000 and 12500**. Approve the local file creation. Say **Open Workspace**. Open the XLSX and check the chart and month 12 total of INR 90,000. Income and expense are monthly inputs. No bank connection.
3. Run **Create Python API project named DemoAPI**. Check for a passed test and three files. Open project Workspace/DemoAPI in VS Code. Test Python project DemoAPI rechecks unchanged bundled files. For an edited project review it and run your own checks in VS Code. No packages needed for these templates.
4. Open one visible Notepad and one Calculator. Try **Arrange Notepad and Calculator side by side**. The task requests both windows on the first window's monitor. A strict minimum size or app title translation can prevent a match. To recover, move the windows manually.
5. In a non-sensitive Brave window try **Scan window Brave**. Use a number shown with **Highlight control 1** within three minutes. It draws a temporary ring. **Scroll down in Brave** targets the first exposed vertical scroll area. Set scroll speed slow, normal or fast. These require app, screen and control permissions. Only some accessible fields and buttons work. UI changes require a fresh scan. Keep the target visible beside JARVIS.
6. Run **Open microphone privacy settings** if needed. Select the mic under Settings, save and calibrate. Try Talk once and say “Open Calculator.” Then test “Hey Jarvis, check my laptop performance” from the tray. Enable sign-in start and follow-ups only after that works. Ctrl+Alt+J is emergency stop if registered. Use Stop on the dashboard as a fallback. Stopping cancels remaining work and cannot undo completed actions. Closed, sleeping or locked computers cannot provide dependable desktop operation.
7. For local drafts turn on local AI, choose qwen2.5:3b and start Ollama. Test **Create exam notes on hashing**. If slide creation is missing, quit JARVIS, run Setup-Office.cmd in the active installation, then restart. A text model cannot analyze screenshots. The screen explanation feature requires a separate compatible local vision model configured under Settings.

## Command reference

**Student and business drafts** use local Ollama. Review all generated content, sources and figures. Document checks verify file creation. They cannot establish truth. Never include private credentials or confidential customer data.

- Writing style simple English with memory tricks (Studio drafts only, resets at exit)
- Create exam notes on CPU scheduling
- Create assignment on the OS kernel
- Create resume for a second-year engineering student with Java experience
- Create scholarship checklist for engineering
- Create form answers for a volunteer application
- Create seminar on binary search (PowerPoint)
- Create pitch deck for a book exchange (PowerPoint)
- Create event plan for an entrepreneurship club
- Create business plan for a campus repair service
- Create marketing plan for a stationery shop
- Create comparison of two inventory systems
- Create meeting agenda for our prototype launch
- Draft LinkedIn post about my demo
- Draft message for our class group
- Draw flowchart Input then Compute then Output (PNG, 2 to 10 short English labels)
- Analyze survey Downloads/Survey.csv (local Word counts of nonblank responses and frequent repeated values, UTF-8, 30 columns and 10,000 rows max, 2 MB. Remove identifiers first.)
- Number copies of Documents/Notes as Unit (supported top-level files, max 60 and 100 MB. A partial run can leave copies. Originals remain.)
- Compare pages https://example.com and https://example.org (public HTML excerpts with source links and a local AI draft. Use real pages without URL parameters. Login pages and JavaScript content may be unavailable.)

**Development**

- Create Python tasks project named StudentTasks (SQLite) or Create Python calculator project named Maths
- Write code in C++ to reverse an array (AI text draft, also try C, Java, JavaScript or Python)
- Revise code DemoAPI/main.py to add explanatory comments (up to 10 KB UTF-8, diff preview, new TXT copy, Python syntax check only)
- Create debug guide for a Python IndexError
- Create documentation for my project followed by your details
- Build an AI website named PersonalAI and test it (bundled study website). See V5-COMMANDS.md for preview and tests.
- GitHub activity owner/repository (read only). Review changes, dependency installation, Git pushes and deployment yourself.

**Apps, web and communications**

Try Open dark mode settings, Open startup apps settings, Open Windows Update settings, Open Bluetooth settings or Open display settings. Choose changes inside Windows. Try Open Figma web, Open Notion web, Open Canva web, Open Google Sheets web, Open Teams web, Open Discord web, Open Telegram web or Open Outlook web. Web commands open the site. Sign in yourself. Use supported Scan window controls or copy reviewed drafts manually. See GOOGLE-SETUP.txt for Google authorization and MESSAGING.txt for account-specific sending. Personal WhatsApp prepares drafts. No payments.

## Boundaries and VS Code extension points

The dashboard handles voice and typing after a complete request. It does not execute partial speech, allow unrestricted keyboard macros, take over arbitrary apps, or change live plans mid-action. Stop and submit a corrected command. Scroll speed controls the scroll increment only. There is no general model-speed or cursor-speed control. Native design tools, automatic ML pipelines, arbitrary shell execution, general package installation, automatic deployment and universal form completion are outside this build. Review every action in Settings adds review to supported plans. Check old guides for existing workflows.

Open the source folder in VS Code. jarvis/lab.py holds explicit commands, file generators and Windows helpers. jarvis/actions.py routes them before generic AI. jarvis/engine.py enforces direct user selection. jarvis/windows.py runs UI operations in time-limited workers. dashboard.html supplies examples. Add a test in tests/test_lab.py and run the suite from the installation folder with optional Office installed.

    .venv\Scripts\python.exe -m unittest discover -s tests -v

Tests run here used Linux, simulated Windows, model and account responses, real file generation, local SQLite and loopback HTTP. Test Windows features on a non-sensitive sample first. If reporting problems include the command, version and redacted error text. Never share keys, account tokens, your database or a private screenshot.
