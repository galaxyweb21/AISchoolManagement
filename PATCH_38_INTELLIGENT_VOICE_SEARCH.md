# Patch 38 – Intelligent Voice Search and Person Identification

## Changes
- Added voice commands to find/search for a student, teacher, staff member, parent, or guardian by name.
- Person searches are restricted to the matching list page. If the user is elsewhere, the assistant guides them to that module rather than searching an unrelated page.
- Searches use an existing visible search field and existing GET form where available. Non-GET forms are populated for user review instead of being submitted automatically.
- The assistant never opens a person record automatically; users choose the intended result and can then use the selected-record reading command.
- Ambiguous search controls trigger clarification rather than guessing.
- Added help examples and bumped voice asset versions to 1.9.

## Safety and compatibility
- No model, migration, database, URL, permission, or backend changes.
- Existing page navigation, page summaries, selected-row reading, and voice controls remain in place.
- Search behavior depends on visible controls rendered by the current page.

## Validation
- JavaScript syntax checked with Node.js.
- ZIP integrity checked after packaging.
- Browser, microphone, and Django runtime tests require the user's deployment environment and were not performed in this build environment.
