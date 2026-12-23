"""Types random commands into Linux, goes to random moments, and checks that each is exactly as it was.

usage: time_travel_test.py [STEPS]   (while `terminal` runs, with nobody else using it)

What is compared is all of the terminal's text, the clock, and how many instructions ran. The proof
covers registers and RAM too; this checks that the program which was built does what was proven.
"""

import random
import sys
import time
import urllib.request

COMMANDS = ["ls -l /bin", "ps", "echo $RANDOM", "date", "cat /proc/interrupts", "seq 1 200", "free",
            "echo $$ >> /tmp/log; cat /tmp/log", "find /etc", "sleep 1", "rm -rf /tmp/*", "uptime", "vi /etc/passwd\x1b:q"]


def ask(path):
    with urllib.request.urlopen("http://localhost:8070" + path) as reply:
        words = reply.headers["Computer"].split()
        return int(words[1]), int(words[2]), (words[3:], reply.read())


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    random.seed(1)
    ask("/go/0")
    ask("/run/0/0/")
    seen, position, checks, slowest, longest = {0: ask("/go/0")[2]}, 0, 0, 0, 0
    for _ in range(3):
        position, _, state = ask("/run/200/0/")
        seen[position] = state
    for _ in range(steps):
        if random.random() < 0.6:
            text = (random.choice(COMMANDS) + "\r").encode().hex() if random.random() < 0.5 else ""
            if random.random() < 0.97:
                position, _, state = ask(f"/go/{max(seen)}")
                assert state == seen[position], f"moment {position} is not what it was"
            # Going on from the past forgets what came later.
            seen = {at: it for at, it in seen.items() if at <= position}
            position, total, state = ask(f"/run/{random.randrange(1, 200)}/0/{text}")
            seen[position] = state
            longest = max(longest, position)
            assert total == position
        else:
            at = random.choice(list(seen))
            start = time.perf_counter()
            position, _, state = ask(f"/go/{at}")
            slowest = max(slowest, time.perf_counter() - start)
            assert position == at
            assert state == seen[at], f"moment {at} is not what it was"
            checks += 1
    print(f"{checks} moments were exactly as before, over {longest / 200:.0f} s of Linux. The slowest took {slowest:.2f} s.")


main()
