# Patch 39 – Conversational Multi-Step Voice Commands

## Changes
- Added recognition of short multi-step requests joined with “then” or “and then”.
- Added a review panel listing each recognized step and requiring an explicit Confirm or Cancel action before execution.
- Limited chained steps to read-only page context, page summary, explicitly selected-record summary, contextual help, and scrolling.
- Limited plans to three steps. Unsupported combinations (including search, navigation, filtering, sorting, form submission, and record changes) receive guidance to issue those commands separately.
- Confirmed speech output is queued so each step can be heard in sequence.
- Added a help example and confirmation-panel styling; bumped voice asset versions to 2.0.

## Safety and compatibility
- No database, model, URL, permission, or backend changes.
- No chained form submissions, searches, navigation, or record mutations.
- A selected-record read still requires exactly one explicitly selected visible row and applies the existing sensitive-column exclusions.
- Existing voice navigation, search, filtering, pagination, and page-awareness commands are preserved.

## Validation
- JavaScript syntax checked with Node.js.
- ZIP integrity checked after packaging.
- Browser, microphone, speech synthesis, and Django runtime tests require the deployment environment and were not performed in this build environment.
