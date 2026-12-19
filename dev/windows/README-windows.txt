Barony: Wicked Rendition for Windows
====================================

You need:
  - Barony (Windows version, Steam app 371970), installed from Steam.
  - The Wicked Rendition Workshop item, subscribed and fully downloaded:
      https://steamcommunity.com/sharedfiles/filedetails/?id=1828792406
    Keep it DISABLED in the official game's Mods menu (on Barony 5 it crashes there); this package only reads
    its files.
  - Nothing else. No admin rights, no Python, no Developer Mode.

Install
  1. Unpack the whole zip somewhere (Downloads is fine). Keep install.bat, install.ps1, wr-convert.exe,
     bin\, tools\ and patches\ together.
  2. Double-click install.bat. (Windows may warn about an unknown publisher: this is an unsigned hobby build.)
  3. Start "Barony - Wicked Rendition" from the Start Menu, or run play.bat in the install folder.
     Keep Steam running to have your DLC unlocked.

Where things go
  Game folder      %LOCALAPPDATA%\BaronyWR   (change: install.bat -InstallDir D:\Games\BaronyWR)
  Saves/settings   %APPDATA%\barony-wr       (the official game's saves are never touched)
  Barony's data folders are linked into the game folder (junctions, no copy). Nothing is written to Steam's folders.

Options (all optional)
  -InstallDir <dir>   -SteamDir <dir>   -BaronyDir <dir>   -WorkshopDir <dir>   -UserDir <dir>
  -CopyData           copy Barony's data folders instead of linking them (several GB)
  -NoShortcut         do not create the Start Menu shortcut
  -WhatIf             show what would be done, change nothing
  -Uninstall          remove the game folder and shortcut (asks first; -Yes skips the question)
                      Barony, Steam's folders and your saves stay. Add -RemoveSaves to delete the saves too.

Update: run install.bat again after a Barony or mod update, or after subscribing to another supported mod
(music pack, Morshu shopkeepers, Flintlocks, Item Randomizer, Prince of Nightmares).

Known limits: no sound in this build, no intro videos, untested on real Windows so far. See dev\windows\README.md
in the project for details.
