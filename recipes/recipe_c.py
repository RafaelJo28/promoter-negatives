"""Recipe C: pair-preserving block shuffle.

Each window is cut into blocks of about 100 letters. Inside every block the letters are
shuffled with the Altschul-Erickson Eulerian-path algorithm, which keeps all 16
neighbouring-letter-pair counts and the first and last letter of the block. The lowercase
(repeat) mask of the original window is kept in place.
"""
from collections import defaultdict

def block_bounds(length, block_size=100):
    """Block edges that pair up exactly into the three matching zones.

    The leftover letters go to the middle block rather than the last one, so that
    every zone boundary is also a block boundary. That is what keeps pair counts
    inside a zone identical to the source apart from its single block junction.
    For length 601 and block_size 100 this gives the six blocks of the proposal:
    0-100, 100-200, 200-300, 300-401, 401-501, 501-601.
    """
    n_blocks = max(1, length // block_size)
    middle = n_blocks // 2
    remainder = length - n_blocks * block_size
    bounds, start = [], 0
    for i in range(n_blocks):
        size = block_size + (remainder if i == middle else 0)
        bounds.append((start, start + size))
        start += size
    return bounds

def _reaches(v, last, last_exit):
    cur = v
    for _ in range(len(last_exit) + 1):
        if cur == last:
            return True
        cur = last_exit.get(cur)
        if cur is None:
            return False
    return cur == last

def eulerian_shuffle(seq, rng):
    """Uniform random sequence with the same first letter and the same pair counts as seq."""
    n = len(seq)
    if n < 3:
        return seq
    last = seq[-1]
    edges = defaultdict(list)  # letter -> list of letters that follow it
    for a, b in zip(seq, seq[1:]):
        edges[a].append(b)
    verts = [v for v in edges if v != last]
    while True:  # last-exit edges must form a tree pointing at the last letter
        last_exit = {v: rng.choice(edges[v]) for v in verts}
        if all(_reaches(v, last, last_exit) for v in verts):
            break
    out = {}
    for v, nxt in edges.items():
        lst = list(nxt)
        if v in last_exit:
            lst.remove(last_exit[v])
            rng.shuffle(lst)
            lst.append(last_exit[v])
        else:
            rng.shuffle(lst)
        out[v] = iter(lst)
    cur = seq[0]
    res = [cur]
    for _ in range(n - 1):
        cur = next(out[cur])
        res.append(cur)
    return "".join(res)

def make_negative(window, rng, block_size=100):
    """Recipe C negative for one case-preserving window."""
    upper = window.upper()
    shuffled = "".join(
        eulerian_shuffle(upper[a:b], rng) for a, b in block_bounds(len(window), block_size)
    )
    return "".join(ch.lower() if orig.islower() else ch for ch, orig in zip(shuffled, window))
