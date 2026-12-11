# Third-party material

Two Worlds Redux ships **no game files**. Everything taken from the game (scripts, interface files, textures,
the executable) is read from the player's own installation and changed on their machine. The repository only
holds the changes: small patches, edit rules and byte patches that refuse any file they were not made for.

## Included in this repository

| What | Where | License |
|---|---|---|
| TW1_EcoTool 0.4.0 (EarthC script decompiler / rebuilder), from [MedievalDev/TW1_EcoTool](https://github.com/MedievalDev/TW1_EcoTool) commit 1c1ec2d | `third_party/TW1_EcoTool` | CC0 1.0 (see its `LICENSE`) |

## Needed, but not included (the installer picks them up from `downloads/`)

| What | Why | Where to get it |
|---|---|---|
| Two Worlds (Steam "Epic Edition", game version 1.7) | the game itself | Steam |
| InsideTwoWorlds "Text Input" fix, v1.7 `TwoWorlds.exe` | the executable every exe patch here is built on | [InsideTwoWorlds/Files](https://github.com/InsideTwoWorlds/Files) → `Two Worlds/Fixes/Text Input/v1.7` |
| Two Worlds SDK installer (`TWSDK12.EXE`) | its EarthC compiler and preprocessor build the mod's scripts | [ModDB: Two Worlds SDK tools](https://www.moddb.com/games/two-worlds/downloads/two-worlds-software-development-kit-tools-13-installer) |
| 7-Zip | unpacks the SDK installer | [7-zip.org](https://www.7-zip.org/) |
| Python 3.11 or newer | runs the build and install tools | [python.org](https://www.python.org/) |

The 4GB (large address aware) flag that the community "4GB patch" sets is set by this project's own exe
patcher, so that tool is not needed.

Python package used by the developer tools only (not by the installer): `capstone` (BSD), for disassembly.

## Credits

- Reality Pump / TopWare Interactive: Two Worlds and its SDK.
- InsideTwoWorlds community: the Text Input exe fix and the multiplayer revival.
- TW1_EcoTool authors: the script decompiler this project's build relies on.
