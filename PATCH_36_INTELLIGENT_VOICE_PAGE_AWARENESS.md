# Patch 36 – Intelligent Voice Actions and Page Awareness

## Included
- Added “where am I?” / “current page” commands using the current page heading and title.
- Added a read-only page summary command that reads a small amount of visible heading and introductory text. It intentionally excludes tables, forms, dialogs, and record-level content.
- Added a safe clarification response for ambiguous requests to show a student's details; the assistant does not guess or automatically select a student record.
- Added command-help examples for page awareness.
- Preserved existing navigation restrictions and existing search/filter behavior.

## Safety and scope
- No destructive or sensitive workflow is initiated by this patch.
- Student selection remains a deliberate user action in the page UI.
- Page summaries are limited to visible introductory content and are not a substitute for reviewing the underlying record.
- No database, model, migration, URL, or permission changes.

## Validation
JavaScript syntax and archive integrity should be checked after packaging. Full Django/browser/microphone interaction testing requires the target deployment environment.
