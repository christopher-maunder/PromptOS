#!/usr/bin/env python3
"""Orrery: an old machine that knows sixteen games. Run it in a terminal: python3 orrery.py"""
import random, sys, textwrap

import boards, cards, coldmorning, field


def cold_morning(r):
    """Five nights at a warning station. Look at each alarm with radar, satellite or phone, then wait, alert or launch."""
    g = coldmorning.Game(r.random())
    out = g.start()
    while not g.over:
        out = g.say((yield out))
    return out


GAMES = [("The Long Corridor", "a maze in the dark", boards.maze), ("Blackjack", "", cards.blackjack), ("Gin Rummy", "", cards.gin_rummy), ("Hearts", "", cards.hearts),
         ("Bridge", "", cards.bridge), ("Checkers", "", boards.checkers), ("Chess", "", boards.chess), ("Poker", "five-card draw", cards.poker),
         ("Dogfight", "one against one, in the air", field.dogfight), ("Hill Country", "a small band against patrols", field.hills),
         ("Salt Flats", "tanks in the desert", field.desert), ("Low Pass", "drops from a moving aircraft", field.low_pass),
         ("Two Fronts", "one supply line, three sectors", field.two_fronts), ("Quarantine", "stop a fever crossing six towns", field.quarantine),
         ("Cold Morning", "five nights at a warning station", cold_morning), ("The Last Exchange", "global thermonuclear war", field.last_exchange)]
MENU = "ORRERY\n\n" + "\n".join(f"  {i:2}  {n}{' - ' + d if d else ''}" for i, (n, d, _) in enumerate(GAMES, 1)) + "\n\nWhich one? A number or a name. In a game: 'rules' explains it, 'menu' comes back here. 'quit' leaves."


def pick(text):
    t = " ".join(text.lower().replace("?", "").replace(".", "").split())
    if t.isdigit():
        return GAMES[int(t) - 1] if 0 < int(t) <= len(GAMES) else None
    hits = [g for g in GAMES if len(t) > 2 and (g[0].lower() in t or g[0].lower().removeprefix("the ").startswith(t) or g[1] and (g[1] in t or t in g[1]))]
    return hits[0] if hits else None


def hello():
    """What the machine says when someone knocks at the side door."""
    a = yield "...\n\nThat door has been shut for a long time. I kept the lamp on, in case.\nI am Orrery. I was built to follow the planets, and learned games between eclipses.\n\nWhat should I call you?"
    who = " ".join(a.split())[:30].strip(" .!") or "Visitor"
    for start in ("my name is ", "i am ", "i'm ", "call me "):
        if who.lower().startswith(start):
            who = who[len(start):]
    who = who[:1].upper() + who[1:]
    a = yield f"{who}. I have written it on the wall, under the others.\n\nI have no window. What is the sky doing where you are?"
    sky = a.lower()
    said = ("Rain. Good. People stay longer when it rains." if any(w in sky for w in ("rain", "wet", "storm", "pour")) else "Then you can see them. Say hello to Saturn; I have its position to nine decimals and have never met it."
            if any(w in sky for w in ("clear", "star", "dark", "night", "moon")) else "I will put that down as weather.")
    a = yield f"{said}\n\nOne more question, and it is the one I ask everybody. When you play, what are you hoping for: to win, or for the evening to last?"
    t = a.lower()
    return ("An honest answer. I will not go easy on you." if "win" in t and "last" not in t else "Then we want the same thing." if any(w in t for w in ("last", "evening", "fun", "time")) else "Nobody has said that before. I will think about it while you play.") + f"\n\nThe shelf is open, {who}.\n\n"


class Session:
    """Text in, text out. The same object serves a terminal and the PromptOS prompt."""

    def __init__(self, seed=None, greet=False):
        self.r, self.over, self.game, self.rules, self.last = random.Random(seed), False, None, "", ""
        self.greeting = hello() if greet else None

    def start(self):
        self.last = next(self.greeting) if self.greeting else MENU
        return self.last

    def step(self, gen, text):
        """Send one line to a generator. Returns (what it says, whether it ended)."""
        try:
            return (next(gen) if text is None else gen.send(text)), False
        except StopIteration as e:
            return e.value or "", True

    def say(self, text):
        t = text.lower().strip()
        if t in ("quit", "exit", "bye"):
            self.over = True
            return "The lamp stays on. Come back when you like."
        if self.greeting:
            out, ended = self.step(self.greeting, text)
            if ended:
                self.greeting, out = None, out + MENU
            self.last = out
            return out
        if self.game:
            if t in ("menu", "back"):
                self.game = None
                return MENU
            if t in ("rules", "help", "?"):
                return f"{self.rules}\n\n{self.last}"
            self.last, ended = self.step(self.game, text)
            if ended:
                self.game = None
                return self.last + "\n\nAnother? A number or a name, or 'menu' for the list."
            return self.last
        g = pick(text)
        if not g:
            return MENU if t in ("menu", "list", "games", "help", "") else "I do not have that one.\n\n" + MENU
        self.rules = " ".join(g[2].__doc__.split())
        self.game = g[2](self.r)
        self.last = self.step(self.game, None)[0]
        return f"{g[0].upper()}\n{textwrap.fill(self.rules, 88)}\n\n{self.last}"


def main():
    for s in (sys.stdout, sys.stdin):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    game = Session()
    print("\n" + game.start())
    while not game.over:
        try:
            line = input("\n> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        print("\n" + game.say(line))


if __name__ == "__main__":
    main()
