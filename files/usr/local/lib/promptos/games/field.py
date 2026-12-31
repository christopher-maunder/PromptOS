"""Strategy games in made-up places. Each game is a generator: it yields text to show and receives what the player typed."""
import math, re

words = lambda a: re.findall(r"[a-z0-9]+", a.lower())
bar = lambda n, top=10: "#" * max(0, min(top, n)) + "." * (top - max(0, min(top, n)))


def match(word, names):
    """The one name this word is the start of, or None."""
    hits = [n for n in names if word and n.lower().replace(" ", "").startswith(word)]
    return hits[0] if len(hits) == 1 else None


def dogfight(r):
    """Two aircraft, two hits each. climb beats dive, dive beats turn, turn beats climb. Winning a move improves your angle.
fire uses the guns: best when close, with a good angle. missile (you have 2): best at 3 to 6 km. close and open change the distance."""
    beats = {"climb": "dive", "dive": "turn", "turn": "climb"}
    dist, angle, me, it, shots, theirs, fuel, out, habit = 6, 0, 2, 2, 2, 2, 24, "", []
    acts = ["climb", "dive", "turn", "fire", "missile", "close", "open"]
    while fuel and me and it:
        a = yield f"{out}Distance {dist} km   angle {['very bad', 'bad', 'even', 'good', 'very good'][angle + 2]}   missiles {shots}   fuel {fuel}\nYou {'*' * me}   bandit {'*' * it}\n{', '.join(acts)}?"
        out, a = "", match((words(a) or [""])[0], acts)
        if not a or a == "missile" and not shots:
            out = "No missiles left.\n" if a else "Choose one of the moves.\n"
            continue
        fuel -= 1
        guess = max(set(habit[-6:]), key=habit[-6:].count) if habit and r.random() < 0.45 else r.choice(list(beats))
        counter = next(k for k, v in beats.items() if v == guess)
        b = "fire" if angle < 0 and dist <= 3 and r.random() < 0.6 else "missile" if theirs and angle <= 0 and 3 <= dist <= 6 and r.random() < 0.3 else counter
        if a in beats:
            habit.append(a)
        out += f"You {a}. The bandit {'fires' if b == 'fire' else 'launches a missile' if b == 'missile' else b + 's'}.\n"
        dodge = 0.25 if a in beats else 0
        if a in beats and b in beats:
            angle += (beats[a] == b) - (beats[b] == a)
        elif a in beats:
            angle += 1
        elif b in beats:
            angle -= a in ("close", "open")
        dist += (a == "open") * 2 - (a == "close") * 2 + r.choice((-1, 0, 0, 1))
        dist, angle = max(1, min(9, dist)), max(-2, min(2, angle))
        gun = lambda g: max(0, 0.75 - 0.18 * (dist - 1) + 0.15 * g)
        rocket = lambda g: (0.5 if 3 <= dist <= 6 else 0.15) + 0.12 * g
        if a in ("fire", "missile"):
            shots -= a == "missile"
            hit = r.random() < (gun(angle) if a == "fire" else rocket(angle)) - 0.2 * (b in beats)
            it -= hit
            out += "Hit!\n" if hit else "Missed.\n"
        if b in ("fire", "missile") and it:
            theirs -= b == "missile"
            hit = r.random() < (gun(-angle) if b == "fire" else rocket(-angle)) - dodge
            me -= hit
            out += "You are hit!\n" if hit else "It misses you.\n"
    return out + ("The bandit trails smoke and turns for home. The sky is yours." if not it else "You pull the handle. The parachute opens. It is very quiet." if not me else "Both of you are out of fuel. You waggle your wings and go home.")


def hills(r):
    """You lead a small band in the hill country. Wreck the three depots marked D within 25 days.
go PLACE moves you one road. raid wrecks a depot (needs 4 people). ambush hits a patrol in your village. recruit finds people where you are liked. hide keeps you safe for a day."""
    roads = {"Aldmoor": "Brack Corrie", "Brack": "Aldmoor Dunmere Fell", "Corrie": "Aldmoor Dunmere Eskhold", "Dunmere": "Brack Corrie Gant", "Eskhold": "Corrie Gant Heck", "Fell": "Brack Gant", "Gant": "Dunmere Eskhold Fell Heck", "Heck": "Eskhold Gant"}
    roads = {k: v.split() for k, v in roads.items()}
    depots, liked, me, band, out = set(r.sample(["Dunmere", "Eskhold", "Fell", "Gant", "Heck"], 3)), {k: 2 for k in roads}, "Aldmoor", 4, ""
    patrols = ["Gant", "Heck"]
    for day in range(1, 26):
        while True:
            seen = [p for p in patrols if p in roads[me] or p == me]
            mark = lambda n: n + ("(D)" if n in depots else "") + ("(patrol)" if n in seen else "")
            a = yield f"{out}Day {day} of 25   band {band}   depots left {len(depots)}\nYou are in {mark(me)}. People here {['fear you', 'are wary', 'like you', 'love you'][min(3, liked[me])]}.\nRoads to: {', '.join(map(mark, roads[me]))}\ngo, raid, ambush, recruit or hide?"
            out, w = "", words(a) or [""]
            act = match(w[0], ["go", "raid", "ambush", "recruit", "hide"])
            place = match(w[-1], roads[me])
            if act == "go" and not place:
                out = "Which road? For example: go " + roads[me][0] + "\n"
            elif act == "raid" and me not in depots:
                out = "There is no depot here.\n"
            elif act == "raid" and band < 4:
                out = "You need at least 4 people for that.\n"
            elif act == "ambush" and me not in patrols:
                out = "There is no patrol here to ambush.\n"
            elif act or place:
                break
            else:
                out = "Try: go Brack, raid, ambush, recruit or hide.\n"
        hidden = act == "hide"
        if act == "raid":
            depots.discard(me)
            loss = r.randint(0, 2)
            band -= loss
            out += f"The depot burns all night. You lose {loss}.\n"
            patrols = [me if r.random() < 0.4 else p for p in patrols]
        elif act == "ambush":
            if r.random() < 0.35 + 0.07 * band:
                patrols.remove(me)
                patrols.append(r.choice([k for k in roads if k not in roads[me] and k != me]))
                band += 1
                liked[me] += 1
                out += "The patrol runs. One of them stays, and joins you.\n"
            else:
                band -= 2
                out += "They were ready for you. You lose 2.\n"
        elif act == "recruit":
            n = r.randint(0, liked[me])
            band += n
            liked[me] -= n > 1
            out += f"{n or 'Nobody'} joined.\n"
        elif not hidden:
            me = place
        if not depots:
            return out + f"The last depot is gone. With {band} people you walk home over the ridge, by daylight."
        moved = []
        for p in patrols:
            n = r.choice(roads[p] + [p])
            moved.append(me if me in roads[p] and not hidden and r.random() < 0.3 else n)
        patrols = moved
        if me in patrols and not hidden and act != "ambush" and r.random() < 0.6:
            loss = r.randint(1, 2)
            band -= loss
            out += f"A patrol finds you. You lose {loss} getting away.\n"
        if band <= 0:
            return out + "There is nobody left to lead. The hills keep your secret."
    return out + "The season turns and the snow closes the roads. The depots that are left will last the winter."


def desert(r):
    """Three tanks each on the salt flats. Each turn give one tank an order: '1 north 3' drives up to 3 squares, '2 fire A' shoots.
Shots reach 5 squares and are better up close. Rocks (^) block tanks; standing beside one makes you harder to hit. Sandstorms cut the range to 2."""
    W, H = 16, 8
    rocks = {(r.randrange(3, 13), r.randrange(H)) for _ in range(14)}
    mine = {str(i + 1): [(1, y), 2] for i, y in enumerate((1, 4, 6))}
    foe = {"ABC"[i]: [(14, y), 2] for i, y in enumerate((1, 3, 6))}
    way = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
    out, storm, turns = "", 0, 0
    far = lambda a, b: max(abs(a[0] - b[0]), abs(a[1] - b[1]))
    cover = lambda p: any(far(p, q) == 1 for q in rocks)
    chance = lambda a, b: 0.95 - 0.12 * far(a, b) - 0.2 * cover(b)
    while mine and foe and turns < 60:
        turns += 1
        reach = 2 if storm else 5
        spots = {t[0]: k for k, t in list(mine.items()) + list(foe.items())}
        board = "\n".join("  " + " ".join(spots.get((x, y), "^" if (x, y) in rocks else "·") for x in range(W)) for y in range(H))
        while True:
            a = yield f"{out}{board}\n{'SANDSTORM: range 2. ' if storm else ''}Yours: {', '.join(k + ' ' + '*' * t[1] for k, t in mine.items())}   theirs: {', '.join(k + ' ' + '*' * t[1] for k, t in foe.items())}\nYour order?"
            out, w = "", words(a) + ["", "", ""]
            t, target, d = mine.get(w[0]), w[2].upper(), match(w[1], way)
            if not t:
                out = "Start with one of your tanks, like: 1 east 3\n"
            elif w[1] and "fire".startswith(w[1]) and target in foe:
                if far(t[0], foe[target][0]) > reach:
                    out = f"{target} is {far(t[0], foe[target][0])} squares away; the range is {reach}.\n"
                    continue
                hit = r.random() < chance(t[0], foe[target][0])
                out = f"Tank {w[0]} fires at {target}: {'hit!' if hit else 'sand.'}\n"
                foe[target][1] -= hit
                if foe[target][1] <= 0:
                    del foe[target]
                    out += f"{target} is out.\n"
                break
            elif d:
                for _ in range(max(1, min(3, int(w[2]) if w[2].isdigit() else 1))):
                    n = (t[0][0] + way[d][0], t[0][1] + way[d][1])
                    if n in rocks or n in spots or not (0 <= n[0] < W and 0 <= n[1] < H):
                        break
                    t[0] = n
                break
            else:
                out = "Orders look like: 1 north 2, or: 1 fire A\n"
        if not foe:
            break
        pairs = [(chance(f[0], t[0]) + 0.2 * (t[1] == 1), fk, tk) for fk, f in foe.items() for tk, t in mine.items() if far(f[0], t[0]) <= reach]
        best = max(pairs, default=None)
        if best and (best[0] > 0.4 or r.random() < 0.5):
            _, fk, tk = best
            hit = r.random() < chance(foe[fk][0], mine[tk][0])
            out += f"{fk} fires at your tank {tk}: {'hit!' if hit else 'missed.'}\n"
            mine[tk][1] -= hit
            if mine[tk][1] <= 0:
                del mine[tk]
                out += f"Tank {tk} is lost. The crew gets out.\n"
        else:
            fk = r.choice(list(foe))
            goal = min((t[0] for t in mine.values()), key=lambda p: far(p, foe[fk][0]))
            for _ in range(2):
                p = foe[fk][0]
                used = rocks | {t[0] for t in list(mine.values()) + list(foe.values())}
                steps = [(p[0] + a, p[1] + b) for a, b in way.values() if 0 <= p[0] + a < W and 0 <= p[1] + b < H and (p[0] + a, p[1] + b) not in used]
                if steps:
                    foe[fk][0] = min(steps, key=lambda s: (far(s, goal), abs(s[0] - goal[0]) + abs(s[1] - goal[1])))
            out += f"{fk} moves.\n"
        storm = storm - 1 if storm else 3 if r.random() < 0.08 else 0
    return out + ("The flats are yours, all salt and silence." if mine and not foe else "Your last tank stops. The wind covers the tracks." if foe and not mine else "Both sides run out of water before they run out of shells.")


def low_pass(r):
    """Drop supply pods, not bombs, on six ships in bad weather. A pod keeps flying forward as it falls.
It falls for the square root of (height / 5) seconds, and travels (speed + wind) metres each second.
Type how many metres before the ship to let go. Within 40 m is a delivery. Lower is easier to judge, but the sea may reach you."""
    done, hull, out = 0, 3, ""
    for n in range(1, 7):
        speed, wind, text = r.randrange(60, 121, 10), r.randrange(-15, 16, 5), ""
        while True:
            a = yield f"{out}{text}Ship {n} of 6   delivered {done}   aircraft {'*' * hull}\nSpeed {speed} m/s   wind {wind:+} m/s\nHeight? 45, 125, 245 or 500 metres"
            if a.strip() in ("45", "125", "245", "500"):
                h = int(a)
                break
            text = "Choose one of those heights.\n"
        out = ""
        if r.random() < {45: 0.35, 125: 0.15, 245: 0.05, 500: 0}[h]:
            hull -= 1
            out = "A wave slaps the wing.\n"
            if not hull:
                return out + f"The engine coughs salt water and you turn back. Delivered: {done}."
        gust = r.uniform(-1, 1) * h / 25
        text = f"{out}You level off at {h} m. Let go how many metres before the ship?"
        while True:
            a = (yield text).strip()
            if a.isdigit():
                break
            text = "A number of metres, please."
        land = math.sqrt(h / 5) * (speed + wind) + gust
        miss = round(land - int(a))
        good = abs(miss) <= 40
        done += good
        out = f"The pod lands {abs(miss)} m {'beyond' if miss > 0 else 'short of'} the ship. {'Delivered!' if good else 'Lost.'}\n\n"
    return out + f"Delivered {done} of 6. " + ("Every ship sounds its horn." if done == 6 else "The harbour master signs your book." if done > 2 else "The gulls did well out of it.")


def two_fronts(r):
    """Three sectors, one supply line. Each day split 10 loads between North, Centre and South, like: 3 4 3. Your opponent does the same, unseen.
More loads push the line one step, four more push it two. Three steps breaks through. Break two sectors, or be further ahead after 12 days. Mud halves a sector for both."""
    line, names, out, past = [0, 0, 0], ["North", "Centre", "South"], "", []
    for day in range(1, 13):
        mud = r.choice([None, None, 0, 1, 2])
        rows = "\n".join(f"  {n:7} them |{'·' * (3 - x)}#{'·' * (3 + x)}| you{'   mud' if i == mud else ''}" .replace("them |", "goal |") for i, (n, x) in enumerate(zip(names, line)))
        text = f"{out}Day {day} of 12   (# is the line; push it left to the goal)\n{rows}\nYour 10 loads?"
        while True:
            w = [int(x) for x in re.findall(r"\d+", (yield text))]
            if len(w) == 3 and sum(w) == 10:
                break
            text = "Three numbers that add up to 10, please, like: 3 4 3"
        need = [1.5 + (abs(x) < 3) * (1 + max(0, x)) + (sum(p[i] for p in past[-3:]) / 6 if past else 1) + r.uniform(0, 3) for i, x in enumerate(line)]
        need = [n if abs(line[i]) < 3 else 0 for i, n in enumerate(need)]
        foe = [int(10 * n / sum(need)) for n in need]
        foe[need.index(max(need))] += 10 - sum(foe)
        out = f"They sent {foe[0]} {foe[1]} {foe[2]}.\n"
        past.append(w)
        for i in range(3):
            if abs(line[i]) < 3:
                gap = (w[i] - foe[i]) / (2 if i == mud else 1)
                push = 0 if abs(gap) < 1 else 1 if abs(gap) < 4 else 2
                line[i] = max(-3, min(3, line[i] + (push if gap > 0 else -push)))
                if abs(line[i]) == 3:
                    out += f"{names[i]}: {'you break through!' if line[i] > 0 else 'they break through.'}\n"
        if line.count(3) == 2 or line.count(-3) == 2 or all(abs(x) == 3 for x in line):
            break
    s = (line.count(3) - line.count(-3)) * 10 + sum(line)
    return out + ("They ask for terms. You offer good ones." if s > 0 else "You ask for terms, and hope." if s < 0 else "The line is where it was on the first day. Everyone notices.")


def quarantine(r):
    """A fever is loose in six towns. Each day give three orders, separated by commas: treat TOWN, close TOWN (stops travel for the day) or lab (works on the cure).
The fever grows and travels. When the cure reaches 100% it goes to every town. Lose three towns and it is over."""
    links = {"Port": "Mill Cross", "Mill": "Port Cross Lake", "Cross": "Port Mill Lake Tor", "Lake": "Mill Cross Abbey", "Tor": "Cross Abbey", "Abbey": "Lake Tor"}
    links = {k: v.split() for k, v in links.items()}
    sick, lost, cure, day, out = {k: 0 for k in links}, set(), 0, 0, ""
    for k in r.sample(list(links), 3):
        sick[k] = 3
    while True:
        day += 1
        rows = "\n".join(f"  {k:6} [{bar(n)}] {'LOST' if k in lost else ''}   roads: {', '.join(links[k])}" for k, n in sick.items())
        text = f"{out}Day {day}   cure {cure}%   towns lost {len(lost)} of 3\n{rows}\nYour three orders?"
        while True:
            orders, bad = [], ""
            for part in re.split(r"[,;]", (yield text)):
                w = words(part) or [""]
                town = match(w[-1], links)
                act = match(w[0], ["treat", "close", "lab"])
                if act == "lab" or act and town:
                    orders.append((act, town))
                else:
                    bad = part.strip()
            if len(orders) == 3 and not bad:
                break
            text = "Three orders, like: treat Port, close Mill, lab"
        shut = {t for a, t in orders if a == "close"}
        for a, t in orders:
            if a == "treat" and t not in lost:
                sick[t] = max(0, sick[t] - 3)
            cure += r.randint(4, 8) if a == "lab" else 0
        if cure >= 100:
            return f"Day {day}. The cure works. By evening there are carts of it on every road. Towns saved: {6 - len(lost)} of 6."
        new, out = dict(sick), ""
        for k, n in sick.items():
            if n and k not in lost:
                new[k] += 1 + (r.random() < (0.6 if n >= 5 else 0.3))
            if n >= 3 and k not in shut:
                t = r.choice(links[k])
                if t not in shut and t not in lost and r.random() < 0.6:
                    new[t] += 2
                    out += f"Travellers carry it from {k} to {t}.\n"
        for k in new:
            if new[k] >= 10 and k not in lost:
                lost.add(k)
                out += f"{k} goes dark.\n"
        sick = new
        if len(lost) >= 3:
            return out + f"Three towns are gone on day {day}. The cure stood at {cure}%."
        if not any(n for k, n in sick.items() if k not in lost):
            return out + f"Day {day}. No new cases anywhere. You did it without a cure. Towns saved: {6 - len(lost)} of 6."


# ---------------------------------------------------------------- the big one
LAND = r"""
      _..--""--.._                                 __..---""--._
   .-'            '-.          Skarn Sea        .-'              '-.
  /   A          B   \                         /   G           H    \
 |                    '.                     .'                      |
 |        C            |                     |          I            |
  \                    /     Marl  Strait     \                     /
   '.   D        E   .'                        '.    J         K  .'
     '-._     F  _.-'                            '-._    L    _.-'
         ''--''                                      ''---''"""
TOWNS = {"A": ("Aster", 4), "B": ("Bellmoor", 7), "C": ("Castle Harrow", 12), "D": ("Dray", 5), "E": ("Eastlight", 9), "F": ("Fenwick", 3),
         "G": ("Gorsk", 5), "H": ("Hallow", 8), "I": ("Istra Vesper", 12), "J": ("Jutland Cross", 6), "K": ("Kestrel", 7), "L": ("Lowmark", 2)}


def last_exchange(r):
    """Two powers, Harrow and Vesper, six cities each, one hour from disaster. Choose a side; twelve half-hours decide it.
launch CITY [CITY CITY] sends up to three missiles; they land in the next half-hour. shield CITY guards one of your cities until something is shot down over it. scan shows what they are preparing.
talk calls the other side and builds trust, but not twice in a row; firing destroys it. stand down unloads your missiles and puts everything on trust.
Peace needs trust. You win by keeping people alive, and not only your own."""
    out = LAND + "\n\n"
    while True:
        a = (words((yield f"{out}Two powers share one small sea. Which will you answer for: Harrow (west) or Vesper (east)?")) or [""])[0]
        me = match(a, ["Harrow", "Vesper"])
        if me:
            break
        out = ""
    west, east = list("ABCDEF"), list("GHIJKL")
    ours, theirs = (west, east) if me == "Harrow" else (east, west)
    them = "Vesper" if me == "Harrow" else "Harrow"
    hit, guard, flying, coming = set(), set(), [], []
    stock, foe_stock, trust, fear, down, plan, called, out = 10, 10, 1, r.randint(3, 5), False, [], False, ""
    people = lambda side: sum(TOWNS[c][1] for c in side if c not in hit)
    named = lambda w, side: next((c for c in side if w.upper() == c), None) or next((c for c in side if len(w) > 2 and TOWNS[c][0].lower().replace(" ", "").startswith(w)), None)

    def chart():
        m = LAND
        for c in hit:
            m = re.sub(rf"(?<![A-Za-z]){c}(?![A-Za-z])", "x", m)
        lst = lambda side: "  ".join(f"{c} {TOWNS[c][0]} {'---' if c in hit else TOWNS[c][1]}{'+' if c in guard else ''}" for c in side)
        return f"{m}\n\nYours:  {lst(ours)}\nTheirs: {lst(theirs)}"
    for hour in range(1, 13):
        if fear >= 6 and foe_stock and not plan:
            left = [c for c in ours if c not in hit]
            plan = r.sample(left, min(len(left), foe_stock, 1 + (fear >= 8) + (fear >= 10)))
        text = f"{out}{chart()}\n\nHALF-HOUR {hour} of 12   their fear [{bar(fear)}]   trust [{bar(trust, 6)}]   your missiles {stock if not down else 'unloaded'}\n"
        if coming:
            text += "INCOMING: " + ", ".join(TOWNS[c][0] for c in coming) + ". There is still time to shield one.\n"
        text += "launch, shield, scan, talk, stand down or wait?"
        while True:
            a = yield text
            w = words(a) or [""]
            act = "stand" if "stand" in w or "down" in w else match(w[0], ["launch", "shield", "scan", "talk", "wait"])
            aim = [c for c in (named(x, theirs) for x in w[1:]) if c and c not in hit]
            keep = next((c for c in (named(x, ours) for x in w[1:]) if c and c not in hit), None)
            if act == "launch" and (down or not stock):
                text = "Your missiles are unloaded. Something else?"
            elif act == "launch" and not aim:
                text = "At which of their cities? For example: launch " + next(c for c in theirs if c not in hit)
            elif act == "shield" and not keep:
                text = "Which of your cities? For example: shield " + next(c for c in ours if c not in hit)
            elif not act:
                text = "launch CITY, shield CITY, scan, talk, stand down or wait?"
            else:
                break
        out = ""
        if act == "launch":
            flying = list(dict.fromkeys(aim))[:min(3, stock)]
            stock -= len(flying)
            fear, trust = min(10, fear + 2 + len(flying)), 0
            out += f"{len(flying)} away, for {', '.join(TOWNS[c][0] for c in flying)}. Nobody in the room speaks.\n"
        elif act == "shield":
            guard.add(keep)
            out += f"Everything you have is moved to cover {TOWNS[keep][0]}.\n"
        elif act == "scan":
            out += f"{them}: {foe_stock} missiles. " + (f"Crews are fuelling. Aimed at {', '.join(TOWNS[c][0] for c in plan)}.\n" if plan else "Their doors are shut. They are waiting to see what you do.\n")
        elif act == "talk":
            # Calling again straight away is only talk; something has to happen in between.
            gain = (1 + (r.random() < 0.5)) * (not called) + down
            trust, fear = trust + gain, max(0, fear - 1 - (r.random() < 0.6))
            out += "They have heard you. They would like to see you do something.\n" if called and not down else r.choice(["A tired voice answers. You talk about the harbour, and then about the other thing.\n", "The line crackles. They ask if you are alone. You say yes. So are they.\n", "They read you a list of what they are afraid of. It is your list.\n"])
        elif act == "stand":
            down = True
            trust, fear = trust + 2, max(0, fear - 2)
            out += "You order the missiles unloaded, and leave the doors open so that they can see.\n"
        elif act == "wait":
            fear = min(10, fear + r.choice((0, 1)))
            out += "You wait. The clock does not.\n"
        called = act == "talk"
        if hour > 1 and r.random() < 0.3:
            fear = min(10, fear + 2)
            out += r.choice(["A patrol boat strays over the line. Their fear rises.\n", f"A radar in {them} mistakes the moon for something else. Their fear rises.\n", "A newspaper prints the wrong map. Their fear rises.\n"])
        for c in coming:  # theirs land
            if c in hit:
                continue
            if c in guard and r.random() < 0.75:
                guard.discard(c)
                out += f"Something breaks up in the sky over {TOWNS[c][0]}. It held.\n"
            else:
                guard.discard(c)
                hit.add(c)
                out += f"{TOWNS[c][0]} does not answer any more.\n"
        coming = []
        if act != "launch":  # yours were seen landing the turn after launch
            for c in flying:
                if r.random() < 0.8:
                    hit.add(c)
                    out += f"{TOWNS[c][0]} goes off the map.\n"
                else:
                    out += f"The one for {TOWNS[c][0]} falls in the sea.\n"
            flying = []
        elif len(flying) and hour == 12:
            hit.update(flying)
        if plan and fear >= 5:
            coming, foe_stock, plan = plan, foe_stock - len(plan), []
            out += f"Launch lights on {them}'s coast.\n"
        elif plan:
            plan = []
            out += f"The crews on {them}'s coast stand back from the pads.\n"
        elif not coming and act not in ("talk", "stand") and r.random() < 0.35:
            fear = min(10, fear + 1)
        if trust >= 6 and not coming and not flying:
            lost = sum(TOWNS[c][1] for c in hit)
            return f"{out}{chart()}\n\n{them} proposes to stop, at the same minute, together. You both do.\n" + ("Not one city was lost. By morning the ferries are running." if not hit else f"{lost} million people are not there to hear it. Everyone else is.")
        if people(ours) == 0 or people(theirs) == 0 or len(hit) >= 9:
            break
    a, b = people(ours), people(theirs)
    out += f"{chart()}\n\nThe twelfth half-hour ends. {me}: {a} of {sum(TOWNS[c][1] for c in ours)} million. {them}: {b} of {sum(TOWNS[c][1] for c in theirs)} million.\n"
    if not hit:
        return out + "Nobody fired. Nobody agreed on anything either. Tomorrow there will be another twelve."
    return out + ("There is no word for the side with more people left. It is not 'winner'." if a > b else "They have more left than you. They do not feel lucky.")
