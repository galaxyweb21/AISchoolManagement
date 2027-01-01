# Patch 35 – Context-Aware Voice Commands and Safer Navigation

## Changes
- Navigation candidates now exclude hidden links and links inside hidden/aria-hidden regions.
- Pagination now searches pagination/navigation regions first and accepts exact, enabled labels only.
- Pagination refuses to click when more than one candidate matches.
- Search fields exclude disabled, readonly, and hidden controls.
- Search commands on non-GET forms populate the field and ask the user to press the page Search button rather than submitting an unknown action.
- Added mobile responsive command-example layout and visible keyboard focus indicators.
- Bumped voice assistant static assets to version 1.6.

## Safety
- No voice command is added for deleting, approving, paying, submitting, or otherwise performing sensitive record mutations.
- Pagination only activates one uniquely matched, visible, enabled control.
- Existing same-origin/account-rendered navigation boundary remains in place.
- No database, URL, model, or permission changes.

## Validation
- JavaScript syntax and ZIP integrity checks are performed during packaging.
- Full Django runtime and real browser microphone/navigation tests require the project's configured environment.
