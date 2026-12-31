"""Card games. Each game is a generator: it yields text to show and receives what the player typed."""
import itertools

SUITS = "CDHS"
NAMES = {1: "A", 11: "J", 12: "Q", 13: "K", 14: "A"}
name = lambda c: NAMES.get(c[0], str(c[0])) + c[1]
show = lambda cs: " ".join(map(name, cs))
tidy = lambda cs: sorted(cs, key=lambda c: (SUITS.index(c[1]), c[0]))


def deck(r, low_ace=False):
    d = [(n, s) for s in SUITS for n in (range(1, 14) if low_ace else range(2, 15))]
    r.shuffle(d)
    return d


def find(text, cards):
    """The card the player named, if it is one of these."""
    t = text.upper().replace(" ", "").replace("T", "10") if text else ""
    return next((c for c in cards if name(c) == t), None)


def ask_card(text, cards):
    """Ask until the player names one of these cards."""
    while True:
        c = find((yield text), cards)
        if c:
            return c
        text = "You can play: " + show(tidy(cards))


# ---------------------------------------------------------------- blackjack
def total(h):
    n = sum(min(c[0], 10) if c[0] < 14 else 11 for c in h)
    for c in h:
        if n > 21 and c[0] == 14:
            n -= 10
    return n


def blackjack(r):
    """Get closer to 21 than the dealer without going over. Face cards are 10, aces 1 or 11. Type a bet, then hit, stand or double."""
    chips, out = 100, ""
    while 0 < chips < 300:
        a = yield f"{out}You have {chips} chips. 300 closes the table. Your bet?"
        out = ""
        if not a.strip().isdigit() or not 1 <= int(a) <= chips:
            out = f"A number from 1 to {chips}.\n"
            continue
        bet, d = int(a), deck(r)
        me, it = [d.pop(), d.pop()], [d.pop(), d.pop()]
        natural = total(me) == 21
        while total(me) < 21:
            a = (yield f"{out}Dealer: {name(it[0])} ??\nYou:    {show(me)}  ({total(me)})\nhit, stand" + (" or double?" if len(me) == 2 and bet * 2 <= chips else "?")).lower().strip()
            out = ""
            if a[:1] == "h":
                me.append(d.pop())
            elif a[:1] == "d" and len(me) == 2 and bet * 2 <= chips:
                bet *= 2
                me.append(d.pop())
                break
            elif a[:1] == "s":
                break
            else:
                out = "Say hit, stand or double.\n"
        if total(me) <= 21 and not natural:
            while total(it) < 17:
                it.append(d.pop())
        m, t = total(me), total(it)
        if m > 21:
            won, say = -bet, "Over 21. You lose."
        elif natural and t != 21:
            won, say = bet * 3 // 2, "Blackjack!"
        elif t > 21 or m > t:
            won, say = bet, "You win."
        else:
            won, say = (0, "A tie.") if m == t else (-bet, "The dealer wins.")
        chips += won
        out = f"Dealer: {show(it)}  ({t})\nYou:    {show(me)}  ({m})\n{say}\n\n"
    return out + ("You broke the bank. The dealer shakes your hand." if chips else "Out of chips. The dealer gives you a mint.")


# ---------------------------------------------------------------- gin rummy
def melds(hand):
    """The least deadwood this hand can have, and the melds that give it."""
    if not hand:
        return 0, []
    hand = sorted(hand)
    c, rest = hand[0], hand[1:]
    n, m = melds(rest)
    best = (n + min(c[0], 10), m)
    same = [x for x in rest if x[0] == c[0]]
    groups = [g for k in (2, 3) for g in itertools.combinations(same, k)]
    run = []
    while (c[0] + len(run) + 1, c[1]) in rest:
        run.append((c[0] + len(run) + 1, c[1]))
        if len(run) >= 2:
            groups.append(tuple(run))
    for g in groups:
        n, m = melds([x for x in rest if x not in g])
        if n < best[0]:
            best = (n, m + [(c,) + g])
    return best


def lay_off(cards, sets):
    """Add loose cards to the knocker's melds; returns what is left."""
    sets, left, moved = [list(s) for s in sets], list(cards), True
    while moved:
        moved = False
        for c in left:
            for s in sets:
                if s[0][0] == s[1][0]:
                    fits = c[0] == s[0][0]
                else:
                    fits = c[1] == s[0][1] and c[0] in (min(s)[0] - 1, max(s)[0] + 1)
                if fits:
                    s.append(c)
                    left.remove(c)
                    moved = True
                    break
            if moved:
                break
    return left


def gin_rummy(r):
    """Make sets (7C 7D 7H) and runs (4S 5S 6S). Cards outside them are deadwood. Draw from the stock or the pile, then discard.
With 10 or less deadwood you may knock: add 'knock' after the discard, like '9H knock'. No deadwood is gin. First to 100."""
    score, out, turn = [0, 0], "", 0
    worth = lambda cs: sum(min(c[0], 10) for c in cs)
    while max(score) < 100:
        d = deck(r, True)
        hands, pile, end = [[d.pop() for _ in range(10)] for _ in "ab"], [d.pop()], None
        who, turn = turn, 1 - turn
        while len(d) > 2 and end is None:
            h = hands[who]
            if who == 0:
                while True:
                    n, m = melds(h)
                    a = (yield f"{out}You {score[0]}, machine {score[1]}\nPile: {name(pile[-1])}\nHand: {show(tidy(h))}\nMelds: {' | '.join(show(x) for x in m) or 'none'}   deadwood {n}\nstock or pile?").lower().strip()
                    out = ""
                    if a[:1] in ("s", "p") and a:
                        break
                    out = "Say stock or pile.\n"
                h.append(pile.pop() if a[0] == "p" else d.pop())
                got = h[-1]
                text = f"You drew {name(got)}.\nHand: {show(tidy(h))}\nDiscard which? Add 'knock' to knock."
                while True:
                    w = (yield text).split()
                    c, knock = find(w[0] if w else "", h), len(w) > 1 and w[1].lower().startswith("k")
                    if not c:
                        text = "Name a card from your hand, like 9H."
                    elif a[0] == "p" and c == got:
                        text = "You cannot put back the card you just took from the pile."
                    elif knock and melds([x for x in h if x != c])[0] > 10:
                        text = "You need 10 or less deadwood to knock."
                    else:
                        break
            else:
                take = melds(h + [pile[-1]])[0]
                take = min(melds([x for x in h + [pile[-1]] if x != y])[0] for y in h) < melds(h)[0] - 2
                got = pile.pop() if take else d.pop()
                h.append(got)
                c = min((x for x in h if not (take and x == got)), key=lambda x: (melds([y for y in h if y != x])[0], -x[0]))
                n = melds([x for x in h if x != c])[0]
                knock = n <= 6 or n <= 10 and len(d) < 16
                out += f"The machine took {'the ' + name(got) if take else 'from the stock'} and threw {name(c)}.\n"
            h.remove(c)
            pile.append(c)
            if knock or melds(h)[0] == 0:
                end = who
            who = 1 - who
        if end is None:
            out += "The stock ran out. Nobody scores.\n\n"
            continue
        n, m = melds(hands[end])
        other = hands[1 - end]
        n2, m2 = melds(other)
        loose = [c for c in other if not any(c in x for x in m2)]
        if n:
            loose = lay_off(loose, m)
        n2 = worth(loose)
        you = "You" if end == 0 else "The machine"
        if n == 0:
            win, pts, say = end, 25 + n2, f"{you} went gin!"
        elif n2 <= n:
            win, pts, say = 1 - end, 25 + n - n2, f"{you} knocked with {n}, but was undercut by {n2}."
        else:
            win, pts, say = end, n2 - n, f"{you} knocked with {n} against {n2}."
        score[win] += pts
        out += f"Your hand:     {show(tidy(hands[0]))}\nMachine's hand: {show(tidy(hands[1]))}\n{say} {pts} points to {'you' if win == 0 else 'the machine'}.\n\n"
    return out + f"Final: you {score[0]}, machine {score[1]}. " + ("Well played." if score[0] > score[1] else "Another night, perhaps.")


# ---------------------------------------------------------------- tricks (hearts and bridge)
def winner(trick, trump=None):
    """trick: [(player, card)]. Who takes it."""
    lead = trick[0][1][1]
    return max(trick, key=lambda x: (x[1][1] == trump, x[1][1] == lead, x[1][0]))[0]


def hearts(r):
    """Avoid points: each heart is 1, the queen of spades 13. Follow suit if you can. The highest card of the suit led takes the trick.
Take all 26 and everyone else gets them instead. First you pass three cards. Lowest score wins when someone reaches 50."""
    who, score, out, deal = ["You", "West", "North", "East"], [0] * 4, "", 0
    pts = lambda cs: sum(c[1] == "H" or 13 * (c == (12, "S")) for c in cs)
    while max(score) < 50:
        d = deck(r)
        hands = [d[i::4] for i in range(4)]
        step = (1, 3, 2, 0)[deal % 4]
        deal += 1
        if step:
            text = f"{out}Your hand: {show(tidy(hands[0]))}\nPass three cards to {who[step]}, like: QS KH 10D"
            while True:
                w = [find(x, hands[0]) for x in (yield text).replace(",", " ").split()]
                if len(w) == 3 and None not in w and len(set(w)) == 3:
                    break
                text = "Name three different cards from your hand."
            give = [w] + [sorted(h, key=lambda c: (c[1] == "S" and c[0] >= 12, c[0]))[-3:] for h in hands[1:]]
            for i in range(4):
                hands[i] = [c for c in hands[i] if c not in give[i]]
            for i in range(4):
                hands[(i + step) % 4] += give[i]
            out = f"You were passed {show(give[(4 - step) % 4])}.\n"
        lead, broken, taken = next(i for i in range(4) if (2, "C") in hands[i]), False, [[] for _ in range(4)]
        for n in range(13):
            trick = []
            for k in range(4):
                p = (lead + k) % 4
                h = hands[p]
                if trick:
                    ok = [c for c in h if c[1] == trick[0][1][1]] or h
                    if n == 0:
                        ok = [c for c in ok if not pts([c])] or ok
                elif n == 0:
                    ok = [(2, "C")]
                else:
                    ok = h if broken else [c for c in h if c[1] != "H"] or h
                if p == 0:
                    table = "  ".join(f"{who[q]} {name(c)}" for q, c in trick) or "You lead."
                    c = yield from ask_card(f"{out}Table: {table}\nYour hand: {show(tidy(h))}\nPlay?", ok)
                    out = ""
                elif not trick:
                    c = min(ok, key=lambda c: c[0])
                elif ok[0][1] == trick[0][1][1]:
                    top = max(c[0] for _, c in trick if c[1] == trick[0][1][1])
                    under = [c for c in ok if c[0] < top]
                    c = max(under) if under else max(ok) if len(trick) == 3 and not pts([x for _, x in trick]) and max(ok) != (12, "S") else min(ok)
                else:
                    c = max(ok, key=lambda c: (c == (12, "S"), c[1] == "H", c[0]))
                h.remove(c)
                trick.append((p, c))
                broken |= c[1] == "H"
            lead = winner(trick)
            taken[lead] += [c for _, c in trick]
            out += "  ".join(f"{who[q]} {name(c)}" for q, c in trick) + f"   -> {who[lead]}\n"
        got = [pts(t) for t in taken]
        if 26 in got:
            out += f"{who[got.index(26)]} took everything!\n"
            got = [0 if g == 26 else 26 for g in got]
        score = [a + b for a, b in zip(score, got)]
        out += "Score: " + ", ".join(f"{w} {s}" for w, s in zip(who, score)) + "\n\n"
    best = min(score)
    return out + ("You win. Hardly a scratch." if score[0] == best else f"{who[score.index(best)]} wins.")


STRAINS = "CDHSN"
SEATS = ["North", "East", "South", "West"]
hcp = lambda h: sum(max(0, c[0] - 10) for c in h)
length = lambda h, s: sum(c[1] == s for c in h)
call_name = lambda b: f"{b[0]}{'NT' if b[1] == 'N' else b[1]}"
higher = lambda a, b: b is None or (a[0], STRAINS.index(a[1])) > (b[0], STRAINS.index(b[1]))


def bot_bid(h, seat, calls, last):
    """A plain natural system: open with 12 points, support partner, stop at the right level."""
    p, mine = hcp(h), [b for s, b in calls if s == seat and isinstance(b, tuple)]
    partner = [b for s, b in calls if s == (seat + 2) % 4 and isinstance(b, tuple)]
    if len(mine) >= 2:
        return None
    suit = max("CDHS", key=lambda s: (length(h, s), STRAINS.index(s)))
    even = all(length(h, s) >= 2 for s in "CDHS")
    cheapest = lambda s: next((b for b in ((n, s) for n in range(1, 8)) if higher(b, last)), None)
    if partner:
        b, sure = partner[-1], 15 if partner[-1][1] == "N" else 12
        s = b[1] if b[1] == "N" or length(h, b[1]) >= 3 else suit if length(h, suit) >= 5 else "N"
        both = p + sure
        want = ({"N": 3, "S": 4, "H": 4}.get(s, 5 if both >= 28 else 3) if both >= 25 else 3 if both >= 22 and s != "N" else 2 if both >= 18 else 0)
        c = cheapest(s)
        return (want, s) if want and higher((want, s), last) else c if c and c[0] <= want else None
    if last is None:
        return (1, "N") if 15 <= p <= 17 and even else (1, suit) if p >= 12 else None
    c = cheapest(suit)
    return c if p >= 10 and length(h, suit) >= 5 and c and c[0] <= 2 and not mine else None


def bridge_score(level, strain, dbl, made):
    """Points for the declaring side, not vulnerable. made: tricks over or under the contract."""
    each = 20 if strain in "CD" else 30
    if made < 0:
        n = -made
        return -50 * n if dbl == 1 else -(100 + 200 * (min(n, 3) - 1) + 300 * max(0, n - 3)) * (dbl // 2)
    base = (level * each + 10 * (strain == "N")) * dbl
    over = made * (each if dbl == 1 else 50 * dbl)
    return base + over + (300 if base >= 100 else 50) + {6: 500, 7: 1000}.get(level, 0) + (0 if dbl == 1 else 25 * dbl)


def bridge(r):
    """You are South, North is your partner. First the auction: bid like 1H, 2NT or 3S, or say pass, double or redouble.
A bid of 1H promises 7 tricks (6 + 1) with hearts as trumps. Then play the cards, following suit if you can.
If your side declares, you play both your cards and North's. Four deals; points for making what was bid."""
    ours, out = 0, ""
    for deal in range(4):
        d = deck(r)
        hands = [d[i::4] for i in range(4)]
        calls, last, dbl, by, seat, passes = [], None, 1, None, deal, 0
        while passes < (3 if last else 4):
            if seat == 2:
                said = "  ".join(f"{SEATS[s]}: {call_name(b) if isinstance(b, tuple) else b}" for s, b in calls) or "You speak first."
                text = f"{out}DEAL {deal + 1} of 4   your side {ours:+}\nYour hand: {show(tidy(hands[2]))}   ({hcp(hands[2])} points)\n{said}\nYour call?"
                out = ""
                while True:
                    a = (yield text).upper().replace(" ", "").replace("NT", "N")
                    b = (int(a[0]), a[1]) if len(a) == 2 and a[0] in "1234567" and a[1] in STRAINS else None
                    if a in ("P", "PASS"):
                        call = "pass"
                    elif a in ("X", "DOUBLE") and last and by % 2 and dbl == 1:
                        call = "double"
                    elif a in ("XX", "REDOUBLE") and last and by % 2 == 0 and dbl == 2:
                        call = "redouble"
                    elif b and higher(b, last):
                        call = b
                    else:
                        text = f"Not possible now. Say pass, or bid higher than {call_name(last) if last else 'nothing'}, like {call_name((min(7, (last or (1,))[0] + bool(last)), 'S'))}."
                        continue
                    break
            else:
                call = bot_bid(hands[seat], seat, calls, last) or "pass"
            calls.append((seat, call))
            if call == "pass":
                passes += 1
            else:
                passes = 0
                if isinstance(call, tuple):
                    last, by, dbl = call, seat, 1
                else:
                    dbl *= 2
            seat = (seat + 1) % 4
        if not last:
            out += "Everybody passed.\n\n"
            continue
        level, strain = last
        declarer = next(s for s, b in calls if isinstance(b, tuple) and b[1] == strain and s % 2 == by % 2)
        dummy, trump = (declarer + 2) % 4, None if strain == "N" else strain
        mine = {0, 2} if declarer % 2 == 0 else {2}
        out += f"Contract: {call_name(last)}{' doubled' if dbl == 2 else ' redoubled' if dbl == 4 else ''} by {SEATS[declarer]}, who needs {level + 6} tricks.\n"
        lead, won = (declarer + 1) % 4, [0, 0]
        for n in range(13):
            trick = []
            for k in range(4):
                p = (lead + k) % 4
                h = hands[p]
                ok = [c for c in h if trick and c[1] == trick[0][1][1]] or h
                if p in mine:
                    t = "  ".join(f"{SEATS[q]} {name(c)}" for q, c in trick) or "Lead."
                    see = "" if n == 0 and not trick else f"{SEATS[dummy]} (on the table): {show(tidy(hands[dummy]))}\n" if dummy != 2 else f"North: {show(tidy(hands[0]))}\n"
                    c = yield from ask_card(f"{out}{see}Your hand: {show(tidy(hands[2]))}\nTricks: your side {won[0]}, theirs {won[1]}\nTable: {t}\nPlay from {'your hand' if p == 2 else 'NORTH'}?", ok)
                    out = ""
                elif not trick:
                    s = max("CDHS", key=lambda s: (length(h, s), s != trump))
                    c = max(x for x in h if x[1] == s)
                    c = c if c[0] >= 13 else min(x for x in h if x[1] == s)
                else:
                    w = winner(trick, trump)
                    beat = [c for c in ok if winner(trick + [(p, c)], trump) == p]
                    low = min(ok, key=lambda c: (c[1] == trump, c[0]))
                    c = low if not beat or w % 2 == p % 2 or k == 1 and max(beat)[0] < 13 else min(beat, key=lambda c: (c[1] == trump, c[0]))
                h.remove(c)
                trick.append((p, c))
            lead = winner(trick, trump)
            won[lead % 2] += 1
            out += "  ".join(f"{SEATS[q]} {name(c)}" for q, c in trick) + f"   -> {SEATS[lead]}\n"
        made = won[declarer % 2] - level - 6
        pts = bridge_score(level, strain, dbl, made)
        ours += pts if declarer % 2 == 0 else -pts
        out += f"{'Made' if made >= 0 else 'Down'} {'exactly' if made == 0 else abs(made)}. Your side: {pts if declarer % 2 == 0 else -pts:+}\n\n"
    return out + f"After four deals your side has {ours:+}. " + ("North nods at you. That is a lot, from North." if ours > 0 else "North says it was the cards.")


# ---------------------------------------------------------------- poker
KINDS = ["high card", "a pair", "two pairs", "three of a kind", "a straight", "a flush", "a full house", "four of a kind", "a straight flush"]


def rank(h):
    n = sorted((c[0] for c in h), reverse=True)
    groups = sorted(((n.count(x), x) for x in set(n)), reverse=True)
    shape, order = [g[0] for g in groups], [g[1] for g in groups]
    flush = len({c[1] for c in h}) == 1
    if n == [14, 5, 4, 3, 2]:
        order, straight = [5], True
    else:
        straight = len(shape) == 5 and n[0] - n[4] == 4
    k = (8 if straight and flush else 7 if shape[0] == 4 else 6 if shape == [3, 2] else 5 if flush else 4 if straight
         else 3 if shape[0] == 3 else 2 if shape[:2] == [2, 2] else 1 if shape[0] == 2 else 0)
    return k, order


def poker(r):
    """Five-card draw against the machine. Ante 5. Bet, change up to three cards, bet again. In each round: check, bet, call, raise or fold. A bet is 10."""
    chips, out, first = [100, 100], "", 0

    def betting(pot, h, bold):
        """One round. Returns (pot, who folded or None)."""
        nonlocal out
        who, owed, raises, quiet = first, 0, 0, 0
        while True:
            can = raises < 3 and chips[who] >= owed + 10 and chips[1 - who] >= 10
            if who == 0:
                opts = (["call", "fold"] if owed else ["check"]) + ((["raise"] if owed else ["bet"]) if can else [])
                a = ""
                while a not in opts:
                    t = (yield f"{out}Pot {pot}   you {chips[0]}   machine {chips[1]}\nYou hold {show(sorted(h[0]))}  ({KINDS[rank(h[0])[0]]})\n{', '.join(opts)}?").lower().strip()
                    a = next((o for o in opts if t and o.startswith(t)), "")
                    out = ""
            else:
                s = rank(h[1])[0] + rank(h[1])[1][0] / 15 + bold
                a = ("raise" if can and s > 2.2 else "call" if s > 0.95 or r.random() < 0.15 else "fold") if owed else ("bet" if can and s > 1.5 else "check")
                out += f"The machine {'folds' if a == 'fold' else a + 's'}.\n"
            if a == "fold":
                return pot, who
            put = owed + (10 if a in ("bet", "raise") else 0)
            chips[who] -= put
            pot += put
            if a in ("bet", "raise"):
                owed, raises = 10, raises + 1
            elif a == "call" or quiet:
                return pot, None
            else:
                quiet = 1
            who = 1 - who

    while min(chips) >= 5:
        d = deck(r)
        h, pot, bold = [[d.pop() for _ in range(5)] for _ in "ab"], 10, r.choice((-0.3, 0, 0, 0.8))
        chips = [c - 5 for c in chips]
        pot, folded = yield from betting(pot, h, bold)
        if folded is None:
            text = f"{out}You hold {show(sorted(h[0]))}. Change which cards, up to three? Enter 'none' to keep them."
            while True:
                a = (yield text).lower().replace(",", " ").split()
                w = [find(x, h[0]) for x in a if x != "none"]
                if a and None not in w and len(set(w)) == len(w) <= 3:
                    break
                text = "Name up to three of your cards, like: 4C 9D. Or say none."
            h[0] = [c for c in h[0] if c not in w] + [d.pop() for _ in w]
            n = [c[0] for c in h[1]]
            keep = h[1] if rank(h[1])[0] >= 4 else [c for c in h[1] if n.count(c[0]) > 1] or sorted(h[1])[-2:]
            out = f"The machine changes {5 - len(keep)}.\n"
            h[1] = keep + [d.pop() for _ in range(5 - len(keep))]
            pot, folded = yield from betting(pot, h, bold)
        if folded is None:
            a, b = rank(h[0]), rank(h[1])
            out += f"You show {show(sorted(h[0]))}, {KINDS[a[0]]}.\nThe machine shows {show(sorted(h[1]))}, {KINDS[b[0]]}.\n"
            win = None if a == b else 0 if a > b else 1
        else:
            win = 1 - folded
        if win is None:
            chips = [c + pot // 2 for c in chips]
            out += "Split pot.\n\n"
        else:
            chips[win] += pot
            out += f"{'You take' if win == 0 else 'The machine takes'} {pot}.\n\n"
        first = 1 - first
    return out + ("You cleaned it out. It asks for a rematch, politely." if chips[0] > chips[1] else "Your chips are gone. The machine stacks them by colour.")
