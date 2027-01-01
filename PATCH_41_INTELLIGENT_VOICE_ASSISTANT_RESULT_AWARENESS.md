# Patch 41 – Intelligent Voice Assistant Result Awareness

## Changes
- Added read-only awareness of visible result rows on the current page.
- Added commands to count visible results: “how many results”, “count results”, and “how many records”.
- Added ordinal result reading: “read first result”, “read second result”, “read third result”, and “read result 2” (also supports fourth and fifth).
- Added name-based visible-result lookup with ambiguity handling: “find result named [name]” or “read result for [name]”.
- Added a bounded “read results” summary that reads at most the first three visible rows and reports the visible total.
- Result summaries use visible table/grid cell text and omit columns whose labels appear sensitive.
- Updated contextual help and bumped voice assistant asset references to version 2.2.

## Safety and privacy
- Result awareness is read-only. It does not click links, open records, select rows, submit forms, or change data.
- It operates only on visible result rows already rendered on the current page.
- It does not save result names, row text, or result identifiers in session storage.
- Ambiguous name matches prompt the user to specify an ordinal result.
- Sensitive-looking columns (including contact, medical, credential, banking, salary, and financial-detail fields) are omitted from summaries.
- Existing Django permissions and page controls remain authoritative.
- No backend, database, model, migration, or URL changes.

## Validation
- JavaScript syntax check with Node.js.
- Static assertions for result-count, ordinal, named-result, privacy-filter, and asset-version changes.
- ZIP integrity check.
- Browser, microphone, speech synthesis, Django runtime, and end-to-end permission tests require the deployment environment and were not performed here.
