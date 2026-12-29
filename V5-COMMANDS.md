# JARVIS 5 command guide

Try the exact phrases first. Type them or say “Hey Jarvis” before the command. For punctuation, project paths, email addresses and date formats, typing is more reliable. One workflow runs at a time. The dashboard may open for a decision. Check the result yourself when marked unverified.

## Laptop

| Say or type | What happens |
|---|---|
| Background status | Reports microphone, tray and sign-in settings |
| Check my laptop performance | Short CPU, RAM, processes, home drive free space, battery and network sample |
| Why is my laptop running slowly | Shows the sample with threshold-based suggestions |
| Check hardware health | Asks Windows for physical drive status, estimated battery capacity, boot information, installed fixes and available CPU sensors. Hardware providers vary. |
| Start monitoring | Checks memory at 90%, disk at 95% and unplugged battery at 15% once a minute, with ten minutes between repeated alerts |
| Stop monitoring | Ends laptop checks |
| Open my Downloads folder and find the latest PDF | Opens the folder and checks supported files there |
| Take a screenshot and explain what is on my screen | Saves the image and analyzes it with a local vision model |
| Explain this error | Uses a temporary image of all displays with the local vision model. Hide private data before approval. |
| Close unnecessary applications | Shows windows for you to review. Use Close Calculator or another supported name individually. |
| Restart my computer after saving my work | Shows a save checklist. Save your files and restart manually. |

Settings shows active laptop alerts, web watch and preview server. Monitoring lasts for this session. Stop ends these services. A hardware sample cannot diagnose all slowdowns. Windows errors, updates, battery and temperature information are not continuously monitored.

## Tasks and memory

- Add task Revise operating systems
- Remind me in fifteen minutes to take a break
- My tasks
- Complete task 1
- Remember I prefer afternoon study sessions
- Show my memories
- Forget memory 3
- Plan my day
- Schedule 2027-01-15 16:30 Project discussion

Use the numbers actually displayed. Entries are plain text under %LOCALAPPDATA%\JarvisDesk in state.sqlite. Clear chat does not erase them. Do not store secrets. Reminders are checked while the microphone session is enabled and file reading is permitted. Overdue entries can appear the next time it runs. Check the inbox of dashboard messages if Windows hides notifications. Day planning uses open tasks and preferences with local AI. Calendar files are one-hour local-time .ics drafts. Say Open Workspace to find a draft and import it yourself. No meeting is booked or invitation sent.

## Files, study and office

| Command | Result |
|---|---|
| Find duplicates in Downloads | SHA-256 comparison of same-sized files. No deletions |
| Back up Documents/Notes | Selected file copies under a new Workspace folder. This is a local copy, not disaster recovery |
| Organize my notes from Documents | Copies readable documents by unit, module or chapter in the filename. Other documents go to Unsorted |
| Analyze Documents/Marks.xlsx | Numeric column totals, means and ranges for a limited sample. Check cached formulas |
| Create a presentation about computer networks | Uses an AI model and optional PowerPoint support to draft slides. Check the content |
| Read Documents/Lecture.pptx | Reads ordinary slide text with optional PowerPoint support |
| Summarize my inbox | Uses Gmail and a local model for up to five unread inbox snippets |
| Draft a reply to the latest unread email | Uses the first returned snippet. Check the full email before sending |

Folder scans use supported formats only, up to 4,000 entries and four nested levels, 50 child folders per level per directory and 50 MiB per file. Copies stop at 60 files or 150 MiB. Scans can skip unavailable and unrecognized items. Hash comparison is capped at 512 MiB of candidate data. Review the file list. A stopped workflow may leave partial new files. No existing files are replaced.

## Projects

1. Say **Build an AI website named PersonalAI**. Creates new frontend, instructions and plan in Workspace. The Python runtime is part of JARVIS. The built-in test checks verified template files, an HTTP page response and rejection of a request with no Origin.
2. Say **Start server for PersonalAI**. A private loopback URL opens. Keep JARVIS and Ollama running. Ask a study question, then check the answer. The address changes each run. The server accepts the original verified template only. Stop before changing models.
3. Say **Stop server** to end the preview. **Test project PersonalAI** repeats the template checks.
4. Say **Open VS Code and start my PersonalAI project** to open its folder without running scripts. Also try **Open project Documents/Projects/Example in VS Code**.
5. With internet, local Ollama and a fresh project name, try **Prepare hackathon project LearnAI about computer networks**. It retrieves Wikipedia extracts, drafts a brief, saves sources, creates the same study-site prototype and runs its checks. Check BRIEF.txt against SOURCES.txt. Other hackathon designs require additional development.

More examples

- Inspect project Documents/Projects/MyApp
- Check syntax Documents/Projects/MyApp/main.py
- Review code Documents/Projects/MyApp/main.py
- Write C++ code for quick sort
- Write React code for a study timer
- Inspect GitHub python/cpython

Source drafts are plain TXT files. Review uses up to 10,000 characters locally. Inventory and Python syntax checks never run source code. The preview does not run arbitrary repositories, package scripts or generated code. GitHub support here is limited to public metadata. There is no generic repository mutation or automatic debugging loop.

## Internet

- Open Chrome and search for the latest AI technologies
- Compare Microsoft and Apple and prepare a report
- Watch https://www.example.com/ for changes
- Stop watching
- Download PDF https://example.com/replace-with-a-real-file.pdf

Comparison reports use English Wikipedia introductions and local Ollama. They cannot establish current prices or latest news. A watch compares extracted text of one static public HTTPS page every 15 minutes. Redirects and private addresses are rejected. PDF downloads require application/pdf, a PDF header and end marker, up to 1.8 MB. Content checks do not guarantee safety. Downloads stay unopened. Only use trusted sources. Dynamic and authenticated sites may require a dedicated integration.
