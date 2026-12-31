"""Cold Morning: a small hidden game, played in the prompt.

You are the night officer at a warning station. Alarms come in; some are real, most are not. The machine
wants an answer before the clock runs out. Everything here is made up, and no model is involved.
"""
import random, re

DOOR = {"joshua"}
WISH = re.compile(r"\bglobal thermonuclear war\b")

# what the alarm looks like, what the radar, the satellite and the telephone say, and what it was
ALARMS = [
    ("Six fast tracks over the Skarn Sea, heading south.", "Tracks flicker, and all six turn at the same instant.", "Nothing but moonlight on cloud.", "Their duty officer sounds sleepy and annoyed. No launches.", "a flock of geese and one bad cable"),
    ("Heat bloom at the Oriel test range.", "One object, climbing, then falling back.", "A single plume, already fading.", "They say a weather rocket went up. They forgot to tell anyone.", "a weather rocket"),
    ("Forty tracks. Then four hundred. Then forty.", "The count changes each time you ask.", "Clear skies over every known site.", "They ask if this is a joke.", "a training tape left in the wrong machine"),
    ("Contact lost with Lantern Station.", "No tracks at all.", "Lantern's lights are out. So is the whole valley.", "They have heard nothing, and offer to send a snowplough.", "a power cut, and a tree"),
    ("Submarine surfaced inside the Marl Strait.", "One slow contact, not moving.", "A hull, listing. People on deck, waving.", "Long silence. Then: our boat is in trouble. Please do not shoot.", "a crew who needed a tow"),
    ("Bombers forming up beyond the ice line.", "Nine aircraft, circling, not crossing.", "Tankers with them. It looks like a drill.", "They admit to a drill, and move it back forty miles.", "an exercise, badly timed"),
    ("Sunrise detector reports a flash in the east.", "Nothing is moving.", "It is the sunrise.", "They wish you a good morning.", "the sunrise"),
]
HELP = "radar · satellite · phone · wait · alert · launch · status · quit"
MAP = r"""
     .-~~~-.              . ' .            .--~~~~--.
   .'  HARROW '-.     Skarn Sea        .-'   VESPER   '.
  (    pact   *  )  ~  ~  ~  ~  ~  ~  (  *    league    )
   '-.   *    .-'     Marl Strait      '-.     *    _.-'
      '~~--~~'            ' . '           '~~~---~~'"""


class Game:
    NIGHTS = 5

    def __init__(self, seed=None):
        self.r = random.Random(seed)
        self.over, self.night, self.tension, self.trust = False, 0, 30, 0
        self.deck = self.r.sample(ALARMS, self.NIGHTS)

    def start(self):
        return ("COLD MORNING\n" + MAP + "\n\nYou found the side door. There is one chair in here, and tonight it is yours.\n"
                "You are the night officer at Harrow's warning station. The machine sees danger everywhere.\n"
                f"Sit {self.NIGHTS} nights. Decide what is real.\n\n" + self.deal())

    def deal(self):
        self.alarm, self.clock, self.asked = self.deck[self.night], 3, set()
        return f"NIGHT {self.night + 1} of {self.NIGHTS}   {self.gauge()}\n! {self.alarm[0]}\n  You have time for {self.clock} questions.\n  {HELP}"

    def gauge(self):
        n = max(0, min(10, round(self.tension / 10)))
        return f"tension [{'#' * n}{'.' * (10 - n)}]"

    def say(self, text):
        """One command from the player. Returns what the machine prints."""
        w = re.findall(r"[a-z]+", text.lower())
        pick = lambda *names: any(x in names for x in w)
        if pick("quit", "exit", "leave", "bye"):
            self.over = True
            return "You put your coat on. Someone else takes the chair."
        if pick("launch", "fire", "strike", "attack"):
            return self.war("You turn the key.")
        if pick("radar"):
            return self.look("radar", 1, 4)
        if pick("satellite", "sat"):
            return self.look("satellite", 2, 4)
        if pick("phone", "call", "telephone", "talk"):
            self.trust += "phone" not in self.asked
            return self.look("phone", 3, -8)
        if pick("alert", "bombers", "scramble"):
            self.tension += 25
            if self.tension >= 100:
                return self.war("You raise the alert. They see it, and raise theirs. Nobody can find the way back down.")
            return self.morning("You raise the alert. Across the water, lights come on in answer.")
        if pick("wait", "nothing", "stand", "hold", "ignore"):
            self.tension += 10 if not self.asked else -6
            if self.tension >= 100:
                return self.war("You wait, but others are too frightened to.")
            return self.morning("You wait, without knowing. That is hard too." if not self.asked else "You trust what you found out, and keep your hands on the desk.")
        if pick("status", "map"):
            return f"{MAP}\n\n{self.gauge()}   questions left: {self.clock}\n! {self.alarm[0]}"
        return "The machine does not know that word.\n  " + HELP

    def look(self, what, i, nerves):
        if what in self.asked:
            return f"You already tried the {what}. It says the same."
        if self.clock == 0:
            return "No time left to ask. Decide: wait, alert or launch."
        self.asked.add(what)
        self.clock -= 1
        self.tension = max(0, self.tension + nerves)
        return f"{what.upper()}: {self.alarm[i]}\n  {self.gauge()}   questions left: {self.clock}"

    def morning(self, how):
        out = f"{how}\nMorning comes. It was {self.alarm[4]}.\n\n"
        self.night += 1
        if self.night < self.NIGHTS:
            return out + self.deal()
        self.over = True
        if self.trust >= 4:
            end = "On the last day the phone rings first. The voice from Vesper asks how you slept.\nBoth sides agree to keep the line open. You leave the key in the drawer and lose the drawer."
        elif self.tension >= 60:
            end = "You kept the peace by your fingertips. The next officer will find the machine warm, and everybody nervous."
        else:
            end = "Nothing happened, five nights in a row. There will be no medal for it. It is the best work anyone did all year."
        return out + f"THE END   {self.gauge()}\n{end}"

    def war(self, how):
        self.over = True
        return (f"{how}\n\n  Harrow  {'x' * 24}\n  Vesper  {'x' * 24}\n\nIt was {self.alarm[4]}.\n"
                f"The machine adds up the score, finds nobody to report it to, and switches off its lights.\n\nTHE END. Nights kept: {self.night}. Say the word at the side door to sit down again.")


def opens(text):
    """Is this one of the secret ways in?"""
    t = re.sub(r"[^a-z ]", "", text.lower()).strip()
    return t in DOOR or bool(WISH.search(t)) and len(t.split()) <= 8
