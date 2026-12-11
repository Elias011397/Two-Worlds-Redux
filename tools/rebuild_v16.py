"""Rebuild byte-exact EarthC source for chosen game scripts using TW1_EcoTool's decompiler.

usage: python rebuild_v16.py <ecotool_dir> <game_dir> <tools_dir> <out_dir> <script-name> [...]
"""
import os
import sys

eco_dir, game_dir, tools, out_dir = sys.argv[1:5]
wanted = {n.lower() for n in sys.argv[5:]}
sys.path.insert(0, eco_dir)
import ecocore  # noqa: E402

scripts, problems = ecocore.read_game(game_dir, with_mods=False)
for p in problems:
    print('problem:', p)
os.makedirs(out_dir, exist_ok=True)
for key, s in sorted(scripts.items()):
    if s.stem.lower() not in wanted:
        continue
    print(f'== {s.name} ({key}) from {s.layer}, {len(s.body)} bytes, debug={s.debug}', flush=True)
    r = ecocore.reconstruct(s, tools)
    print(f'   status={r["status"]} size={r.get("size")} msg={r.get("msg")}', flush=True)
    if r.get('text'):
        with open(os.path.join(out_dir, s.stem + '.ec'), 'w', encoding='latin-1', errors='replace') as f:
            f.write(r['text'])
