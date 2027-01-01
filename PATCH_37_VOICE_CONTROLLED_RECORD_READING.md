# Patch 37 – Voice-Controlled Record Reading and Smart Follow-Up

## Changes
- Added `read selected record` voice/typed command.
- Reads a summary only when exactly one visible table row is explicitly selected through `aria-selected="true"` or a checked row checkbox.
- Omits columns whose visible header suggests sensitive information (including contact details, dates of birth, medical/diagnosis/allergy fields, financial balances, bank/account details, and salary).
- Does not select a record, navigate to a record, modify data, or invoke bulk actions.
- Added contextual follow-up commands: `what else can I do`, `what can I do here`, `suggest commands`, and `smart help`.
- Updated command help and static asset cache version to 1.8.

## Safety and compatibility
- Existing navigation, search, filters, sorting, pagination, and page-summary behavior are retained.
- Record reading is read-only and requires an explicit single-row selection.
- Sensitive-column filtering is a conservative heuristic based on table header text; it is not a substitute for application-level authorization or a privacy review. Avoid using voice read-out in shared/public environments.
- No database schema, model, URL, permission, or server-side behavior changes.

## Validation
- JavaScript syntax checked with `node --check`.
- Browser, microphone, screen-reader, and Django runtime tests were not run in this environment.
