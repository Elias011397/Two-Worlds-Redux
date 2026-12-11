# Two Worlds Coop mod: idea, parked 2026-12-11

Status: idea only. Nothing built or tested yet.

## Goal
A new start-menu entry for peer-to-peer co-op. Other players join the host's single-player world.

- The host's single-player save works as the "server".
- The save holds a character list for every player who has joined. On joining, a player picks one of
  their characters from that save or creates a new one. Characters belong to that world and are saved
  in it; nothing is read from or written to a joinee's own saves.
- All player characters count as "the hero" for progression: any player can trigger any quest flag or
  story event. The host's save is the one that progresses. Joinees keep the gear, XP and levels their
  character earns in that world.
- Builds on the full current rework: TW Respawn, the magic, robe and staff changes, 4 booster slots,
  and the exe patches.

## Work breakdown
1. **Start-menu entry.** The UI layout files (Dialogs.rc) are easy to edit. Making the button work
   needs an exe patch. Moderate.
2. **Run a network game on the single-player campaign, loaded from a save.** The biggest unknown,
   and it could be a dead end: multiplayer normally builds its own maps from scratch.
3. **Per-world character list.**
   - Tie characters to a stable player identity, for example the multiplayer profile name.
   - Option A: park each joinee's hero unit in the world (hidden) when they leave, so the engine saves
     it, and hand it back when they rejoin. Needs the engine to let us give an existing hero unit to
     a newly joined player. Unknown.
   - Option B: save the character (level, XP, skills, spells, every item with its exact values,
     including robe codes) as attributes on the save, and rebuild the hero on join. More work; some
     item details may not be reachable from scripts.
   - Possibly reuse the multiplayer character-creation screen.
4. **Scripts for several players.** Treat every player hero as the hero: quest, town, dialogue and
   cutscene scripts, and anything that assumes player 0 or GetLocalPlayerNum. Our own mod needs this
   too: robe stats, staff bonus, spell crit and Final Spell Damage are hero-only today
   (TWRItems.ech: TWR_HeroLevel, TWR_WornRobe, TWR_SpellCrit and the rest), and TWR_Say prints to
   player 0. Decide what happens to dialogues and cutscenes that pause the game. Large, but ordinary
   script work.
5. **Network sync** on the much bigger single-player world (units, AI, scripts). Untested.

## Suggested first step
A short test of step 2 and option A only:
- Can a LAN game start on a single-player campaign level, even with fresh multiplayer characters?
- Can an existing hero unit be handed to a joining player?

The answers decide whether the rest is worth doing. Rough size if both work: weeks.
