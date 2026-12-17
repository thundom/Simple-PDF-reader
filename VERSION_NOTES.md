# Version 0.14.0

**New name: Navo PDF Reader & Editor.** Simple PDF reader is now Navo PDF Reader & Editor. Updating keeps your settings, library, saved signatures and cloud sign-in; the old shortcuts are replaced.

**Certificate signatures.** Sign > Sign with a certificate signs a PDF with a `.pfx` / `.p12` certificate. Choose the certificate, optionally a reason and one of your saved handwritten signatures as the appearance, then click the page where the signature should go. The signed copy is saved as a new file. No certificate yet? The dialog creates a self-signed one.

**Checking signatures.** Sign > View digital signatures lists who signed, whether the document has changed since, and whether Windows trusts the certificate. Signed documents now show their signature on the page, and saving changes to one asks first, because that invalidates the signature.

**Office files without extra software.** Create PDF converts Word, Excel and PowerPoint files with the Microsoft Office already on the computer. LibreOffice is used when Office is not installed.

# Version 0.13.5

**Welcome tour, revised.** The tour now has nine steps. New: editing text and images, signing by hand, and splitting a PDF. The cloud step shows both where the Cloud library is opened (the arrow beside Smart sync) and where to sign in. The step about opening a file is gone.

# Version 0.13.4

**A tour that shows how, not just what.** The welcome window is now seven short steps, each with a screenshot of the real window and the control to use outlined: opening a book, moving around, the tools panel, highlighting, merging, themes and the cloud library. Step through with the arrows or the Left and Right keys. Screenshots follow the interface language. Help > Welcome tour opens it again.

# Version 0.13.3

**Welcome tour and online help.** The first start after installing shows a short tour of what the app does; Help > Welcome tour opens it again. Help > Online help opens a searchable guide that says where each tool is and how to use it: https://thundom.github.io/Simple-PDF-reader/help.html

**Microsoft Store edition.** The app can now be packaged for the Microsoft Store. The Store version leaves updating to the Store and does not download installers itself; everything else is identical.

# Version 0.13.2

**Updates work again.** Since the Cloud library became part of every build, the app mistook itself for a separately delivered edition and stopped checking for new versions. It now checks GitHub a few seconds after start and every six hours, shows what is new, and upgrades in place with one click after verifying the download. Turn the check off in Preferences if you prefer. Versions 0.13.0 and 0.13.1 cannot update themselves: install this one by hand once.

**One edition.** There is no separate personal build any more; installing over an older local build replaces it.

# Version 0.13.1

**Google Drive library for everyone.** Release downloads now include Google sign-in, so the optional Cloud library works without any setup: choose Cloud library, sign in, and sync books and reading positions to a private app folder in your own Google Drive. The app can only see that folder, nothing else in your Drive. See the [privacy policy](https://thundom.github.io/Simple-PDF-reader/privacy.html).

# Version 0.13.0

**Reading.** A find bar (Ctrl+F) highlights every match as you type and steps through them with Enter and Shift+Enter. Links inside PDFs are clickable: page links jump (Alt+Backspace goes back) and web links open after showing the full address. Tools → Check document links lists every link and tests web addresses on request. Night reading inverts pages, and Ctrl+1 shows the page at actual size.

**Reading progress across devices.** Preferences → Advanced can point at a folder that OneDrive, Dropbox or a NAS mirrors. Each book's page and position is saved there, and a newer position from another device is offered, never applied silently. No account is needed and the PDF itself is not copied.

**Interface.** The icon set is redrawn in one line style. Dialogs carry the app icon, open over the reader and close with Esc. The cloud library, signature, export and OCR windows are reworked; export now offers the current page, every page or the text, with a choice of image sharpness. The tool panel marks the tool in use, and Esc puts it away.

**Highlighting.** Text highlights are one even band per line instead of a box per letter, and dragging along a line now selects it the way a text editor does. The highlight strip sits below the page, switches between following text and drawing freely, marks the chosen colour, and offers four marker widths. Help → About is a proper dialog with the version, licence and component list.

**Merge PDFs.** Tools → Merge PDFs… opens a window that takes several files at once, shows their page counts, and lets you reorder them by dragging or sort them by name with numbers read as numbers (2 before 10; in the Chinese interface 第二章 before 第十章). The result is saved as a new file, so the originals stay as they are, and it works from the home page without a document open.

**Fixes.** OCR uses an installed Windows language pack when the requested one is missing instead of failing. Export reports what it wrote. Creating a PDF filters the file picker to convertible types. Saving keeps a PDF's identifier byte for byte, so reading-progress sync still recognises the book.

# Version 0.12.0

**Edit PDF.** The Edit PDF tool used to open a borderless pop-up that Windows placed behind the reader, so nothing seemed to happen. It now opens an editing mode similar to Acrobat's: dotted boxes mark text blocks, images, and form objects; click text to edit it in place (position, size, colour, and alignment are kept and paragraphs re-wrap); the Format panel sets font, size, colour, bold, italic, underline, and alignment, with an installed CJK font for characters a font lacks. Objects can be moved, resized, rotated, flipped, deleted, or replaced, and the edit bar adds text, images, links, page cropping, headers and footers, and watermarks, with Undo and Redo. The mode follows the current theme and works per tab. Organize pages opens a regular menu.

**Online updates.** The public EXE installation checks GitHub Releases shortly after starting and every six hours (Preferences can turn this off; Help → Check for updates… checks on demand). Upgrade now downloads the installer, verifies its size and SHA-256 digest, upgrades silently, and reopens the reader. Portable and MSI editions show the release page instead.

Everything from 0.11.4 is preserved: workspace restore, themes, dockable toolbars, bookmarks, home thumbnails, comments, markup, and document tools.

