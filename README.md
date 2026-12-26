<p align="center"><img src="https://thundom.github.io/pdf-reader-editor-navo/brand.svg" width="112" alt="Navo PDF Reader & Editor icon"></p>

# PDF Reader & Editor Navo

Navo PDF Reader & Editor is a Windows PDF reader and editor, free for personal use. It was called Simple PDF reader before version 0.14.0; settings, library and download links carry over. Version **0.15.0**. The interface speaks eleven languages: English, Simplified and Traditional Chinese, Japanese, Korean, German, French, Spanish, Portuguese (Brazil), Italian and Russian.

[Homepage](https://thundom.github.io/pdf-reader-editor-navo/) · [Help](https://thundom.github.io/pdf-reader-editor-navo/help.html) · [Downloads](https://github.com/thundom/pdf-reader-editor-navo/releases) · [Microsoft Store](https://apps.microsoft.com/detail/9PKHNWZ6BBQJ)

## Appearance

The Apple-inspired desktop appearance uses rounded surfaces, a compact segmented ribbon, quiet sidebars, soft hover feedback and subtle page shadows. The local Home library has a branded header, a rounded recent-files surface and a clear empty state. Toolbar captions and page controls are centered, with rounded group edges kept clear of rectangular caption backgrounds.

The redundant colored File button is removed from the ribbon; the native File menu remains available.

View > Theme offers ten presets: **True red and white** (the default for new installs), **Coral Light**, **Cupertino Light**, **Sage Mist**, **Ocean Blue**, **Ivory Paper**, **Lavender Mist**, **Cupertino Dark**, **Midnight Blue** and **Graphite Dark**, plus **Custom colors**. Custom colors cover accent, toolbars and sidebars, collapse rails, the reading canvas, window background and content surfaces. Text and icon contrast adjust to the chosen colors. Existing theme preferences migrate to a light or dark preset; custom colors remain persistent.

The compact Home tab is 80 px wide. Every PDF tab uses a consistent 156 px width, with shortened long names and full-path tooltips. Toolbar groups have centered captions, compact controls and saved positions. Drag a group outside the dock to float it; closing its floating window returns it to the dock. Floating groups remain usable when the main ribbon is collapsed. View > Toolbars restores hidden groups, and View > Reset toolbar layout restores the standard arrangement. Collapsing the ribbon removes its whole reserved area.

## Home library and starred books

Use the star beside a Recent entry to add or remove a favorite. When vertical space allows, Starred books appear in a first-page thumbnail strip; **See all** opens the full Starred collection. The **Starred** tab remains available in smaller windows. Switch between **Recent** and **Starred** to view reading history or favorites. A PDF's fixed-width document tab shows its filename and star control while reading, so favorites can be changed without returning to Home.

Stars are stored locally, separately from Recent history. Removing a recent-file record does not unstar the book or delete its PDF. Saving edits to a starred file updates its local metadata without losing the star. Opening a favorite resumes its saved reading position.

First-page thumbnails are generated in a background worker and cached on disk. Changed files receive a fresh preview; missing, unreadable or password-protected files keep a document placeholder. The thumbnail queue and disk cache are bounded.

## Read and resume

Single-page and two-page layouts are independent of paged or continuous scrolling. Navigate with the page controls, type a page number in the centered bottom control, search, zoom, fit width or fit height. Ctrl+2 fits the width and Ctrl+3 fits the height. Single-page and two-page modes move to the next page or spread at scroll boundaries; continuous modes scroll smoothly. A hand tool pans the page.

Home and each open PDF have separate top tabs. Each document keeps independent edits, undo history, zoom, layout and reading position. Reopening the same path focuses its existing tab. Close a tab with its × button or Ctrl+W, and switch with Ctrl+Tab or Ctrl+Shift+Tab. Closing or exiting checks unsaved documents. Preferences separately control reopening the last file at startup and restoring its reading position. Reading progress is stored locally.

The navigation pane has Pages and Bookmarks tabs. Add, rename, remove and follow PDF bookmarks; saving preserves them. F11 enters toolbar-only fullscreen, hiding the menu, document tabs, sidebars and status bar. F5 presents the document like slides, with transitions, a pen, a laser pointer and automatic turning; Shift+F5 starts at the first page. Escape or F11 restores the regular workspace. A tab-switch control remains available in fullscreen. The native File, Edit and View menus remain available in the normal workspace.

## Edit and organize

Add text, images and comments. Existing notes open on click for reading, editing or deletion. Drag to select text, then copy with Ctrl+C or use the floating Copy control. Text hover uses an I-beam cursor. The marker tool uses a circular cursor and continuous strokes, with a movable color and width palette and visual width samples. Strokes can align with nearby recognized text. Line and Rectangle tools use movable color and width palettes as well.

Click an existing highlighter stroke, line or rectangle while editing to select it, then use Delete or the floating delete button. Dragging still draws new marks. Supported annotations remain selectable after saving and reopening; undo and redo restore or repeat edits in the current session. Draw and save reusable signatures, place them as removable PDF stamp annotations, and select or remove them after reopening a saved document. Older flattened signatures cannot be removed individually.

Rotate pages clockwise, counterclockwise or 180 degrees; merge, insert, extract, delete and split pages. Fill supported PDF form fields. Document properties include description, fonts, security, custom name/value metadata and advanced details. Security values remain blank for an unencrypted source.

Save / Ctrl+S writes the current file atomically. Save As / Ctrl+Shift+S chooses a new destination. Both preserve existing encryption and permissions, including owner-password sessions. Watermark removal supports explicitly tagged watermark blocks or annotations and exact matching standalone text runs, with undo. It does not remove watermarks baked into raster images or guarantee detection of every arbitrary PDF layer.

## Protect and print

Open password-protected PDFs. Create AES-256 output with opening and owner passwords plus printing quality, editing, copying, annotations, form filling, accessibility and page-assembly settings. Operations check source permission flags; permitted edits saved from a user-password session retain encryption. Tools > Remove encryption verifies the owner password and saves a password-free copy. Other PDF software may interpret permission flags differently.

Print preview, page ranges, odd/even selection, sizing, orientation, multiple pages per sheet, booklet, poster tiling and printer-driver properties are available. Duplex, color and device capabilities depend on the selected Windows printer driver.

## Conversion and OCR

Export PDF writes Word, Excel, PowerPoint, RTF, CSV, web pages, plain text and images. Tables are recognized from ruling lines and from text alignment and arrive as real tables; headings, lists, columns and pictures are rebuilt where the page allows it. A PDF does not store its structure, so unusual layouts can need corrections afterwards. The export needs no Office installation.

Pictures, text files and web pages convert to PDF locally. Word, Excel and PowerPoint files are converted with the Microsoft Office installed on the computer, or with LibreOffice when Office is absent. Batch processing runs conversions, compression, OCR, watermarks, page numbers, passwords, rotation and printing over many files or a folder, in background processes.

OCR is built in: the open models of PP-OCRv6 run on the computer's own processor and read English, Chinese, Japanese and the languages written in Latin letters, including short table cells, vertical Japanese and slightly tilted scans. Korean and Russian use the recognition engine of Windows with its language packs. With automatic recognition enabled, an image-only page is recognized when visited, and the result is cached for selection, copying and highlighting. Pages with text use their existing text layer. Reading OCR stays in memory without marking the document edited; saving an unrotated, uncropped page includes the invisible OCR text layer. Rotated or cropped pages must be normalized first; scans tilted by more than five degrees need deskewing.

Sign > Sign with a certificate adds a certificate-based digital signature from a `.pfx` / `.p12` file, with an optional saved handwritten signature as its appearance; a self-signed certificate can be created in the dialog. Signing writes a new file and appends to the document, so earlier signatures stay valid. Sign > View digital signatures reports each signer, whether the document changed after signing, and whether Windows trusts the certificate. Saving changes to a signed document asks first, because it invalidates the signature. Hardware tokens, smart cards and trusted timestamps are not supported.

This is a basic editor: existing paragraph reflow, remote signature requests and managed review services are not implemented. Handwritten signatures on their own are visual marks, not cryptographic certificates.

## AI assistant (optional)

Tools > AI assistant summarizes a document, explains a page and answers questions, naming the page each statement comes from. It runs on the computer: the app starts llama.cpp's `llama-server` on a random local port with a random key and talks only to that. Nothing is installed with the app; on request it downloads about 2.8 GB, a fixed version of Qwen3.5 4B (Apache 2.0) from Hugging Face and llama.cpp (MIT) from GitHub, and checks both by SHA-256. The menu in the panel removes them. Page numbers are checked against the passages the model was given, but its statements can still be wrong, most often with large tables.

## Install or use portable

Use the EXE setup wizard to choose a destination and optional desktop shortcut, and select **Launch Navo PDF Reader & Editor** on completion. The completion page also offers a default PDF application option; Windows default-app settings handle the final user confirmation. A protected Windows default is not silently overridden.

The portable EXE needs no installation and writes its `Data` directory beside the executable. Keep that directory to retain preferences, reading progress and saved signatures, and place the program in a writable folder. The first portable launch extracts bundled dependencies and can take a moment. Packages are not code-signed.

## Cloud library (Google Drive)

The optional Cloud library signs in to Google Drive in your browser and keeps your books in a named private app-data folder. It is off until you sign in, and the app can see only that folder, nothing else in your Drive; see the [privacy policy](https://thundom.github.io/pdf-reader-editor-navo/privacy.html). The default folder name is `simple PDF library`. Account status and Sign in / Sign out are grouped beside the provider icon. Save a folder name in the compact folder row. These backups use private app storage and remain hidden from the normal Drive file list.

**Smart sync** detects what changed. It uploads the PDF for a first sync or changes to document content, updates reading progress and bookmarks alone when only that information changed, and skips uploading unchanged books. **Sync PDF file** explicitly saves current edits and backs up the PDF, bookmarks and reading progress. **Sync progress & bookmarks** updates the separate reading-state information while leaving the cloud PDF content unchanged; a full PDF must have been synchronized first.

Sync actions target the active PDF in the reader, whose filename and page appear above the buttons. The cloud-book selection controls Continue reading and Delete.

**Auto sync** is optional and remembered. After 30 seconds without reading-state or document changes, it checks open books already linked to the cloud and chooses the needed sync mode. It pauses while signed out and does not automatically upload an unrelated local PDF. The reader's **Smart sync** button starts a check with one click; the adjacent arrow offers both explicit sync modes, Auto sync and the Cloud library. The library window can remain closed.

Sync runs in the background. Return to reading or close the Cloud library window while a transfer is running; the reader and library share its progress and status. Login and refresh show activity, uploads show transferred bytes and percentage, and completion appears after server confirmation. A failed task reports its error instead of showing completion.

The cloud-book table separates filenames, saved pages and updated dates. Older backups without page metadata show **Page —** until synchronized again. Continue reading and Delete operate on the selected backup. Opening a cloud file retains a separate local cached PDF; its document tab has a cloud icon, and Home shows **Google Drive** in Location with a dedicated cloud image before the filename. Deleting a cloud backup requires confirmation and retains local cached copies.

Closing a linked book or exiting can prompt to update its reading information, close without synchronization, or cancel. The Cloud library checkbox controls those prompts. Normal file saves retain existing encryption and permissions; reading-state-only synchronization does not replace the encrypted cloud PDF.

The top-left Hide toolbar / Show toolbar control remains visible when the dock is collapsed. Preferences > Quick toolbar provides optional automatic hiding after inactivity, with a configurable 1–3600 second delay (default: 3 seconds). Auto-hide is initially off, pauses during dragging, menus and dialogs, and keeps floating toolbars visible.

Startup restoration now reopens the entire saved workspace and its active tab. Recent history deduplicates local paths across saved edits while keeping separate file copies independent.

When Auto sync is enabled, closing linked books or exiting silently waits for smart synchronization. Failed synchronization keeps the reader open; unassociated local PDFs retain their normal unsaved-edit confirmation. Repeated cloud caches are grouped by their stable book identity in Recent files.

## This repository

This repository holds the homepage, the releases and the issue tracker. The source code of the app is not published here. The "Source code" archives that GitHub attaches to each release contain the homepage files only.

Something does not work, or an idea is missing? [Open an issue](https://github.com/thundom/pdf-reader-editor-navo/issues) and say which version you have (Help > About).

## License

**Free for personal use; commercial use needs a license.** The full terms are in [LICENSE](https://github.com/thundom/pdf-reader-editor-navo/blob/main/LICENSE). Commercial use includes use inside a company or organization. To ask for a commercial license, [open an issue](https://github.com/thundom/pdf-reader-editor-navo/issues). Version 0.14.1 and earlier were published under the MIT license and stay under it.

Bundled components keep their own licenses; see `THIRD_PARTY_NOTICES.md` and the license files installed with the app. The brand icon and interface icons are original project artwork. No Adobe artwork is included.
