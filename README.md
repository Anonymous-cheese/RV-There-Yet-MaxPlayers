# RV There Yet? Max Player Mod

Set the maximum lobby size in RV There Yet? on Windows. Choose a preset or enter a custom limit from **4 to 50** total players, including the host.

**[Download RV-MaxPlayers.exe](https://github.com/Anonymous-cheese/RV-There-Yet-MaxPlayers/releases/latest/download/RV-MaxPlayers.exe)** · [Release notes](https://github.com/Anonymous-cheese/RV-There-Yet-MaxPlayers/releases/latest) · [Report a bug](https://github.com/Anonymous-cheese/RV-There-Yet-MaxPlayers/issues/new?template=bug_report.yml)

![RV There Yet? Max Player Mod with the eight-player preset selected](docs/app.png)

## Set the limit

1. Launch the game once to create its configuration folder, then close it.
2. Run **RV-MaxPlayers.exe** and check the detected configuration path. Click **Refresh** if the game just created the folder.
3. Choose a player-count tile or select **Custom**. Click **Apply player limit**.
4. After **Settings verified** appears, restart the game and host a new lobby.

The tool opens with your saved limit selected. A new configuration defaults to eight. The supported setting range is 4–50. The number of players who can successfully join a live lobby has not been verified in this release.

## Configuration and backups

The app prefers the most recently modified **Windows** or **WindowsGDK** folder under **%LOCALAPPDATA%\Ride\Saved\Config**. If neither exists, it checks the other configuration subfolders. It updates **MaxPlayers** in the **[/script/engine.gamesession]** section of **Game.ini**, verifies the saved file and sets it to read-only.

When Game.ini already exists, the app saves a timestamped copy beside it before applying the setting. The confirmation shows the backup filename. To restore a backup, close the game, clear the read-only flag on Game.ini, and copy the backup over it.

If Game.ini has conflicting player limits, choose the count to keep and click **Apply player limit**. The tool leaves one active entry across all GameSession sections, preserves comments and other sections, and keeps the file's original UTF-8 or BOM-marked UTF-16 encoding.

## Build on Windows

The GitHub download is a standalone Windows application. To build from source with 64-bit Python 3.13 and PyInstaller 6.21:

~~~powershell
python -m PyInstaller --noconfirm RV-MaxPlayers.spec
~~~

The executable is written to **dist\RV-MaxPlayers.exe**. Windows may show a publisher prompt for the unsigned download.
