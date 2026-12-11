# Two Worlds Redux

A single-player overhaul for **Two Worlds** (2007, Steam "Epic Edition", game version 1.7): a living world
that refills, a reworked magic and item system, spell pages, and engine fixes. Every option is a line in one
settings file, `Mods\TWRespawn.ini`.

> **Status: work in progress.** The mod runs on the author's machine; the one-step installer described below is
> being built. Until it lands, the repository is source and documentation.

## What it changes

**World**
- Enemies, chests and towns refill over time (minutes of play, per area), chests relock; random encounters.

**Magic and items**
- Spell boosters keep working past five cards; stacked spell cards cost more mana; mana savers on a new curve.
- Spells can draw on your gear's base damage; staffs add school bonuses; spell critical hits.
- Concentration and Overpower last their whole duration (weaker per hit); Summoning Aura lasts through every
  summon cast during it.
- Robes roll stats (crits, attribute conversions, spell damage); jewels and merging reworked (keep the best roll,
  no merge limit, per-stat caps); tooltips show the mod's values.
- A 4th booster slot per spell, with a repainted spell panel.
- **Spell pages:** 25 pages of 3 spell slots (enough for every spell), flipped with ← / → or D-pad ◄ ► on the
  magic tab. Every page keeps its cards and boosters, so every spell can be levelled at once.

**Engine**
- Pauses single player while the window is not in front (the world used to keep fighting unseen).
- Windowed mode up to desktop size (for a borderless window) and the Windows key not blocked.
- Large address aware (4 GB) executable.

## How it is built (no game files in this repository)

The mod is mostly changes to the game's own scripts and interface files, which belong to the game's publisher.
So this repository holds only **what we changed**:

- `mod/scripts/patches/*.diff`, `mod/scripts/rpgcompute_rules.py`: changes to the game's scripts, applied to
  sources rebuilt from *your* game files by TW1_EcoTool.
- `mod/scripts/includes/*.ech`: the mod's own script code.
- `mod/ui/patches/`: the 4-slot spell panel layout as a text diff and byte patches.
- `tools/patch_*.py`: executable patches; each checks every original byte before changing anything.
- `overlay/`: a small `d3d9.dll` that forwards everything to Windows' own Direct3D 9 and adds the spell pages
  (page flipping, slide animation, page number).
- `tools/`: archive, save and texture tools, a read-only profiler.
- `docs/`: notes on the executable patches and the reverse engineering behind them.

The installer will take the files you download (see `THIRD_PARTY.md` and `downloads/README.md`), rebuild
the game's scripts from your installation, apply the changes, compile with the official SDK compiler, patch a
copy of the executable (keeping a backup), and install `Mods\TWRespawn.wd`, `Mods\TWR4Slot.wd`, `d3d9.dll`
and `Mods\TWRespawn.ini`.

## Requirements

- Two Worlds, Steam Epic Edition, version 1.7
- the InsideTwoWorlds "Text Input" v1.7 `TwoWorlds.exe` and the Two Worlds SDK installer (links in `THIRD_PARTY.md`)
- Windows 10/11, Python 3.11+, 7-Zip

Single player only: the executable patches and the spell pages are not meant for online play (every player
would need the same files).

## License

MIT for this project's own files (`LICENSE`). Two Worlds and the third-party files keep their own terms
(`THIRD_PARTY.md`).
