"""Plays a game through `arcade` with random keys, then goes back to random pictures, and compares
each with the first time. Also plays on from the past with the same keys, which has to give the same game.

usage: rewind_test.py [PICTURES] [JUMPS] [SEED], while `arcade PROGRAM [DATA]` runs
"""
import hashlib
import random
import sys
import time
import urllib.request

COUNT, JUMPS, SEED = (int(it) for it in (sys.argv[1:] + ["1000", "100", "1"][len(sys.argv) - 1 :]))


def get(path):
    before = time.perf_counter()
    with urllib.request.urlopen("http://127.0.0.1:8060" + path) as reply:
        body = reply.read()
        return hashlib.sha256(body).hexdigest(), time.perf_counter() - before, reply.headers.get("Picture")


def times(name, all_times):
    all_times.sort()
    pick = lambda share: all_times[min(len(all_times) - 1, int(len(all_times) * share))] * 1000
    print(f"{name}: median {pick(0.5):.1f} ms, 99% within {pick(0.99):.1f} ms, worst {all_times[-1] * 1000:.1f} ms")


chance = random.Random(SEED)
get("/restart")
keys, held = [], 0
for i in range(COUNT):
    if i % 7 == 0:
        held = sum(1 << chance.randrange(21) for _ in range(1)) if chance.random() < 0.8 else 0
        if held in (1 << 10, 1 << 12):  # Escape and Y could quit the game.
            held = 1 << 9
    keys.append(held)
first = [get(f"/frame?keys={it}") for it in keys]
print(f"{COUNT} pictures, {len({it[0] for it in first})} of them different, {first[-1][2]}")
game = hashlib.sha256("".join(it[0] for it in first).encode()).hexdigest()
print(f"all of them together: {game[:16]}")
times("playing", [it[1] for it in first])

wrong, back = 0, []
for _ in range(JUMPS):
    to = chance.randrange(1, COUNT + 1)
    got = get(f"/go?to={to}")
    back.append(got[1])
    wrong += got[0] != first[to - 1][0]
print(f"{JUMPS} jumps to a past picture, {wrong} differ")
times("going back", back)

to = COUNT // 2
get(f"/go?to={to}")
again = [get(f"/frame?keys={it}")[0] for it in keys[to:]]
wrong_again = sum(a != b[0] for a, b in zip(again, first[to:]))
print(f"{len(again)} pictures played again from the middle, {wrong_again} differ")
sys.exit(wrong + wrong_again > 0)
