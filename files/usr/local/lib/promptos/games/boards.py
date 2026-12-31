"""Chess, checkers and the maze. Each game is a generator: it yields text to show and receives what the player typed."""
import re, time

FILES = "abcdefgh"
sq = lambda i: FILES[i % 8] + str(8 - i // 8)
at = lambda t: FILES.index(t[0]) + 8 * (8 - int(t[1]))

# ---------------------------------------------------------------- chess
# A position is (board of 64 characters from a8 to h1, white to move, castling rights, en passant square or None).
START = ("rnbqkbnrpppppppp" + "." * 32 + "PPPPPPPPRNBQKBNR", True, "KQkq", None)
STEPS = {"n": [(1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)], "b": [(1, 1), (1, -1), (-1, 1), (-1, -1)], "r": [(1, 0), (-1, 0), (0, 1), (0, -1)]}
STEPS["q"] = STEPS["k"] = STEPS["b"] + STEPS["r"]
WORTH = {"p": 100, "n": 320, "b": 330, "r": 500, "q": 900, "k": 0}


def attacked(b, i, by_white):
    x, y = i % 8, i // 8
    side = (lambda c: c.isupper()) if by_white else (lambda c: c.islower())
    for dx in (-1, 1):
        yy = y + (1 if by_white else -1)
        if 0 <= x + dx < 8 and 0 <= yy < 8 and b[yy * 8 + x + dx] == ("P" if by_white else "p"):
            return True
    for kind, far in (("n", False), ("k", False), ("b", True), ("r", True)):
        for dx, dy in STEPS[kind]:
            u, v = x + dx, y + dy
            while 0 <= u < 8 and 0 <= v < 8:
                c = b[v * 8 + u]
                if c != ".":
                    if side(c) and (c.lower() == kind or far and c.lower() == "q"):
                        return True
                    break
                if not far:
                    break
                u, v = u + dx, v + dy
    return False


def pseudo(pos):
    b, white, castle, ep = pos
    for i, c in enumerate(b):
        if c == "." or c.isupper() != white:
            continue
        x, y, k = i % 8, i // 8, c.lower()
        if k == "p":
            d = -1 if white else 1
            to = []
            if b[i + 8 * d] == ".":
                to.append(i + 8 * d)
                if y == (6 if white else 1) and b[i + 16 * d] == ".":
                    to.append(i + 16 * d)
            for dx in (-1, 1):
                if 0 <= x + dx < 8:
                    j = i + 8 * d + dx
                    if j == ep or b[j] != "." and b[j].isupper() != white:
                        to.append(j)
            for j in to:
                for q in ("qrbn" if j // 8 in (0, 7) else [""]):
                    yield i, j, q
            continue
        for dx, dy in STEPS[k]:
            u, v = x + dx, y + dy
            while 0 <= u < 8 and 0 <= v < 8:
                j = v * 8 + u
                if b[j] == "." or b[j].isupper() != white:
                    yield i, j, ""
                if b[j] != "." or k in "nk":
                    break
                u, v = u + dx, v + dy
        if k == "k":
            if ("K" if white else "k") in castle and b[i + 1:i + 3] == ".." and not any(attacked(b, i + n, not white) for n in (0, 1, 2)):
                yield i, i + 2, ""
            if ("Q" if white else "q") in castle and b[i - 3:i] == "..." and not any(attacked(b, i - n, not white) for n in (0, 1, 2)):
                yield i, i - 2, ""


def move(pos, m):
    b, white, castle, ep = pos
    i, j, q = m
    n, c = list(b), b[i]
    n[i], n[j] = ".", (q.upper() if white else q) if q else c
    if c in "Pp":
        if j == ep:
            n[j + (8 if white else -8)] = "."
        ep = (i + j) // 2 if abs(i - j) == 16 else None
    else:
        ep = None
        if c in "Kk" and abs(i - j) == 2:
            a, z = (i + 3, i + 1) if j > i else (i - 4, i - 1)
            n[z], n[a] = n[a], "."
    if castle:
        for s, f in ((60, "KQ"), (4, "kq"), (63, "K"), (56, "Q"), (7, "k"), (0, "q")):
            if s in (i, j):
                castle = "".join(x for x in castle if x not in f)
    return "".join(n), not white, castle, ep


def in_check(pos, white):
    return attacked(pos[0], pos[0].index("K" if white else "k"), not white)


def legal(pos):
    return [m for m in pseudo(pos) if not in_check(move(pos, m), pos[1])]


def value(pos):
    """How good the position is for the side to move."""
    s = 0
    for i, c in enumerate(pos[0]):
        if c != ".":
            x, y, k = i % 8, i // 8, c.lower()
            up = 7 - y if c.isupper() else y
            mid = 3.5 - max(abs(x - 3.5), abs(y - 3.5))
            v = WORTH[k] + (up * 6 + mid * 6 if k == "p" else mid * 9 if k in "nb" else mid * 2 if k == "q" else -mid * 12 if k == "k" else 0)
            s += v if c.isupper() else -v
    return s if pos[1] else -s


class Late(Exception):
    pass


def search(pos, depth, lo, hi, until):
    if time.monotonic() > until:
        raise Late
    b = pos[0]
    quiet = depth <= 0
    if quiet:
        v = value(pos)
        if v >= hi or depth < -4:
            return v
        lo = max(lo, v)
    gain = lambda m: WORTH[b[m[1]].lower()] * 10 - WORTH[b[m[0]].lower()] if b[m[1]] != "." else 900 if m[2] == "q" else -9999
    any_legal = False
    for m in sorted(pseudo(pos), key=gain, reverse=True):
        if quiet and b[m[1]] == "." and m[2] != "q":
            break
        n = move(pos, m)
        if in_check(n, pos[1]):
            continue
        any_legal = True
        v = -search(n, depth - 1, -hi, -lo, until)
        if v > lo:
            lo = v
            if lo >= hi:
                break
    if not any_legal and not quiet:
        return -99999 - depth if in_check(pos, pos[1]) else 0
    return lo


def think(pos, seconds, r):
    moves, until = legal(pos), time.monotonic() + seconds
    r.shuffle(moves)
    best = moves[0]
    try:
        for depth in range(1, 6):
            scored, lo = [], -10 ** 6
            for m in [best] + [x for x in moves if x != best]:
                v = -search(move(pos, m), depth - 1, -10 ** 6, -lo, until)
                scored.append((v, m))
                lo = max(lo, v)
            best = max(scored, key=lambda x: x[0])[1]
    except Late:
        pass
    return best


def grid(cell):
    rows = [f"  {8 - y}  " + " ".join(cell(y * 8 + x) for x in range(8)) for y in range(8)]
    return "\n".join(rows) + "\n     " + " ".join(FILES)


def read_move(text, moves, b):
    """Understands e2e4, e7e8q, Nf3, exd5 and O-O."""
    t = text.strip().replace("0", "O").rstrip("+#!?")
    if t.upper().replace("-", "") in ("OO", "OOO"):
        k = 2 if len(t.replace("-", "")) == 2 else -2
        return next((m for m in moves if b[m[0]] in "Kk" and m[1] - m[0] == k), None)
    f = re.fullmatch(r"([a-h][1-8])[ -]?([a-h][1-8])=?([qrbn]?)", t.lower())
    if f:
        hits = [m for m in moves if m[:2] == (at(f[1]), at(f[2])) and m[2] == (f[3] or m[2] and "q")]
        return hits[0] if hits else None
    f = re.fullmatch(r"([KQRBN]?)([a-h]?)([1-8]?)x?([a-h][1-8])=?([QRBNqrbn]?)", t)
    if f:
        hits = [m for m in moves if b[m[0]].upper() == (f[1] or "P") and m[1] == at(f[4]) and (not f[2] or sq(m[0])[0] == f[2]) and (not f[3] or sq(m[0])[1] == f[3]) and m[2] == (f[5].lower() or m[2] and "q")]
        return hits[0] if len(hits) == 1 else None


def chess(r, seconds=1.0):
    """You are white, the capital letters. Type moves like e2e4, Nf3 or O-O. A pawn that reaches the far side becomes a queen unless you add r, b or n. 'moves' lists what is possible."""
    pos, out, seen, slow = START, "", {}, 0
    while True:
        moves = legal(pos)
        key = pos
        seen[key] = seen.get(key, 0) + 1
        board = grid(lambda i: pos[0][i] if pos[0][i] != "." else "·" if (i % 8 + i // 8) % 2 == 0 else ":")
        if not moves:
            if in_check(pos, pos[1]):
                return f"{out}{board}\nCheckmate. " + ("The machine wins." if pos[1] else "You win. It replays the game twice, looking for the moment.")
            return f"{out}{board}\nStalemate. Nobody wins."
        if seen[key] >= 3 or slow >= 100 or not pos[0].replace(".", "").strip("Kk"):
            return f"{out}{board}\nA draw. Nobody can make progress."
        if pos[1]:
            text = f"{out}{board}\n{'Check! ' if in_check(pos, True) else ''}Your move?"
            while True:
                a = yield text
                m = read_move(a, moves, pos[0])
                if m:
                    break
                text = "Possible: " + " ".join(sorted(sq(x[0]) + sq(x[1]) + x[2] for x in moves)) if a.lower().strip() == "moves" else "That is not a legal move. Try something like e2e4, or type 'moves'."
            out = ""
        else:
            m = think(pos, seconds, r)
            out = f"The machine plays {sq(m[0])}{sq(m[1])}{m[2]}.\n"
        slow = 0 if pos[0][m[0]] in "Pp" or pos[0][m[1]] != "." else slow + 1
        pos = move(pos, m)


# ---------------------------------------------------------------- checkers
def jumps(b, i, c):
    """Every full chain of jumps for the piece c on square i."""
    x, y, found = i % 8, i // 8, []
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        if c == "x" and dy > 0 or c == "o" and dy < 0:
            continue
        u, v = x + 2 * dx, y + 2 * dy
        if 0 <= u < 8 and 0 <= v < 8:
            mid, to = (y + dy) * 8 + x + dx, v * 8 + u
            if b[to] == "." and b[mid] != "." and b[mid].lower() != c.lower():
                n = list(b)
                n[i], n[mid], n[to] = ".", ".", c
                crowned = c.islower() and v == (0 if c == "x" else 7)
                more = [] if crowned else jumps("".join(n), to, c)
                found += [[i] + p for p in more] or [[i, to]]
    return found


def options(b, me):
    """Legal moves as paths of squares. Jumping is compulsory."""
    mine = [i for i, c in enumerate(b) if c.lower() == me]
    take = [p for i in mine for p in jumps(b, i, b[i])]
    if take:
        return take
    out = []
    for i in mine:
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            u, v = i % 8 + dx, i // 8 + dy
            if 0 <= u < 8 and 0 <= v < 8 and b[v * 8 + u] == "." and not (b[i] == "x" and dy > 0 or b[i] == "o" and dy < 0):
                out.append([i, v * 8 + u])
    return out


def slide(b, path):
    n = list(b)
    c = n[path[0]]
    for i, j in zip(path, path[1:]):
        n[i] = "."
        if abs(i // 8 - j // 8) == 2:
            n[(i // 8 + j // 8) // 2 * 8 + (i % 8 + j % 8) // 2] = "."
    end = path[-1]
    n[end] = c.upper() if end // 8 == (0 if c == "x" else 7) else c
    return "".join(n)


def judge(b, me, depth, lo, hi):
    moves = options(b, me)
    if not moves:
        return -1000 - depth
    if depth <= 0 and abs(moves[0][0] // 8 - moves[0][1] // 8) == 1 or depth < -6:
        return sum((3 if c.islower() else 5) * (1 if c.lower() == me else -1) + 0.05 * (3.5 - abs(i % 8 - 3.5)) * (1 if c.lower() == me else -1) for i, c in enumerate(b) if c != ".")
    for p in moves:
        lo = max(lo, -judge(slide(b, p), "o" if me == "x" else "x", depth - 1, -hi, -lo))
        if lo >= hi:
            break
    return lo


def checkers(r):
    """You are x and move up the board; o is the machine. X and O are kings, which also move backwards. If you can jump you must.
Type the squares, like c3 d4. For several jumps name each landing: c3 e5 g7."""
    b = "".join("." if (i + i // 8) % 2 == 0 else "o" if i < 24 else "x" if i >= 40 else "." for i in range(64))
    out, still = "", 0
    while still < 80:
        board = grid(lambda i: b[i] if b[i] != "." else " " if (i + i // 8) % 2 == 0 else "·")
        moves = options(b, "x")
        if not moves:
            return f"{out}{board}\nYou have no move left. The machine wins."
        text = f"{out}{board}\n{'You must jump. ' if abs(moves[0][0] - moves[0][1]) > 9 else ''}Your move?"
        while True:
            w = re.findall(r"[a-h][1-8]", (yield text).lower())
            path = [at(x) for x in w]
            if path in moves:
                break
            text = "Possible: " + ", ".join(" ".join(map(sq, p)) for p in moves)
        n = slide(b, path)
        still = still + 1 if n.count(".") == b.count(".") else 0
        b, moves = n, options(n, "o")
        if not moves:
            return grid(lambda i: b[i] if b[i] != "." else " ") + "\nThe machine cannot move. You win."
        r.shuffle(moves)
        p = max(moves, key=lambda p: -judge(slide(b, p), "x", 3, -9999, 9999))
        n = slide(b, p)
        still = 0 if n.count(".") != b.count(".") else still
        b, out = n, f"The machine plays {' '.join(map(sq, p))}.\n"
    return out + "Eighty moves without a capture. Call it a draw."


# ---------------------------------------------------------------- maze
def maze(r, w=13, h=7):
    """Find the key (k), then the gate (G), before the lamp burns out. You only see what you have walked past.
Type n, e, s or w, and as many at once as you like: nnee."""
    way = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}
    open_, todo, seen = set(), [(0, 0)], {(0, 0)}
    while todo:
        x, y = todo[-1]
        near = [(x + a, y + b) for a, b in way.values() if 0 <= x + a < w and 0 <= y + b < h and (x + a, y + b) not in seen]
        if near:
            n = r.choice(near)
            open_.add(frozenset(((x, y), n)))
            seen.add(n)
            todo.append(n)
        else:
            todo.pop()
    for _ in range(8):  # a few loops, so there is more than one way round
        x, y = r.randrange(w - 1), r.randrange(h)
        open_.add(frozenset(((x, y), (x + 1, y))))
    me, gate = (0, h - 1), (w - 1, 0)
    key = r.choice([(x, y) for x in range(w) for y in range(h) if abs(x - me[0]) + abs(y - me[1]) > 6 and (x, y) != gate])
    oil, has, known, out = 170, False, set(), ""

    def look():
        known.add(me)
        for a, b in way.values():  # light falls down straight passages
            x, y = me
            while frozenset(((x, y), (x + a, y + b))) in open_:
                x, y = x + a, y + b
                known.add((x, y))

    def draw():
        rows = [[" "] * (2 * w + 1) for _ in range(2 * h + 1)]
        for x, y in known:
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    wall = a and b or (a or b) and frozenset(((x, y), (x + a, y + b))) not in open_
                    if wall:
                        rows[2 * y + 1 + b][2 * x + 1 + a] = "#"
            rows[2 * y + 1][2 * x + 1] = "@" if (x, y) == me else "k" if (x, y) == key and not has else "G" if (x, y) == gate else "·"
        return "\n".join("  " + "".join(row).rstrip() for row in rows)
    look()
    while oil > 0:
        a = (yield f"{out}{draw()}\nLamp oil {oil}{'   you have the key' if has else ''}\nWhich way?").lower()
        out = ""
        steps = [c for c in a if c in way]
        if not steps or re.sub(r"[nesw ,]", "", a):
            out = "Use n, e, s and w.\n"
            continue
        for c in steps:
            n = (me[0] + way[c][0], me[1] + way[c][1])
            if frozenset((me, n)) not in open_:
                out += "A wall.\n"
                break
            me, oil = n, oil - 1
            look()
            if me == key and not has:
                has, out = True, out + "You pick up a cold iron key.\n"
            if me == gate:
                if has:
                    return f"{draw()}\nThe key turns. Outside it is already light. Oil left: {oil}."
                out += "The gate is locked.\n"
                break
            if oil <= 0:
                break
    return "The lamp goes out. You sit down and wait for someone who knows the way."
