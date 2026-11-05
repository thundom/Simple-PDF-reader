# Version 0.12.0

**Edit PDF.** The Edit PDF tool used to open a borderless pop-up that Windows placed behind the reader, so nothing seemed to happen. It now opens an editing mode similar to Acrobat's: dotted boxes mark text blocks, images, and form objects; click text to edit it in place (position, size, colour, and alignment are kept and paragraphs re-wrap); the Format panel sets font, size, colour, bold, italic, underline, and alignment, with an installed CJK font for characters a font lacks. Objects can be moved, resized, rotated, flipped, deleted, or replaced, and the edit bar adds text, images, links, page cropping, headers and footers, and watermarks, with Undo and Redo. The mode follows the current theme and works per tab. Organize pages opens a regular menu.

**Online updates.** The public EXE installation checks GitHub Releases shortly after starting and every six hours (Preferences can turn this off; Help → Check for updates… checks on demand). Upgrade now downloads the installer, verifies its size and SHA-256 digest, upgrades silently, and reopens the reader. Portable and MSI editions show the release page instead.

Everything from 0.11.4 is preserved: workspace restore, themes, dockable toolbars, bookmarks, home thumbnails, comments, markup, and document tools.

**Personal edition.** Google Drive sync from 0.11.4 is unchanged. This edition is delivered locally and never upgrades itself from public GitHub releases, which do not contain it.
