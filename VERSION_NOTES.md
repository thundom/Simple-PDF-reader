# Version 0.5.0 — Edit PDF mode and online updates

**Edit PDF.** The Edit PDF button now opens an editing mode similar to Acrobat's instead of a pop-up that, on Windows, opened behind the reader window. Dotted boxes mark text blocks, images, and form objects. Click text to edit it in place; position, size, colour, and alignment are kept and paragraphs re-wrap to their width. The Format panel sets font, size, colour, bold, italic, underline, and alignment; characters missing from a font fall back to an installed CJK font. Objects can be moved, resized, rotated, flipped, deleted, or replaced. The tool bar also adds text, images, and links, crops pages, and stamps headers, footers, and watermarks.

**Online updates.** The reader checks GitHub Releases shortly after starting and every six hours (Preferences can turn this off; Help → Check for updates… checks on demand). Upgrade now downloads the EXE installer, verifies its size and SHA-256 digest, upgrades silently in place, and reopens the reader. Portable and MSI editions show the release page instead. This is the first version with the updater: upgrading from 0.4.0 still needs a manual install of this release.

**Comments.** Clicking a sticky-note icon now opens the note to read, edit, or delete it; new notes can span several lines. Notes are saved with a popup and a date so other PDF readers open them too.

Verification: 29 automated tests (PDF operations, the editing engine on a fictional sample letter, repeated CJK edits, the update protocol and download verification); the editing mode and the update prompt were driven in the source UI. Real Google authorization, physical printing, an end-to-end upgrade between two published releases, and HTML browser validation remain untested. See README.md for functional limits.

The MSI remains a minimal package without the wizard or self-update. Before switching from an MSI installation to the EXE installer, close the reader and uninstall the MSI through Windows Settings. Neither uninstaller deliberately deletes the reading-state directory.
