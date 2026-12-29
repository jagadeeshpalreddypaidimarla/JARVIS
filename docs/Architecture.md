# JARVIS 4 desktop architecture

The desktop runs as the signed-in Windows user. The UI is a local HTML resource displayed by Edge WebView2 through pywebview. There is no HTTP control server. Only the bridge methods in app.py are callable by the page. There is no remote page in the desktop window. All conversation and model output enters the DOM as text.

1. **Input** comes from the dashboard or an opt-in microphone. A bounded audio queue, silence detector and multilingual faster-whisper model transcribe locally. A wake gate filters utterances. Windows SAPI handles speech in its own thread.
2. **Planning** first uses the deterministic English grammar. Unknown requests can reach Ollama on loopback or, with separate approval, OpenAI. The only permitted model replies are a direct informational answer, a clarification, or a short JSON list of registered actions. A model cannot approve its own actions.
3. **Policy** validates the entire list and checks capabilities. One task can be active. A review carries a single-use random identifier, describes the exact action and expires. Only a dashboard decision releases it. Every model-generated action requires review. Network calls that carry content require review too.
4. **Execution** uses constrained file roots, document adapters, network clients and short-lived Windows workers. The controller checks cancellation at step boundaries and within long operations. It stops on uncertainty. Mutating steps are never blindly replayed.
5. **Evidence** comes from file read-back, hashes, window inspection, control state, captured pixels or HTTP responses. A browser handoff without evidence of navigation is recorded as unverified. No language model controls the status flags.
6. **State** in SQLite contains preferences and a bounded metadata-only activity journal. Conversation, the last file and undo information stay in process memory. Secrets and raw document text do not belong in the journal.

## Trust boundaries

A microphone is not authentication. Keep it off in shared spaces. Treat speech, web pages, documents and model responses as untrusted input. File and web content cannot create a new plan. The local model is a trusted service installed by the owner. The operating system, installed binaries, source directory and user profile must be trustworthy. This application is not a sandbox against other programs running as the same user.

No generic command interpreter, downloaded script runner, credential reader, unrestricted mouse, checkout, permanent deletion or replacement tool is registered. A person must perform these operations outside JARVIS. File moves and application controls have their own confirmation gates. Stop cancels pending work and future steps. It cannot take back network traffic or undo actions already accepted by Windows.

## Background operation

A single session mutex prevents duplicate listeners. Another manual launch signals the original process to reopen its window. A pystray icon owns the visible tray controls. The WebView closes to the tray only when that icon is available. A queue handles show, hide and quit outside the WebView closing callback. The controller reopens the dashboard for approvals, independently of JavaScript background timers.

The listener runs in a separate local process. Audio is segmented and resampled there. Only status, levels and transcripts cross the local pipe. The parent gates transcripts with the current listening generation and wake word. Stop invalidates the generation, cancels retry delays, releases the worker and persists the off state separately from general preferences. The local Ollama inventory check distinguishes internet connectivity, service availability and model installation.

The combined installer and sign-in setting are explicit user actions outside the model tool registry. Sign-in uses a user Startup shortcut. There is no privileged service or forced restart after Stop.

## Version 3

The local grammar routes explicit commands through actions.py. Installation, WhatsApp, packaged apps and additional controls require a single direct request and a fresh approval. Unknown microphone commands first require transcript review. Common app launches use the controller worker directly. Whisper uses a bounded audio backlog, a 390 ms silence target and a separate ten-second manual speech window. These timings exclude model and device latency. Keep awake applies only when the listening backend is active.

## Version 4

The listener can capture a five-second diagnostic sample in memory. surface.py binds reviewed input to a recent window scan. accounts.py handles separately authorized Gmail and Drive operations with account checks. These actions are direct-only and model plans cannot initiate them.

## V5

The desktop process owns tray input, hotkeys, speech and the alert loop independently of dashboard polling. companion.py handles bounded observations and persistent lists. workflows.py dispatches direct-only requests. office.py manages selected documents. studio.py runs a loopback-only template preview, checks files and never runs user-provided source. Generated plans cannot initiate these new workflows.

## V6 operations

The command parser recognizes direct requests before invoking a model. Advanced tools are excluded from model dispatch. The controller serializes jobs, routes reviews and reports adapter evidence. The local team module sends independent requests to the selected Ollama model and requests a synthesis. Responses remain advisory. A proposed workflow is constrained to a small grammar, parsed locally, displayed and saved only on approval. The runtime revalidates each saved plan before reuse.

The hub owns a SQLite table for notes, indexes, versions, cards, hashes and checkpoint state. It shares the journal lock. A session worker polls watches and an approved timer. It submits due work through the controller. Settings changes invalidate timers. Approval and stop signals are processed outside long-running operations. A stopped step can leave external effects. Inspect the target before restarting. The screen baseline and graph samples are transient. The timeline labels indicate routing and checks, not independent verification by a second model.
