# Version 0.11.4

Reopen all previous files on startup restores the last workspace, including document order, each reading position and the active document or Home tab. Closed documents are excluded. Missing or unreadable files are skipped, and encrypted PDFs request their password normally without persisting it. An explicitly opened file is activated after restoration.

Older profiles without an open-tab snapshot seed the first restoration from available Recent files. Subsequent exits save the exact open-tab set. The Restore reading position preference remains independently respected.

Recent files now keep one entry per normalized local path across edits and saves. Identical PDFs at different paths keep independent history. Older repeated path records are merged using the newest reading progress.

The larger top-left toolbar control and optional, configurable idle hiding introduced in version 0.11.3 are preserved.

With Auto sync enabled, closing linked books or exiting waits for pending transfers and silently performs smart synchronization, including changes made during an upload. Local edits and bookmarks are saved before closing. A synchronization or save failure keeps the reader open with its status message; signed-out linked books with pending changes also stay open. Unchanged books can close without a connection. Ordinary unsaved local PDFs retain their existing discard confirmation. With Auto sync disabled, the optional close-sync prompt remains available.

Repeated caches of the same cloud-book identity produce one Recent row with the latest reading progress. Removing that Recent row removes its duplicate history records without deleting PDFs. Independent Save As copies remain separate books.

The configured personal Google edition is delivered locally only. Every personal executable filename includes Version for Frank with Google. OAuth configuration and configured personal binaries must not be published.
