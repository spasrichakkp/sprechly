"""Where the learner is in a speaking course; moved only by turns that work on the task.

A step with ``min_words`` is a talk: Mira stays silent while it runs. A short talk ends at
the first pause after ``min_words``; a long one (``LONG_TALK_WORDS``) ends only when the
learner says so, presses "Ich bin fertig" or falls silent, so Mira never cuts into it.
Pauses alone never end a talk: with too little said, Mira encourages the learner to go on.
"""

from dataclasses import dataclass

from app.services.exam.script_turns import TurnKind, says_done, spoken_text, turn_kind

LONG_TALK_WORDS = 100
OPEN_TURNS = 999  # a step that lasts until its time is over
FLOOR_SHARE = 0.4  # of min_words: the least that counts as a talk the learner has finished
DONE_SILENCE_SECS = 6  # silence that ends a talk which is long enough
EARLY_SILENCE_SECS = 15  # silence that ends a shorter talk, or makes Mira encourage the learner


@dataclass(frozen=True)
class Step:
    label: str  # shown to the learner in the checklist (German)
    cue: str  # what Mira does when this step begins (bracketed instruction, English)
    hint: str  # what the learner does now (German, shown on screen)
    turns: int = 1  # learner turns that complete the step
    min_words: int = 0  # talk: no reply while the learner says this many words
    # Only in the full exam (full_exam.py): what the examiner does around this step.
    examiner: str = ""  # said by the examiner when the step begins, before Mira
    after: str = ""  # said by the examiner after Mira has spoken in this step
    segment: str = ""  # timed stretch of the exam this step belongs to
    part: int = 0
    max_secs: int = 0  # longest the learner's talk may run
    always: bool = False  # Mira's turn that happens even when the segment's time is already up


@dataclass(frozen=True)
class Decision:
    held: bool  # Mira stays silent after this turn (the learner is still talking)
    cue: str | None  # the instruction to add before Mira answers
    index: int  # the step Mira works on after this turn
    finished: bool  # the last step is complete: the closing cue is the cue
    advanced: bool = False
    help: bool = False  # the learner asked for help; the step stays


def closing_cue(learner: str) -> str:
    return (
        f"[The task is finished. As Mira, thank {learner} in one short German sentence and say that this "
        "speaking practice is over. Do not ask anything else.]"
    )


def help_cue(step: Step) -> str:
    return (
        "[The learner's last words are not an answer to the task: they greet you, check the connection, did not "
        "understand or ask what to do. As Mira, answer exactly that in one short, simple German sentence (you can "
        "hear them well; if they ask what has been said, answer truthfully from this conversation, which may be "
        f"nothing yet). Then say in simple German what they should do now: \"{step.hint}\" If you had asked a "
        "question, ask it again in easier words. Stay on this part and never invent anything they said.]"
    )


def go_on_cue(step: Step) -> str:
    return (
        "[The learner has said only a little and stopped. As Mira, encourage them in one short, simple German "
        f"sentence to go on: \"{step.hint}\" Do not ask about things they have not said and do not move on.]"
    )


class ScriptRun:
    """Where the learner is in the script; moved by the learner's turns only."""

    def __init__(self, steps: tuple[Step, ...], learner: str, index: int = 0) -> None:
        self.steps = steps
        self.learner = learner
        self.index = min(max(index, 0), len(steps) - 1)
        self.finished = False
        self.turns = 0
        self.words = 0
        self.done_requested = False  # "Ich bin fertig" pressed while still speaking

    @property
    def step(self) -> Step:
        return self.steps[self.index]

    @property
    def labels(self) -> list[str]:
        return [step.label for step in self.steps]

    @property
    def talking(self) -> bool:
        """The current step is a talk: Mira is listening."""
        return not self.finished and self.step.min_words > 0

    @property
    def floor_words(self) -> int:
        return max(1, round(self.step.min_words * FLOOR_SHARE))

    def silence_secs(self) -> int:
        return DONE_SILENCE_SECS if self.words >= self.step.min_words else EARLY_SILENCE_SECS

    def opening_cue(self) -> str:
        return self.steps[0].cue

    def learner_turn(self, text: str) -> Decision:
        """Count one finished turn of the learner and say what Mira does next."""
        if self.finished:
            return Decision(False, None, self.index, True)
        kind = turn_kind(text)
        if kind is TurnKind.UNCLEAR:  # Mira asks to hear it again; during a talk she just listens
            return Decision(self.talking and self.words > 0, None, self.index, False)
        if kind is TurnKind.HELP:
            return Decision(False, help_cue(self.step), self.index, False, help=True)
        step = self.step
        self.turns += 1
        self.words += len(spoken_text(text).split())
        if step.turns >= OPEN_TURNS and says_done(text):
            return self._advance()
        if not step.min_words:
            return self._advance() if self.turns >= step.turns else Decision(False, None, self.index, False)
        if self.done_requested or says_done(text):
            return self.finish_talk()
        if step.min_words < LONG_TALK_WORDS and self.words >= step.min_words:
            return self._advance()
        return Decision(True, None, self.index, False)

    def finish_talk(self) -> Decision:
        """The talk is over (said, pressed or silence): go on, or encourage a learner who said little."""
        self.done_requested = False
        if not self.talking:
            return Decision(False, None, self.index, self.finished)
        if self.words < self.floor_words:
            return Decision(False, go_on_cue(self.step), self.index, False)
        return self._advance()

    def jump(self, index: int) -> Decision:
        """Go to a step regardless of the turns (time is up); past the last one the script ends."""
        self.turns = 0
        self.words = 0
        self.done_requested = False
        if index >= len(self.steps):
            self.finished = True
            return Decision(False, closing_cue(self.learner), self.index, True, advanced=True)
        self.index = index
        return Decision(False, self.step.cue or None, self.index, False, advanced=True)

    def _advance(self) -> Decision:
        return self.jump(self.index + 1)
