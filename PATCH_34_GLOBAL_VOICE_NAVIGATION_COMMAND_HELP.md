# Patch 34 – Global Voice Navigation and Command Help

## What changed
- Kept the existing global voice assistant launcher and browser speech-recognition engine.
- Added a discoverable **Command help and examples** section inside the voice panel.
- Grouped examples into navigation, search/filter, list controls, and page movement/voice.
- Added clickable example chips. Selecting one loads it into the command field; it does not execute until the user presses **Go**.
- Added spoken help aliases: `help`, `voice help`, `commands`, `show commands`, `command help`, `navigation help`, and `help me navigate`.
- Spoken help opens the global voice panel and command guide, announces a short instruction, and preserves the existing typed-command fallback.
- Bumped static asset versions to 1.5 to avoid stale browser caches.

## Safety and compatibility
- Navigation still resolves only against same-origin links rendered in the signed-in user's page; Django's existing role and permission checks remain authoritative.
- Page operations still require visible matching controls on the current page.
- Example chips only populate the command input; they never trigger navigation or data changes automatically.
- No database models, migrations, URLs, or server-side permissions were changed.

## Browser notes
- Speech recognition requires a supported browser and a secure context (HTTPS; localhost is supported).
- Offline recognition depends on browser support and an installed language pack. Typed commands remain available when speech recognition is unavailable.
- English (Ghana) is offered only where the browser supports that locale.
