"""Generate mod/src/TWRLoot.ech for RPGCompute: the random chest-loot functions of the container script
(TwoWorldsContainers.ec, sub_0 .. sub_9085, renamed TWRL_<n>) plus TWR_OtherContainerOpen, the refill for
containers the random-loot system does not own (hand-placed ones, opened through RPGCompute's
DefaultEventOpenContainerObject).

usage: python make_twr_loot.py <TwoWorldsContainers.ec> <TWRLoot.ech>
"""
import re
import sys

src = open(sys.argv[1], encoding='latin-1').read()
a = src.index('    function int sub_0(int a1, int a2)\n')
b = src.index('    function string sub_10355(int a1, int a2)\n')
body = src[a:b]
body = re.sub(r'\bsub_(\d+)\b', r'TWRL_\1', body)
# the copied functions use only locals (no globals), so RPGCompute's variable block does not change
assert not re.search(r'\bg\d+\b', body), 'loot functions use a global'
body = '\n'.join(l[4:] if l.startswith('    ') else l for l in body.split('\n'))

HELPER = r'''
// ---------------------------------------------------------------------------------------------------------
// Refill for every other container: chests, barrels, crates and the like that were placed by hand in the
// levels (not from a MARKER_CHEST), whose opening comes here through DefaultEventOpenContainerObject.
// Same rules as the random-loot chests in the container script: ChestRefillMinutes after it was last filled,
// relock (ChestRelock), only-when-empty, clear-first, and the same loot by hero level and lock level.
// ChestRefillAll = 0 leaves them as in the unmodded game. Returns what the event returns (0 = stays shut).

function int sub_12044(unit a1, unit a2, int& a3, int& a4, int& a5);

function void TWR_LootSay(unit uHero, string strText, int bDebugOnly)
{
    stringW strW;
    if (bDebugOnly)
    {
        if (!TWR_C("Debug", TWR_DEF_DEBUG)) return;
    }
    else if (!TWR_C("ShowMessages", TWR_DEF_SHOW_MESSAGES)) return;
    if (uHero == null || !uHero.IsHeroUnit()) return;
    strW.Copy(strText);
    GetCampaign().GetPlayerInterface(uHero.GetHeroPlayerNum()).SetConsoleText(strW, 150, 1, 1);
}

function int TWRL_15207(string a1)
{
    string loc1;
    loc1 = a1;
    if (loc1.EqualNoCase("") || loc1.EqualNoCase("null") || loc1.EqualNoCase("NULL")) {
        return 0;
    }
    return 1;
}

function void TWR_LootAdd(unit uCont, string strItem)
{
    if (TWRL_15207(strItem)) uCont.AddObjectToContainer(strItem);
}

// Ticks until an opened container refills (0 = due now), or -1 when it doesn't refill: same rules as the refill
// itself (random-loot chests and, with ChestRefillAll, every other container; ChestOnlyWhenEmpty).
function int TWR_ContainerRefillLeft(unit uCont)
{
    int nChest, nStamp, nLeft;
    if (uCont == null) return -1;
    if (!uCont.IsContainer()) return -1;
    if (GetCampaign().IsNetworkGame()) return -1;
    if (!TWR_CF("ChestRefill", TWR_DEF_CHEST_REFILL)) return -1;
    nChest = 0;
    uCont.GetAttribute("ContainerNumber", nChest);
    if (nChest <= 0 && !TWR_C("ChestRefillAll", TWR_DEF_CHEST_ALL)) return -1;
    if (TWR_C("ChestOnlyWhenEmpty", TWR_DEF_CHEST_ONLY_EMPTY) && uCont.GetObjectsInContainerCount() > 0) return -1;
    nStamp = 0;
    uCont.GetAttribute("TWRT", nStamp);
    nLeft = TWR_C("ChestRefillMinutes", TWR_DEF_CHEST_MINUTES) * TWR_TICKS_PER_MINUTE - (GetCampaign().GetGameTick() - nStamp);
    if (nLeft < 0) nLeft = 0;
    return nLeft;
}

// A container that was opened and whose lock comes back at its next opening (refill due, ChestRelock on): the
// game is told it was not opened yet, so pointing at it shows the lock icon, its difficulty and the pick chance
// again instead of the "already searched" eye, and starting to open it needs a lockpick, as a fresh locked chest.
function int TWR_ContainerRelocks(unit uCont)
{
    if (uCont == null) return 0;
    if (!uCont.IsContainer()) return 0;
    if (uCont.GetLockLevel() <= 0) return 0;
    if (!TWR_C("ChestRelock", TWR_DEF_CHEST_RELOCK)) return 0;
    if (TWR_ContainerRefillLeft(uCont) == 0) return 1;
    return 0;
}

// Hover text of an opened container that refills: "Restocked - ready to loot" once due, else the time left.
function void TWR_ContainerHoverInfo(unit uCont, stringW& strText)
{
    int nLeft;
    string str;
    stringW w;
    if (uCont == null) return;
    if (!uCont.IsContainer()) return;
    if (!uCont.WasObjectOpen()) return;
    nLeft = TWR_ContainerRefillLeft(uCont);
    if (nLeft < 0) return;
    if (nLeft == 0) str = "<0xFF90FF90>Restocked - ready to loot<*>";
    else str.Format("<0xFFAAAAAA>Restocks in %d min<*>", (nLeft + TWR_TICKS_PER_MINUTE - 1) / TWR_TICKS_PER_MINUTE);
    if (!strText.IsEmpty())
    {
        w.Copy("\n");
        strText.Append(w);
    }
    w.Copy(str);
    strText.Append(w);
}

function int TWR_OtherContainerOpen(unit uHero, unit uCont, int bFirstOpen, int& bClosed, int& bOpened, int& bBroken)
{
    int nStamp, nLeft, nHero, nLock, nBomb, i;
    string str;
    if (bFirstOpen)
    {
        if (!sub_12044(uCont, uHero, bClosed, bOpened, bBroken)) return 0;
        uCont.SetAttribute("TWRT", GetCampaign().GetGameTick() + 1);
        return 1;
    }
    if (GetCampaign().IsNetworkGame()) return 1;
    if (!TWR_CF("ChestRefill", TWR_DEF_CHEST_REFILL) || !TWR_C("ChestRefillAll", TWR_DEF_CHEST_ALL)) return 1;
    nStamp = 0;
    uCont.GetAttribute("TWRT", nStamp);
    nLeft = TWR_Ticks("ChestRefillMinutes", TWR_DEF_CHEST_MINUTES) - (GetCampaign().GetGameTick() - nStamp);
    if (nLeft > 0)
    {
        str.Format("TW Respawn: this container refills in %d min", (nLeft + TWR_TICKS_PER_MINUTE - 1) / TWR_TICKS_PER_MINUTE);
        TWR_LootSay(uHero, str, 1);
        return 1;
    }
    if (TWR_C("ChestOnlyWhenEmpty", TWR_DEF_CHEST_ONLY_EMPTY) && uCont.GetObjectsInContainerCount() > 0)
    {
        TWR_LootSay(uHero, "TW Respawn: this container is due, but only empty ones refill (ChestOnlyWhenEmpty)", 1);
        return 1;
    }
    if (TWR_C("ChestRelock", TWR_DEF_CHEST_RELOCK))
    {
        if (!sub_12044(uCont, uHero, bClosed, bOpened, bBroken)) return 0;
    }
    if (TWR_C("ChestClearBeforeRefill", TWR_DEF_CHEST_CLEAR)) uCont.RemoveAllObjectsFromContainer();
    uCont.SetAttribute("TWRT", GetCampaign().GetGameTick() + 1);
    TWR_LootSay(uHero, "This chest has been restocked.", 0);
    nHero = uHero.GetUnitValues().GetLevel();
    nBomb = 0;
    uCont.GetAttribute("BOMB", nBomb);
    if (nBomb > 0)
    {
        TWR_LootAdd(uCont, TWRL_9085(nHero, 0, 0));
        if (!Rand(2)) TWR_LootAdd(uCont, TWRL_9085(nHero, 0, nBomb));
        return 1;
    }
    nLock = uCont.GetLockLevel();
    TWR_LootAdd(uCont, TWRL_8747(nHero));
    TWR_LootAdd(uCont, TWRL_9085(nHero, 0, nLock));
    TWR_LootAdd(uCont, TWRL_9085(nHero, 0, nLock));
    TWR_LootAdd(uCont, TWRL_9085(nHero, 0, nLock));
    TWR_LootAdd(uCont, TWRL_9085(nHero, 0, nLock));
    if (!Rand(2)) TWR_LootAdd(uCont, TWRL_9085(1 + nHero, 0, nLock));
    if (!Rand(3)) TWR_LootAdd(uCont, TWRL_9085(3 + nHero, 0, nLock));
    if (!Rand(3)) TWR_LootAdd(uCont, TWRL_9085(5 + nHero, 0, nLock));
    for (i = 0; i < nLock; i++) TWR_LootAdd(uCont, TWRL_9085(nHero + 2 + Rand(5), 0, nLock));
    return 1;
}
'''

out = ('// GENERATED by tools/make_twr_loot.py from TwoWorldsContainers.ec - edit the generator, not this file.\n'
       '#ifndef TWR_LOOT_ECH\n#define TWR_LOOT_ECH\n\n'
       '// Random chest loot, copied from the container script (sub_<n> there = TWRL_<n> here).\n'
       + body + HELPER + '\n#endif // TWR_LOOT_ECH\n')
open(sys.argv[2], 'w', encoding='latin-1', newline='\n').write(out)
print(f'{sys.argv[2]}: {out.count(chr(10))} lines')
