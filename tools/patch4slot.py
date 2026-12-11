#!/usr/bin/env python3
"""patch4slot.py - Two Worlds (Steam Epic Edition v1.7) 4th booster slot per spell.

Usage: python patch4slot.py <in.exe> <out.exe>

Changes the per-spell booster limit 3 -> 4 (game logic) and re-lays the
IDD_ITEMS_MAGICSLOTS control indices to stride 4:
  index 0..2 = spell cards, booster k (0..3) of spell s = 3 + 4*s + k,
  15 controls (0xB04..0xB12, labels 0xB18..0xB26), item array 15*0xC8 = 0xBB8.
Requires the matching Interface\\Dialogs.rc (15 controls in that order) and,
for the button look of IDs 2832..2834, GameInterface(X).dat style entries.
Every site's ORIGINAL bytes are verified first; nothing is written on any
mismatch. The input file is never modified; the output must not exist yet.
Pure stdlib. See exe-4th-booster-patch.txt for the analysis.
"""
import os, struct, sys

# (VA, original bytes, new bytes, note)
PATCHES = [
    (0x58fb16, "83ff03", "83ff04", "CanPutCardOnSlot 0x58fa40: edi=[rec+0x1C] booster count"),
    (0x5904b5, "83fd03", "83fd04", "PutCardFromInventory 0x5901c0: ebp=[rec+0x1C]"),
    (0x591c19, "83f903", "83f904", "MoveBoosterBetweenSlots 0x591aa0: ecx=[dst rec+0x1C]"),
    (0x607e7f, "bf60090000", "bfb80b0000", "alloc size (reg arg to 0x79cb20)"),
    (0x607e89, "6860090000", "68b80b0000", "memset size"),
    (0x607e95, "c74424240c000000", "c74424240f000000", "ctor loop count"),
    (0x607eec, "b80c000000", "b80f000000", "count"),
    (0x607efc, "83ff0c", "83ff0f", "capacity check"),
    (0x607f08, "83ff0c", "83ff0f", "size check"),
    (0x607f0d, "b80c000000", "b80f000000", "grow count"),
    (0x607f6d, "c743080c000000", "c743080f000000", "set count"),
    (0x607f7b, "83c7f4", "83c7f1", "shrink count"),
    (0x607f7e, "81c160090000", "81c1b80b0000", "shrink start ptr"),
    (0x607fa4, "c743080c000000", "c743080f000000", "set count"),
    (0x607fdd, "83f80c", "83f80f", "realloc capacity"),
    (0x607fea, "c74424100c000000", "c74424100f000000", "realloc capacity"),
    (0x60801b, "6860090000", "68b80b0000", "memset size"),
    (0x608027, "c74424200c000000", "c74424200f000000", "ctor loop count"),
    (0x6080b1, "bf0c000000", "bf0f000000", "count"),
    (0x608131, "c743080c000000", "c743080f000000", "set count"),
    (0x608354, "83f860", "83f87f", "booster loop bound 3*0x20 -> <=0x7F (4*0x20), paired with jl->jle"),
    (0x60835b, "0f8c", "0f8e", "jl -> jle (rel32 unchanged)"),
    (0x608373, "81ff60090000", "81ffb80b0000", "outer loop end (UI byte offset)"),
    (0x6085f7, "833d9835b6000c", "833d9835b6000f", "saved-count array size"),
    (0x60868a, "c744242003000000", "c744242004000000", "boosters per spell"),
    (0x608776, "83fb0c", "83fb0f", "end index"),
    (0x6087ba, "83f80c", "83f80f", "upper bound of control index"),
    (0x6087c3, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x608bc4, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x608bd3, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x608dfa, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x608e09, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x608e55, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x608e64, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x608eae, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x608ebd, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x608ef6, "83ff0c", "83ff0f", "upper bound of control index"),
    (0x608efe, "b856555555f7e98bfac1ef1f03fa", "8bd1c1fa028bfa90909090909090", "edi=(idx-3)/4; nonneg ecx=idx-3; edx=result as before"),
    (0x608f36, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x608f3f, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x609599, "8d044a", "8d048a", "ecx=s+1: eax=k+4(s+1)"),
    (0x60959c, "03c1", "4890", "dec eax -> k+4s+3 (ecx dead afterwards)"),
    (0x6095a7, "83fa02", "83fa03", "k <= 3"),
    (0x6098a9, "8d044a", "8d048a", "ecx=s+1: eax=k+4(s+1)"),
    (0x6098ac, "03c1", "4890", "dec eax -> k+4s+3 (ecx dead afterwards)"),
    (0x6098b7, "83fa02", "83fa03", "k <= 3"),
    (0x609eba, "8d044a", "8d048a", "ecx=s+1: eax=k+4(s+1)"),
    (0x609ebd, "03c1", "4890", "dec eax -> k+4s+3 (ecx dead afterwards)"),
    (0x609ec8, "83fa02", "83fa03", "k <= 3"),
    (0x60a55e, "8d044a", "8d048a", "ecx=s+1: eax=k+4(s+1)"),
    (0x60a562, "03c1", "4890", "dec eax -> k+4s+3 (ecx dead afterwards)"),
    (0x60a56e, "83fa02", "83fa03", "k <= 3"),
    (0x60a940, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x60a96e, "69f658020000", "69f620030000", "spell group stride 3*0xC8 -> 4*0xC8"),
    (0x60a9c0, "83f803", "83f804", "loop over k"),
    (0x60ad99, "83f80c", "83f80f", "upper bound of control index"),
    (0x60ada1, "b856555555f7e98bc2c1e81f03c2", "8bd1c1fa028bc290909090909090", "eax=(idx-3)/4 (FocusedControlToSpell 0x60ad60); nonneg ecx=idx-3; edx=result as before"),
    (0x60bb8f, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x60bb97, "b856555555f7e98bf2c1ee1f03f2", "8bd1c1fa028bf290909090909090", "esi=(sel-3)/4 (dialog 8 [0x198]); nonneg ecx=idx-3; edx=result as before"),
    (0x60bc76, "83f80c", "83f80f", "upper bound of control index"),
    (0x60bc7e, "b856555555f7e98bc2c1e81f03c2", "8bd1c1fa028bc290909090909090", "eax=(idx-3)/4 (drop from magic dlg); nonneg ecx=idx-3; edx=result as before"),
    (0x60edbf, "83f80c", "83f80f", "upper bound of control index"),
    (0x60edc7, "b856555555f7e98b4d24518bc2c1e81f6a0003c2", "8bd1c1fa028bc28b4d24516a0090909090909090", "eax=(idx-3)/4, keeps mov ecx,[ebp+24]/push ecx/push 0; nonneg ecx=idx-3; edx=result as before"),
    (0x65551a, "83f80c", "83f80f", "upper bound of control index"),
    (0x655522, "b856555555f7e98bc2c1e81f03c2", "8bd1c1fa028bc290909090909090", "eax=(idx-3)/4 (X inventory drop); nonneg ecx=idx-3; edx=result as before"),
    (0x6561a4, "83f80c", "83f80f", "upper bound of control index"),
    (0x6561ad, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x656234, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x65623d, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x6562de, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x6562eb, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x656330, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x65633d, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x65636f, "83ff0c", "83ff0f", "upper bound of control index"),
    (0x656377, "b856555555f7e98bfac1ef1f03fa", "8bd1c1fa028bfa90909090909090", "edi=(idx-3)/4 (X drop); nonneg ecx=idx-3; edx=result as before"),
    (0x6563af, "83fe0c", "83fe0f", "upper bound of control index"),
    (0x6563b8, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x656957, "8d044a", "8d048a", "ecx=s+1: eax=k+4(s+1)"),
    (0x65695b, "03c1", "4890", "dec eax -> k+4s+3 (ecx dead afterwards)"),
    (0x656967, "83fa02", "83fa03", "k <= 3"),
    (0x656eca, "83ff0c", "83ff0f", "upper bound of control index"),
    (0x656ee7, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x656fcf, "83ff0c", "83ff0f", "upper bound of control index"),
    (0x656fec, "b903000000", "b904000000", "divisor for idiv (quot=spell, rem=k)"),
    (0x658fce, "83f80c", "83f80f", "upper bound of control index"),
    (0x658fd6, "b856555555f7e98b4d248bc2c1e81f03c2", "8bd1c1fa028bc28b4d2490909090909090", "eax=(idx-3)/4, keeps mov ecx,[ebp+24]; nonneg ecx=idx-3; edx=result as before"),
    (0x664009, "83fe03", "83fe04", "AddMagicCard path 0x663ee0: esi=[rec+0x1C]")
]

def text_map(data):
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    if data[pe:pe + 4] != b'PE\0\0':
        raise SystemExit('not a PE file')
    nsec = struct.unpack_from('<H', data, pe + 6)[0]
    optsz = struct.unpack_from('<H', data, pe + 20)[0]
    base = struct.unpack_from('<I', data, pe + 52)[0]
    for i in range(nsec):
        name, vsz, va, rsz, raw = struct.unpack_from('<8sIIII', data, pe + 24 + optsz + 40 * i)
        if name.rstrip(b'\0') == b'.text':
            return base + va, raw, min(vsz, rsz)
    raise SystemExit('no .text section')

def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    if os.path.exists(dst):
        if os.path.samefile(src, dst):
            raise SystemExit('refusing: output is the input file')
        raise SystemExit('refusing: output file already exists: ' + dst)
    data = bytearray(open(src, 'rb').read())
    tva, traw, tsize = text_map(data)
    if (tva, traw) != (0x401000, 0x400):
        raise SystemExit('unexpected .text layout %#x/%#x - wrong exe?' % (tva, traw))
    bad = []
    already = 0
    for va, ob, nb, note in PATCHES:
        off = va - tva + traw
        o, n = bytes.fromhex(ob), bytes.fromhex(nb)
        assert len(o) == len(n) and va - tva + len(o) <= tsize
        cur = bytes(data[off:off + len(o)])
        if cur == n:
            already += 1
        elif cur != o:
            bad.append('  %#x (file %#x): expected %s, found %s' % (va, off, ob, cur.hex()))
    if already == len(PATCHES):
        raise SystemExit('input is already fully patched; nothing written')
    if bad or already:
        raise SystemExit('original bytes mismatch (%d sites, %d already patched) - nothing written:\n%s'
                         % (len(bad), already, '\n'.join(bad)))
    for va, ob, nb, note in PATCHES:
        off = va - tva + traw
        data[off:off + len(ob) // 2] = bytes.fromhex(nb)
        print('%#08x  file %#08x  %-40s -> %-40s %s' % (va, off, ob, nb, note))
    with open(dst, 'xb') as f:
        f.write(data)
    print('%d patches applied, written %s' % (len(PATCHES), dst))

if __name__ == '__main__':
    main()
