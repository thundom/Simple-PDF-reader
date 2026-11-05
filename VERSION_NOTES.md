# Version 0.5.1 — App icon and Google Drive setup

**App icon.** The reader, its windows, the installer, and shortcuts use the orange-red "S" icon again instead of the generic Python icon.

**Google Drive.** Public builds carry no Google sign-in configuration, so Cloud library could not sign in after installing them. Cloud library now says so and offers Import Google configuration…, which takes the `client_secret_….json` downloaded for a Desktop app client in Google Cloud Console. The configuration is kept in `%LOCALAPPDATA%\Simple PDF reader`, so updates and reinstalls no longer remove it.

Upgrading from 0.5.0: Help → Check for updates… offers this version, or wait for the automatic check. Upgrading from 0.4.0 needs a manual install of the EXE installer.

Verification: 30 automated tests, including the Google configuration import; the icon and Cloud library were checked in the source UI. Real Google authorization and upload/download remain untested. OneDrive is not included.

# Version 0.5.0 — Edit PDF mode and online updates

**Edit PDF.** The Edit PDF button now opens an editing mode similar to Acrobat's: click text to edit it in place, format the selection, move, resize, rotate, flip, delete, or replace objects, add text, images, and links, crop pages, and stamp headers, footers, and watermarks.

**Online updates.** The reader checks GitHub Releases shortly after starting and every six hours, and Upgrade now downloads the verified EXE installer, upgrades silently, and reopens the reader.

**Comments.** Clicking a sticky-note icon opens the note to read, edit, or delete it.
