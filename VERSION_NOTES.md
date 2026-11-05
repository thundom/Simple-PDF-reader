# Version 0.11.4

Reopen all previous files on startup restores the last workspace, including document order, each reading position and the active document or Home tab. Closed documents are excluded. Missing or unreadable files are skipped, and encrypted PDFs request their password normally without persisting it. An explicitly opened file is activated after restoration.

Older profiles without an open-tab snapshot seed the first restoration from available Recent files. Subsequent exits save the exact open-tab set. The Restore reading position preference remains independently respected.

Recent files now keep one entry per normalized local path across edits and saves. Identical PDFs at different paths keep independent history. Older repeated path records are merged using the newest reading progress.

The larger top-left toolbar control and optional, configurable idle hiding introduced in version 0.11.3 are preserved.
