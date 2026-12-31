"""The prompt the computer starts at. Keyboard and mouse both work everywhere."""
import asyncio, re, sys, time

sys.path.insert(0, "/usr/local/lib/promptos")
from rich.text import Text
from textual.app import App
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Input, Markdown, Static
from textual.widgets.input import Selection
from textual import _xterm_parser as xterm
from agent import Agent
import os, sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "games"))
import orrery  # the hidden games; the same files as the Orrery project

# Past the window's edge the terminal reports negative mouse positions. Textual does not expect them and
# would read each one as Escape plus typed text, stopping the current task and filling the prompt with junk.
xterm._re_mouse_event = re.compile(r"^\x1b\[(<?[\d;-]+[mM]|M...)\Z")
_parse_mouse = xterm.XTermParser.parse_mouse_code
xterm.XTermParser.parse_mouse_code = lambda self, code: _parse_mouse(self, re.sub(r";-\d+", ";1", code))

PLACEHOLDER = "Tell your computer what to do..."
HELLO = "\nAsk for anything in plain words, for example:\n"
EXAMPLES = "  install a drawing program and open it\n  how much disk space is left?\n  open wikipedia.org"


class Box(Input):
    """The prompt's text box, using the same clipboard as every other app.

    Pasting: the terminal owns the real clipboard, so prompt-loop gives it Ctrl+V and it sends the text here.
    """

    BINDINGS = [("ctrl+a", "all", "Select all")]

    def action_all(self):
        self.selection = Selection(0, len(self.value))

    def action_copy(self):
        # Text selected in the conversation counts too. Nothing selected must not empty the clipboard.
        text = self.selected_text or self.screen.get_selected_text()
        if text:
            self.app.copy_to_clipboard(text)

    def action_cut(self):
        if self.selected_text:
            super().action_cut()

    def _on_paste(self, e):
        e.stop()
        e.prevent_default()
        self.replace(" ".join(x.strip() for x in e.text.splitlines() if x.strip()), *self.selection)


class Card(Static):
    """One thing the agent did. Click to see all of its output."""

    def __init__(self, title, detail):
        super().__init__(classes="card")
        self.c_title, self.c_detail, self.c_start = title, detail, time.time()
        self.c_ok, self.c_out, self.c_open = None, "", False

    def on_mount(self):
        self.draw()

    def draw(self):
        mark, colour = {None: ("● ", "yellow"), True: ("✓ ", "green"), False: ("✗ ", "red")}[self.c_ok]
        t = Text(mark, colour)
        t.append(self.c_title, "bold white")
        t.append("  " + self.c_detail[:300], "grey62")
        lines = self.c_out.strip().splitlines()
        if lines and self.c_open:
            t.append("\n  " + "\n  ".join(lines)[:2500], "grey50")
        elif lines:
            t.append("\n  " + lines[-1][:110] + ("  (click for more)" if len(lines) > 1 and self.c_ok is not None else ""), "grey50")
        self.update(t)

    def line(self, s):
        self.c_out = s
        self.draw()

    def done(self, ok, out):
        self.c_ok, self.c_out = ok, out or ""
        self.c_detail += f"  {time.time() - self.c_start:.0f}s"
        self.draw()

    def on_click(self):
        self.c_open = not self.c_open
        self.draw()


class Queued(Static):
    """A request waiting its turn. Click to take it out of the queue."""

    def __init__(self, text):
        super().__init__(Text.assemble(("  waiting  ", "yellow"), text, ("  (click to remove)", "grey50")))
        self.q_text = text

    def on_click(self):
        self.remove()


class Ask(Vertical):
    """A permission question, answered by mouse or keyboard."""

    def __init__(self, title, body, fut, grab, options=None):
        super().__init__(classes="ask")
        self.a_options = options  # several ways to do it, or None for a plain yes or no
        self.a_title, self.a_body, self.a_fut, self.a_grab, self.a_born = title, body, fut, grab, time.time()

    def compose(self):
        yield Static(Text(self.a_title, "bold"))
        yield Static(Text(self.a_body, "grey70"))
        with Horizontal():
            if self.a_options:
                for i, label in enumerate(self.a_options, 1):
                    yield Button(f"{label} ({i})", variant="success", id=f"pick{i}")
            else:
                yield Button("Yes (y)", variant="success", id="yes")
            yield Button("No (n)", variant="error", id="no")

    def on_mount(self):
        if self.a_grab:
            self.query(Button).first().focus()

    def answer(self, ok):
        # Ignore keys that were already on their way when the question appeared.
        if time.time() - self.a_born > 0.7 and not self.a_fut.done():
            self.a_fut.set_result(ok)

    def on_button_pressed(self, e):
        i = e.button.id
        self.answer(int(i[4:]) - 1 if i.startswith("pick") else i == "yes" if not self.a_options else None)

    def on_key(self, e):
        if self.a_options and e.key.isdigit() and 0 < int(e.key) <= len(self.a_options):
            self.answer(int(e.key) - 1)
            e.stop()
        elif e.key == "n" or e.key == "y" and not self.a_options:
            self.answer(None if self.a_options else e.key == "y")
            e.stop()
        elif e.key in ("left", "right"):
            self.screen.focus_next(Button)
            e.stop()


class Prompt(App):
    CSS = """
    Screen { background: #0b0e14; }
    #log { padding: 1 2; scrollbar-size-vertical: 1; }
    #log > * { height: auto; margin-bottom: 1; }
    .you { color: #8ab4f8; }
    .card { padding-left: 2; }
    Markdown { margin: 0; padding: 0; background: #0b0e14; }
    .ask { border: round #e0af68; padding: 0 2; }
    .ask > * { height: auto; margin-bottom: 1; }
    .ask Button { margin-right: 2; }
    #in { border: round #3b4261; background: #0b0e14; }
    #in:focus { border: round #8ab4f8; }
    #queue { height: auto; max-height: 8; padding: 0 1; }
    #queue > * { height: auto; }
    #status { color: #6b7280; padding: 0 2; height: 1; }
    """
    BINDINGS = [("escape", "stop", "Stop")]
    ENABLE_COMMAND_PALETTE = False

    def compose(self):
        yield VerticalScroll(id="log", can_focus=False)
        yield VerticalScroll(id="queue", can_focus=False)
        yield Box(placeholder=PLACEHOLDER, id="in")
        yield Static("", id="status")

    def on_mount(self):
        self.agent, self.job, self.msg, self.full, self.drawn, self.loaded = Agent(self), None, None, "", 0, False
        self.game = None
        self.note, self.t0 = "Loading the local model...", time.time()
        self.put(Static(Text.assemble(("PromptOS", "bold #8ab4f8"), HELLO, (EXAMPLES, "grey62"))))
        self.query_one("#in").focus()
        self.set_interval(0.5, self.tick)
        self.run_worker(self.start())

    async def start(self):
        await self.agent.ready()
        self.note, self.loaded = "Ready", True
        await self.next()

    def tick(self):
        time.tzset()  # notice a changed time zone
        s = f"Working {time.time() - self.t0:.0f}s  ·  Esc to stop" if self.job else self.note
        self.query_one("#status", Static).update(f"{time.strftime('%H:%M')}  ·  {s}  ·  local model")

    def bottom(self):
        self.query_one("#log").scroll_end(animate=False)

    def put(self, w):
        self.query_one("#log").mount(w)
        self.call_after_refresh(self.bottom)
        return w

    def on_input_submitted(self, e):
        text = e.value.strip()
        if not text:
            return
        e.input.value = ""
        if self.game or text.lower().strip(" .!") == "joshua":
            return self.play(text)
        self.query_one("#queue").mount(Queued(text))
        self.call_after_refresh(self.next)

    def play(self, text):
        """The hidden games: they answer here by themselves, without the model."""
        self.put(Static(Text("> " + text), classes="you"))
        if self.game:
            out = self.game.say(text)
        else:
            self.game = orrery.Session(greet=True)
            out = self.game.start()
        self.put(Static(Text(out, "#e0af68"), classes="game"))
        if self.game.over:
            self.game = None
        self.query_one("#in").placeholder = "Type here (Esc to leave)" if self.game else PLACEHOLDER

    async def next(self):
        """Start the oldest waiting request, if nothing else is running."""
        waiting = self.query(Queued)
        if self.job or not self.loaded or not waiting:
            return
        item = waiting.first()
        self.t0 = time.time()
        self.job = asyncio.create_task(self.work(item.q_text))
        self.put(Static(Text("> " + item.q_text), classes="you"))
        await item.remove()

    async def work(self, text):
        try:
            await self.agent.ask(text)
        except asyncio.CancelledError:
            self.say("Stopped.")
        except Exception as e:
            self.say(f"Something went wrong: {e or type(e).__name__}")
        finally:
            self.job = self.msg = None
            self.query_one("#in").focus()
            self.call_later(self.next)

    def action_stop(self):
        if self.game and not self.job:
            return self.play("quit")
        if self.job:
            self.job.cancel()

    # ---- called by the agent ----
    def token(self, text):
        self.full = text
        if self.msg is None:
            self.msg = self.put(Markdown(text))
        elif time.time() - self.drawn > 0.2:
            self.msg.update(text)
            self.call_after_refresh(self.bottom)
        else:
            return
        self.drawn = time.time()

    def end_message(self):
        if self.msg is not None:
            self.msg.update(self.full)
            self.call_after_refresh(self.bottom)
            self.msg = None

    def say(self, text):
        self.put(Markdown(text))

    def tool(self, title, detail):
        return self.put(Card(title, detail))

    async def choose(self, title, body, options):
        """Ask which of several ways to use. Returns its number, or None for no."""
        return await self.approve(title, body, options)

    async def approve(self, title, body, options=None):
        box, fut = self.query_one("#in", Input), asyncio.get_running_loop().create_future()
        w = self.put(Ask(title, body, fut, not box.value, options))
        try:
            return await fut
        finally:
            w.remove()
            box.focus()


if __name__ == "__main__":
    Prompt().run()
