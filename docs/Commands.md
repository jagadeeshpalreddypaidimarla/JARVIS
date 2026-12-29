# Command guide

Use these as typed requests, or add “Hey Jarvis” when the microphone is listening. English examples work with the local grammar. Other phrasing and other languages can use a configured model.

## Hands-free controls

Try **Hey Jarvis, hi**, **Hey Jarvis, hide dashboard**, **Hey Jarvis, show dashboard** and **Hey Jarvis, stop**. These commands work without Ollama. Stop mutes the microphone. Resume manually from the dashboard or tray.

## Your first five commands

1. **Create a folder named Projects**
2. **Create a document named Projects/Notes.docx with Today I learned how a kernel manages memory.**
3. **Read it**
4. **Convert it to txt**
5. **Open Workspace**

The first command creates a folder under the app's local workspace. Each new file requires a fresh name. For a repeat test use different names. To create or read elsewhere, prefix the path with Desktop/, Downloads/ or Documents/.

## App controls

| Request | Behavior |
| --- | --- |
| Open VS Code | Checks for a visible window. Launches the registered app if needed. |
| Open Chrome and search for artificial intelligence | Opens a Google search using Chrome and looks for an address-bar match. |
| Open https://www.python.org/ | Uses the default browser. HTTPS only. |
| Open Downloads | Opens the folder in Explorer and checks the displayed path. |
| Open Documents/classes.pdf | Opens a trusted local PDF with Edge. Verify the document if the tab title differs. |
| Minimize Notepad | Works with a single matching window. Maximize and Restore are supported too. |
| Close Calculator | Requests normal window closing. Never force-kills a process. |
| List windows | Shows visible window titles locally. |
| Open Notepad and write My lecture starts at ten. | Inserts literal text into an empty editor and checks the result. Does not save. |
| Inspect Calculator | Reads accessible control names. |
| Press Seven in Calculator | Uses an exact English UI Automation name and checks for a display change. |
| Press File in Notepad | Attempts to expand the named menu on a compatible Notepad version. |
| Set volume to 35 percent | Reads the output level back. Mute state is separate. |
| Set brightness to 50 percent | Targets display 0. Brightness range is 10–100. |
| Take a screenshot | Hides JARVIS, captures all displays, returns and saves a new PNG. |
| Read my screen | Runs local English OCR using Tesseract. |
| OCR Desktop/slide.png | Reads a saved image. |
| Describe my screen | Uses the installed local vision model. |
| Describe image Desktop/slide.png | Describes a saved image with the same model. |

Registered apps include Notepad, Calculator, Chrome, Edge, Brave, Firefox, VS Code, Paint, Explorer, Word, Excel and PowerPoint when installed in recognized locations. UI Automation activation covers Calculator number names and selected common arithmetic labels plus Notepad File, Edit and View. It never clicks unknown controls by coordinates. Browser verification may fail if a title or URL changes, the address bar is hidden, a website redirects or the browser uses localized labels.

## Files and research

| Request | Behavior |
| --- | --- |
| Find my latest PDF document | Searches accessible roots by last modified time. |
| Find notes in Documents | Looks for a filename fragment and shows up to 12 recent matches. |
| Read Downloads/Lecture.pdf | Shows a local preview. |
| Summarize it | Extracts key sentences from the last matching document. |
| Ask it: What are the important exam topics? | Uses local AI with a document excerpt. |
| Create a file named Week1.txt with Start with DAA | Writes a new UTF-8 file. |
| Create a spreadsheet named Marks.xlsx with Subject,Score | Creates a styled spreadsheet. Use Shift + Enter to add CSV rows. |
| Copy Week1.txt to Desktop | Verifies the new file and keeps the original. |
| Rename Week1.txt to Topics.txt | Uses a new name in the same folder with the same extension. |
| Move Topics.txt to Projects | Requires an existing Projects folder. |
| Undo last move | Previews the most recent move group in the current session. |
| Convert Marks.xlsx to csv | Flattens a single worksheet into a new file. |
| Convert Downloads/Lecture.pdf to docx | Converts the extracted text, without the source layout. |
| Organize my downloads folder | Previews up to 50 moves into Documents, Pictures, Audio and Video subfolders. No executables. |
| Research operating systems | Gets English Wikipedia extracts and page links. |
| Summarize https://www.python.org/ | Extracts key sentences from static HTML. |
| Create a professional report about AI | Generates a new DOCX draft with the configured AI model. |

For a report with source extracts, first use **Research artificial intelligence**, then **Create a professional report about artificial intelligence**. Use the same topic text. This combination requires local Ollama. The research source is Wikipedia, not a comprehensive literature review.

## Workflows and follow-ups

- **Find my latest PDF then summarize it** runs two steps. “It” refers to the most recent file, including the first match of a search.
- **Open Notepad then open Calculator** opens apps in order. Unverified actions stop the sequence. Literal text after a dictation request is kept together.
- **Start study mode** launches the app list in Settings. The initial list is VS Code, Notepad and Calculator. You can include Brave.
- **Run my routine** executes up to eight lines from Settings. Use one local command per line. Allowed categories are launch, time, find, latest, open file or folder, volume, brightness, list windows and inspect. Routines are stored as plain text in your preferences. Leave confidential text out.
- **Check last task** reports the status of the last action sequence in this session. A verified AI or web result means the response or file was obtained. It does not establish truth.
- **Help** lists commands. **Emergency stop** interrupts speech, mutes listening and cancels remaining steps. **New chat** resets conversation context.

## Additional commands in version 3

Click Talk once while listening and say one command without the wake word.
Each command below must be requested separately. Review the proposed action before approving it. The model cannot add these commands to a plan.

| Command | What to expect |
| --- | --- |
| Read visible text | Shows partial Windows accessibility labels locally. Minimize sensitive windows first. Some covered content may be included and some visible content may be missing. |
| Open store app Photos | Requests one packaged app by exact Start menu name. A matching title is only an indication. |
| Point to Seven in Calculator | Moves the pointer to a uniquely named visible button without clicking. |
| New tab in Brave | Uses one open browser window. Next tab, previous tab, find, zoom in, zoom out and reset zoom also work with supported browsers. Check the result yourself if no title change can be observed. |
| Install VLC | Requires Automatic mode, internet, app and web permissions and WinGet. Check the package ID and publisher. Windows may ask for approval. Other choices include 7-Zip, Notepad++, VS Code, Brave, Firefox, Chrome and Python 3.12. |
| Draft WhatsApp to +COUNTRYCODEPHONENUMBER: I will be there soon. | Replace the placeholder with digits including country code. After approval, opens a wa.me link. Verify the chat and press Send yourself. The URL contains the message and number. Never use this for secrets. |
| Send WhatsApp to +COUNTRYCODEPHONENUMBER saying Hello | A configured Business session submits after approval. Otherwise, approval only opens a personal draft. See MESSAGING.txt. No delivery guarantee or automatic retry. |

For your personal WhatsApp account use Draft. Type numbers for accuracy. Only message people who want to hear from you. Cancel if any digit or word is wrong. The app has no payment, unrestricted input, or arbitrary executable command.

### Optional Business setup

1. Use the [Meta WhatsApp Business Cloud API](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/) and configure an authorized business sender and test recipient. Check current messaging rules, conversation eligibility and charges. This implementation only sends plain text using Graph v27.0.
2. Quit JARVIS. For a private test open a new Command Prompt in the extracted folder. Set JARVIS_WA_PHONE_ID to your sender's numeric phone number ID and JARVIS_WA_TOKEN to the authorized access token in the process environment before launching Start.cmd. Use a trusted local secret manager to supply these values. Do not paste secrets into the chat, documents or shared scripts. Environment values are available to processes that inherit them. Automatic Windows sign-in does not inherit a temporary prompt's environment.
3. Start with your own authorized test recipient. Inspect the approval and cancel first. Approve only when ready for a real send. If status is unknown check the business account before retrying. Stop cannot recall a submitted request.
