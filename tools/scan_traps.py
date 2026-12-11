import sys, re, collections
sys.path.insert(0, sys.argv[1])
from wdlib import Wd
w = Wd(sys.argv[2])
names = w.order
print('entries', len(names), collections.Counter(n.rsplit('.', 1)[-1].lower() for n in names).most_common(8))
lnds = [n for n in names if n.lower().endswith('.lnd')]
print('lnd files', len(lnds), lnds[:8], '...')
tot = collections.Counter(); per = {}
for n in lnds:
    data = w.read(n)
    c = collections.Counter(m.decode() for m in re.findall(rb'[A-Z][A-Z0-9_]*TRAP[A-Z0-9_]*', data))
    if c: per[n] = c; tot.update(c)
print('trap-like ids across maps:', tot.most_common(30))
for n, c in list(per.items())[:12]: print(' ', n, dict(c.most_common(5)))
