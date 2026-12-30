# Shelf

A simpler game launcher for windows, no unnecessary features just your apps and games. 


  ![App Demo](/demo.png)


## Features

- Finds Steam, Epic, Xbox and Start menu apps for you to pick from
- Adds any `.exe`, `.lnk`, `.url` or `.bat` file by hand
- Looks up cover art on the Steam store, with the Xbox game’s own logo as a fallback
- Lets you set your own icon for any item
- Favourites, recently played, search, renaming and separate Games and Apps views

## Requirements

- Windows 10 or 11
- [Python 3.12](https://www.python.org/downloads/), added to PATH
- Microsoft Edge WebView2 Runtime (included with most Windows installs)

## Run from source

Download or clone this repository, then double-click `Start Shelf.bat`. It installs `pywebview` if it’s missing and opens the launcher.

## Build the exe

Double-click `Build exe.bat`. When it finishes, `Shelf.exe` is in the `dist` folder. The exe doesn’t need Python installed.

Windows SmartScreen or antivirus software may warn about it because it isn’t code-signed.

## Using Shelf

1. Choose **Find my apps**, tick what you want and add it.
2. Use **Add a file** for anything the search misses.
3. Hover over an item and press the play button, or double-click it.
4. Right-click or press `•••` to favourite, rename, change the icon, move or remove an item.

## Your data

Your library is saved in `%APPDATA%\Shelf\library.json`, separately from the program, so updating Shelf doesn’t erase it.

To find cover art, Shelf sends game names to the Steam store search. Cover images and the interface font are loaded from the internet.

## Known limitations

- Some Xbox or store games may be listed as apps. Use **Move to games** to fix this.
- Cover art only appears from Steam when the game’s title matches. (although you can set a custom cover art)
- Desktop apps start with a letter tile until you choose an icon.

## Project layout

| File | Purpose |
| --- | --- |
| `launcher.py` | App detection, cover lookup, saving and launching |
| `ui.html` | Interface |
| `shelf.ico` | App icon |
| `Start Shelf.bat` | Runs from source |
| `Build exe.bat` | Builds `Shelf.exe` |
