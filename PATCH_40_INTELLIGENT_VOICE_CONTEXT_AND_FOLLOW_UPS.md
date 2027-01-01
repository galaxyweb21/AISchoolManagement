# Patch 40 – Intelligent Voice Assistant Context and Conversational Follow-Ups

## Changes
- Added tab-scoped context for the last searched entity category and list pathname.
- Added follow-up commands such as “find another student”, “find another”, and “search for someone else”; the assistant asks for a new name instead of silently reusing a previous name.
- While still on the same entity list, a name-only follow-up is interpreted as a new search for the remembered entity category.
- Added “go back to previous result” / “previous result”, which uses same-origin browser history only and never opens or selects a record.
- Updated contextual help and bumped voice asset versions to 2.1.

## Privacy and safety
- Context stores only entity category and pathname in tab-scoped sessionStorage. It does not store searched names, selected row contents, student identifiers, or record details.
- Context is accepted only when the current pathname and page title still identify the same entity list. Stale or mismatched context is cleared/ignored.
- Selected-record reading remains a live read of exactly one explicitly selected visible row and is not cached.
- Existing account-visible navigation, list search controls, form behavior, and Django permissions remain authoritative.
- No backend, database, model, migration, or URL changes.

## Validation
- JavaScript syntax check with Node.js.
- Static assertions for new command handlers, context storage restrictions, and asset version references.
- ZIP integrity check.
- Browser, microphone, speech synthesis, Django runtime, and end-to-end permission tests require the deployment environment and were not performed here.
