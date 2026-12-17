<p align="center"><img src="assets/brand.svg" width="112" alt="Navo PDF Reader & Editor icon"></p>

# Navo PDF Reader & Editor

A free Windows PDF reader and editor, released under the MIT license. It was called Simple PDF reader before version 0.14.0; settings, library and download links carry over. Version **0.14.0**. English by default, with Simplified Chinese and Japanese interfaces.

[Homepage](https://thundom.github.io/Simple-PDF-reader/) · [Help](https://thundom.github.io/Simple-PDF-reader/help.html) · [Downloads](https://github.com/thundom/Simple-PDF-reader/releases) · [Builds](https://github.com/thundom/Simple-PDF-reader/actions)

## Appearance

The Apple-inspired desktop appearance uses rounded surfaces, a compact segmented ribbon, quiet sidebars, soft hover feedback and subtle page shadows. The local Home library has a branded header, a rounded recent-files surface and a clear empty state. Toolbar captions and page controls are centered, with rounded group edges kept clear of rectangular caption backgrounds.

The redundant colored File button is removed from the ribbon; the native File menu remains available.

View > Theme offers nine presets: **Coral Light**, **Cupertino Light**, **Sage Mist**, **Ocean Blue**, **Ivory Paper**, **Lavender Mist**, **Cupertino Dark**, **Midnight Blue** and **Graphite Dark**, plus **Custom colors**. Coral Light keeps the default orange-red accent on neutral light surfaces. Custom colors cover accent, toolbars and sidebars, collapse rails, the reading canvas, window background and content surfaces. Text and icon contrast adjust to the chosen colors. Existing theme preferences migrate to a light or dark preset; custom colors remain persistent.

The compact Home tab is 80 px wide. Every PDF tab uses a consistent 156 px width, with shortened long names and full-path tooltips. Toolbar groups have centered captions, compact controls and saved positions. Drag a group outside the dock to float it; closing its floating window returns it to the dock. Floating groups remain usable when the main ribbon is collapsed. View > Toolbars restores hidden groups, and View > Reset toolbar layout restores the standard arrangement. Collapsing the ribbon removes its whole reserved area.

## Home library and starred books

Use the star beside a Recent entry to add or remove a favorite. When vertical space allows, Starred books appear in a first-page thumbnail strip; **See all** opens the full Starred collection. The **Starred** tab remains available in smaller windows. Switch between **Recent** and **Starred** to view reading history or favorites. A PDF's fixed-width document tab shows its filename and star control while reading, so favorites can be changed without returning to Home.

Stars are stored locally, separately from Recent history. Removing a recent-file record does not unstar the book or delete its PDF. Saving edits to a starred file updates its local metadata without losing the star. Opening a favorite resumes its saved reading position.

First-page thumbnails are generated in a background worker and cached on disk. Changed files receive a fresh preview; missing, unreadable or password-protected files keep a document placeholder. The thumbnail queue and disk cache are bounded.

## Read and resume

Single-page and two-page layouts are independent of paged or continuous scrolling. Navigate with the page controls, type a page number in the centered bottom control, search, zoom, fit width or fit height. Ctrl+2 fits the width and Ctrl+3 fits the height. Single-page and two-page modes move to the next page or spread at scroll boundaries; continuous modes scroll smoothly. A hand tool pans the page.

Home and each open PDF have separate top tabs. Each document keeps independent edits, undo history, zoom, layout and reading position. Reopening the same path focuses its existing tab. Close a tab with its × button or Ctrl+W, and switch with Ctrl+Tab or Ctrl+Shift+Tab. Closing or exiting checks unsaved documents. Preferences separately control reopening the last file at startup and restoring its reading position. Reading progress is stored locally.

The navigation pane has Pages and Bookmarks tabs. Add, rename, remove and follow PDF bookmarks; saving preserves them. F11 enters toolbar-only fullscreen, hiding the menu, document tabs, sidebars and status bar. Escape or F11 restores the regular workspace. A tab-switch control remains available in fullscreen. The native File, Edit and View menus remain available in the normal workspace.

## Edit and organize

Add text, images and comments. Existing notes open on click for reading, editing or deletion. Drag to select text, then copy with Ctrl+C or use the floating Copy control. Text hover uses an I-beam cursor. The marker tool uses a circular cursor and continuous strokes, with a movable color and width palette and visual width samples. Strokes can align with nearby recognized text. Line and Rectangle tools use movable color and width palettes as well.

Click an existing highlighter stroke, line or rectangle while editing to select it, then use Delete or the floating delete button. Dragging still draws new marks. Supported annotations remain selectable after saving and reopening; undo and redo restore or repeat edits in the current session. Draw and save reusable signatures, place them as removable PDF stamp annotations, and select or remove them after reopening a saved document. Older flattened signatures cannot be removed individually.

Rotate pages clockwise, counterclockwise or 180 degrees; merge, insert, extract, delete and split pages. Fill supported PDF form fields. Document properties include description, fonts, security, custom name/value metadata and advanced details. Security values remain blank for an unencrypted source.

Save / Ctrl+S writes the current file atomically. Save As / Ctrl+Shift+S chooses a new destination. Both preserve existing encryption and permissions, including owner-password sessions. Watermark removal supports explicitly tagged watermark blocks or annotations and exact matching standalone text runs, with undo. It does not remove watermarks baked into raster images or guarantee detection of every arbitrary PDF layer.

## Protect and print

Open password-protected PDFs. Create AES-256 output with opening and owner passwords plus printing quality, editing, copying, annotations, form filling, accessibility and page-assembly settings. Operations check source permission flags; permitted edits saved from a user-password session retain encryption. Tools > Remove encryption verifies the owner password and saves a password-free copy. Other PDF software may interpret permission flags differently.

Print preview, page ranges, odd/even selection, sizing, orientation, multiple pages per sheet, booklet, poster tiling and printer-driver properties are available. Duplex, color and device capabilities depend on the selected Windows printer driver.

## Conversion and OCR

Images and text can be converted locally to PDF. Word, Excel and PowerPoint files are converted with the Microsoft Office installed on the computer, or with LibreOffice when Office is absent. PDF export supports images and extracted text. OCR uses the local Windows recognition engine and installed language packs. With automatic recognition enabled, an image-only page is recognized when visited, and the result is cached for selection, copying and highlighting. Pages with text use their existing text layer. Reading OCR stays in memory without marking the document edited; saving an unrotated, uncropped page includes the invisible OCR text layer. English, Chinese and Japanese depend on the corresponding Windows OCR language packs. Rotated or cropped pages must be normalized first; tilted scans need deskewing.

Sign > Sign with a certificate adds a certificate-based digital signature from a `.pfx` / `.p12` file, with an optional saved handwritten signature as its appearance; a self-signed certificate can be created in the dialog. Signing writes a new file and appends to the document, so earlier signatures stay valid. Sign > View digital signatures reports each signer, whether the document changed after signing, and whether Windows trusts the certificate. Saving changes to a signed document asks first, because it invalidates the signature. Hardware tokens, smart cards and trusted timestamps are not supported.

This is a basic editor: existing paragraph reflow, remote signature requests and managed review services are not implemented. Handwritten signatures on their own are visual marks, not cryptographic certificates.

## Install or use portable

Use the EXE setup wizard to choose a destination and optional desktop shortcut, and select **Launch Navo PDF Reader & Editor** on completion. The completion page also offers a default PDF application option; Windows default-app settings handle the final user confirmation. A protected Windows default is not silently overridden.

The portable EXE needs no installation and writes its `Data` directory beside the executable. Keep that directory to retain preferences, reading progress and saved signatures, and place the program in a writable folder. The first portable launch extracts bundled dependencies and can take a moment. Packages are not code-signed.

## Offline HTML edition

`Simple-PDF-reader.html` is a self-contained offline reader using PDF.js and pdf-lib. It supports basic local overlays and page operations, with fewer features than the desktop edition. Password PDFs are readable but not editable. Printing uses the browser's PDF viewer. Browser storage clearing removes its local library. The desktop appearance and editing additions are not all available in this edition.

## Run and build

```powershell
python -m pip install -r requirements.txt
python app.py
python -m unittest discover -s tests -v
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --windowed --name "Navo PDF" --icon assets/brand.ico --add-data "assets;assets" --collect-all pypdfium2 --collect-all keyring --collect-all jaraco --copy-metadata pypdf --copy-metadata pillow --copy-metadata reportlab --exclude-module setuptools --exclude-module pkg_resources --exclude-module pydoc_data --exclude-module pydoc --exclude-module doctest --exclude-module pdb --exclude-module _pyrepl --exclude-module unittest --exclude-module PIL._avif --exclude-module PIL.AvifImagePlugin --exclude-module lxml app.py
```

After the build, delete `_internal/_tcl_data/tzdata` from the output folder: the interface never uses Tcl's time-zone database. Keep `_tcl_data/encoding`. The exclusions leave out AVIF decoding and standard-library tools the app never imports, which takes about 15 MB off the installed size.

Compile `installer.iss` with Inno Setup 6.5 or newer. The compiler defines `SourceDir`, `OutputFolder` and `OutputName` select build locations. Release builds pass `/DBundledOAuth` to include `oauth-clients.json`, which the release workflow writes from repository secrets; it is never committed.

`python build_msix.py --name <identity name> --publisher "CN=..." --publisher-display "..."` packs the same folder as an MSIX for the Microsoft Store, using the Windows SDK's `makeappx`. The identity values come from Partner Center. The package is unsigned because the Store signs it on submission.

## License

Application source: MIT. Bundled dependencies retain their own licenses; see `THIRD_PARTY_NOTICES.md` and the packaged license metadata. The brand icon and interface icons are original project artwork. No Adobe artwork is included.

## Cloud library (Google Drive)

The optional Cloud library signs in to Google Drive in your browser and keeps your books in a named private app-data folder. It is off until you sign in, and the app can see only that folder, nothing else in your Drive; see the [privacy policy](https://thundom.github.io/Simple-PDF-reader/privacy.html). Release downloads include sign-in; to build with your own Google client, see `CLOUD_SETUP.md`. The default folder name is `simple PDF library`. Account status and Sign in / Sign out are grouped beside the provider icon. Save a folder name in the compact folder row. These backups use private app storage and remain hidden from the normal Drive file list.

**Smart sync** detects what changed. It uploads the PDF for a first sync or changes to document content, updates reading progress and bookmarks alone when only that information changed, and skips uploading unchanged books. **Sync PDF file** explicitly saves current edits and backs up the PDF, bookmarks and reading progress. **Sync progress & bookmarks** updates the separate reading-state information while leaving the cloud PDF content unchanged; a full PDF must have been synchronized first.

Sync actions target the active PDF in the reader, whose filename and page appear above the buttons. The cloud-book selection controls Continue reading and Delete.

**Auto sync** is optional and remembered. After 30 seconds without reading-state or document changes, it checks open books already linked to the cloud and chooses the needed sync mode. It pauses while signed out and does not automatically upload an unrelated local PDF. The reader's **Smart sync** button starts a check with one click; the adjacent arrow offers both explicit sync modes, Auto sync and the Cloud library. The library window can remain closed.

Sync runs in the background. Return to reading or close the Cloud library window while a transfer is running; the reader and library share its progress and status. Login and refresh show activity, uploads show transferred bytes and percentage, and completion appears after server confirmation. A failed task reports its error instead of showing completion.

The cloud-book table separates filenames, saved pages and updated dates. Older backups without page metadata show **Page —** until synchronized again. Continue reading and Delete operate on the selected backup. Opening a cloud file retains a separate local cached PDF; its document tab has a cloud icon, and Home shows **Google Drive** in Location with a dedicated cloud image before the filename. Deleting a cloud backup requires confirmation and retains local cached copies.

Closing a linked book or exiting can prompt to update its reading information, close without synchronization, or cancel. The Cloud library checkbox controls those prompts. Normal file saves retain existing encryption and permissions; reading-state-only synchronization does not replace the encrypted cloud PDF.

The top-left Hide toolbar / Show toolbar control remains visible when the dock is collapsed. Preferences > Quick toolbar provides optional automatic hiding after inactivity, with a configurable 1–3600 second delay (default: 3 seconds). Auto-hide is initially off, pauses during dragging, menus and dialogs, and keeps floating toolbars visible.

Startup restoration now reopens the entire saved workspace and its active tab. Recent history deduplicates local paths across saved edits while keeping separate file copies independent.

When Auto sync is enabled, closing linked books or exiting silently waits for smart synchronization. Failed synchronization keeps the reader open; unassociated local PDFs retain their normal unsaved-edit confirmation. Repeated cloud caches are grouped by their stable book identity in Recent files.
