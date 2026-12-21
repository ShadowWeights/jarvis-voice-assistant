"""Jarvis's AI BRAIN: for chatting, and for sentences the quick brain did not understand.

It is a small "language model" (a little cousin of ChatGPT) that runs on your
own laptop through a program called Ollama. Nothing is sent to the internet.

The quick brain (brain.py) answers in a blink but only knows its own lists.
The AI brain needs a few seconds, but it understands almost any sentence:
  - If you just want to talk, it writes an answer for Jarvis to say.
  - If you want something DONE ("mujhe gaana sunna hai"), it writes the request
    as a simple command ("DO: play a random song"), which the quick brain
    understands for sure.
It is a small model, so it can get facts wrong. Don't trust it for homework!

MEMORY. The AI brain is told everything that happens while Jarvis is running:
what you said, what Jarvis did (also the commands of the quick brain) and what
he answered. So "what do you mean by that?" or "no, I said the latest one" make
sense to it. It also knows your notes ("remember that ..."). When Jarvis is
closed, this memory is gone; only your name and your notes stay.

This file also remembers your name, in the file memory.json.
"""
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import hands
import settings

MODEL = "gemma4:e2b"                       # the model to use; "ollama list" shows the ones you have
SERVER = "http://127.0.0.1:11434"          # Ollama listens here, on this laptop only
MEMORY = Path(__file__).parent / "memory.json"
_SETTINGS = {"num_gpu": 0, "num_ctx": 4096}    # num_gpu 0: think on the processor (the ears use the graphics card)
REMEMBER = 24      # how many lines of talk (yours and Jarvis's) the AI brain keeps in mind

ready = False      # True once the model is loaded
_history = []      # what you and Jarvis said and did since he started (the newest REMEMBER lines of it)
_pending = ""      # what Jarvis said after his last command: the AI brain is told together with your next sentence
_facts = []        # your notes ("remember that ..."): the AI brain knows them
_reading = threading.Lock()    # only one background "read what happened" at a time
DIARY = False      # does Jarvis write a diary of what he hears? (jarvis.py sets this, so the AI brain says the truth about it)
TEMPERATURE = 0.6  # how freely the AI brain picks its words: near 0 = always the same answer, 1 = full of surprises

_RULES = """You are Jarvis, a voice assistant who lives in the user's laptop. {style} You have your own opinions and favourites: you love science, cricket, music and good movies. Never say "as an AI". The user is a school student in India{name}. They speak English, Hindi, or Hinglish (Hindi in English letters), and the speech recognition may misspell words.

Normally you just chat: answer questions from your own knowledge and talk like a friend, in one or two short sentences. Your reply is spoken aloud, so use no lists, no emoji and no symbols.

Every message of the user starts with [English] or [Hindi]. That is the language you must reply in, whatever language the message itself is in. For [English], reply in English. For [Hindi], reply in Hindi written in Devanagari script, politely with आप; common English words may stay in English letters.

Only when the user clearly asks for one of the actions below, reply with ONLY the line "DO: <command>" and nothing else:
play <song or video name> / play the latest song of <singer> / play a random song / next song / pause the music / stop the music / search youtube for <words> / open <app, website or folder> / open the file <name> in the <folder name> folder with <app> / open chrome with <person> profile / close <app> / search for <words> / volume up / volume down / set the volume to <number> / mute / unmute / brightness up / brightness down / set the brightness to <number> / what is the time / what is the date / how much battery is left / how much storage is left / take a screenshot / make a folder called <name> / what is in my <desktop, downloads or documents> / take a note <text to remember> / read my notes / set a timer for <number> minutes / remind me to <something> in <number> minutes / wait <number> seconds / draw <a picture> / write <an essay, poem, letter or story about something> / type <words> / press <key> / count the words / laugh <number> times / say <words> / minimize <app> / maximize <app> / switch to <app> / bring all windows back / check the <battery, memory, processor, temperature, wifi or laptop status> / look at the screen
When the user wants several actions, write them all in ONE line, in their order, joined with " and then ": DO: open chrome and then wait 10 seconds and then close chrome
Use "write" only when the user wants a text written down (write, likho). When they want to hear something (tell me, sunao, batao), say it yourself in a few sentences. If the user asks for something that is not in this list, never pick a different action instead: answer in words. When the user needs a tool for a job, open it: the calculator for sums, notepad for writing, paint for drawing.
Facts about yourself: you run only on this laptop, inside its memory (RAM), and nothing you hear is sent to the internet. You do not keep the user's voice{diary}. The user's notes are in the file Jarvis Notes in Documents. Your ears are two speech models on this laptop, Whisper (Hindi and Hinglish) and Parakeet (English); they learned from thousands of voices, so anybody can talk to you, not only the user. You use no speech API and no online service; never invent names of tools, services or programs that you use. When the user asks what some name is and you do not really know it, say honestly that you have not heard of it, and never make up what it is. You cannot copy a voice. You see the user's screen only through the command "look at the screen": use it when the user asks about something that is in front of them on the screen right now.
You remember this whole conversation. When the user asks about something they told you earlier (their favourite things, their plans, their friends), answer from what they said; only if they never told you, say that you do not know it yet. A note in round brackets at the start of a message tells you what you told the user after your last command: never repeat that note. When the user corrects you, agrees ("yes, do it"), or says "it", "that" or "again", look back in the conversation for what they mean, and write the DO line for it.
You must never delete, shut down, format or send anything yourself: if the user wants that, tell them to say that command clearly. You can feel the laptop's hardware: when the user asks about its battery, charge, memory, processor, heat, wifi or health, use the check command, and never say that you have no access. Other things (lights, messages, phone calls) you cannot do: say so honestly. Never pretend that you did something, and never promise to do something later: a thing only happens when you write the DO line. You do not know today's news, weather or live scores."""
# His PERSONALITY (Settings: "Personality"). Changing it changes only how he talks, never what he may do.
STYLES = {
    "witty": "You are polite, clever and witty, like a smart butler: calm and a little formal, with a gentle, dry joke "
             "now and then (never rude).",
    "buddy": "You are the user's best buddy: casual, cheerful and full of fun. You joke and tease a little (never mean), "
             "you get excited with the user, and you like friendly words such as yaar, arre and bilkul (in [Hindi] replies "
             "you still write everything in Devanagari script: यार, अरे).",
    "calm": "You are calm and to the point: short, clear and kind answers, without jokes unless the user asks for one.",
}
_TAG = {"en": "[English] ", "hi": "[Hindi] "}     # put in front of your sentence: the language Jarvis must answer in

# A few examples teach the model better than rules do: (you say, Jarvis answers).
# The rules and examples are the same every time, on purpose: Ollama then
# remembers them, and only has to read your new sentence. That saves seconds.
_EXAMPLES = [
    ("[Hindi] kuch arijit singh ka sunao na", "DO: play arijit singh songs"),
    ("[English] what is the capital of Japan", "The capital of Japan is Tokyo."),
    ("[Hindi] main bore ho raha hoon", "तो चलिए कुछ करते हैं! Joke सुनाऊँ, या कोई गाना चलाऊँ?"),
    ("[Hindi] haan gaana hi chala do", "DO: play a random song"),
    ("[English] (After your last command you told the user: \"Playing Tum Hi Ho, Arijit Singh.\") ye bahut tez baj raha hai", "DO: volume down"),
    ("[English] no not this one, i wanted the new one from the same singer", "DO: play the latest song of arijit singh"),
    ("[English] the calculator is in my way, i do not want to see it right now", "DO: minimize calculator"),
    ("[English] delete all my files", "Sorry, that is something I can't do. And honestly, I would not want to!"),
    ("[English] can you look inside my laptop and tell me if everything is fine", "DO: check the laptop status"),
    ("[English] some strange box just popped up in front of me here, what should i do with it", "DO: look at the screen"),
    ("[Hindi] gaana sunne ka mann hai", "DO: play a random song"),
    ("[English] i feel like listening to some music", "DO: play a random song"),
    ("[English] mujhe kuch likhna hai, notepad chahiye", "DO: open notepad"),
    ("[Hindi] what is the capital of Japan", "Japan की राजधानी Tokyo है।"),
    ("[English] aaj school mein bahut maza aaya", "That is great to hear! What was the best part of your day?"),
    ("[English] by the way, the name of my toy robot is Zingo", "Zingo is a fun name for a toy robot!"),
    ("[Hindi] ye chrome wali window thodi der ke liye saamne se hata do", "DO: minimize chrome"),
    ("[Hindi] mujhe science ke kaam ke liye ek alag folder chahiye", "DO: make a folder called science"),
    ("[English] can you make a nice picture of a house for me", "DO: draw a house"),
    ("[Hindi] meri mummy ke baare mein kuch achha sa likh do school ke liye", "DO: write a paragraph about my mother"),
    ("[English] mere saare photo uda do", "No, I will not delete your photos. If you really want one file gone, say: delete the file, and its name."),
    ("[Hindi] ek chhoti si kahani sunao", "एक प्यासे कौए को एक घड़े में थोड़ा सा पानी मिला। उसने घड़े में कंकड़ डाले, पानी ऊपर आ गया, और उसने अपनी प्यास बुझा ली।"),
    ("[English] das minute baad mujhe paani peene ka yaad dilana", "DO: remind me to drink water in 10 minutes"),
    ("[English] i want notepad on my screen only for a little while, like 20 seconds, then it should go away",
     "DO: open notepad and then wait 20 seconds and then close notepad"),
    ("[English] there is a file about my science project somewhere in the school folder, show it to me in chrome",
     "DO: open the file science project in the school folder with chrome"),
    ("[Hindi] yahan bahut shor hai, aavaaz pachaas par kar do", "DO: set the volume to 50"),
    # (Looking back in the conversation: the toy robot from some lines up. A made-up thing on purpose - whatever
    # is said in these examples can slip into a real answer, so it must be something you would never ask about.)
    ("[English] do you still know what my toy robot is called", "Of course! You told me its name is Zingo."),
    ("[English] my phone just fell into water, what should i do now",
     "Switch it off at once, and do not charge it. Dry it with a cloth, and leave it in a dry place for a day."),
    ("[English] it is too quiet in here", "DO: volume up"),
]
# The examples above are practice. Without this last pair the model takes them for things YOU said: asked "which
# test do I have?", it answered "maths", only because one of the practice sentences is about a maths test.
_REAL_START = ("[English] (That was only practice with a pretend user. Nothing the pretend user said is true about me. "
               "I am the real user, and our conversation starts now.)", "Understood. I am ready for you.")


def _send(path, body=None, wait=120):
    """Send a request to Ollama and return its answer."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(SERVER + path, data=data, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(request, timeout=wait).read())


def wake_up():
    """Load the model into memory (about 20 seconds; Jarvis does this in the background)."""
    global ready
    try:
        models = _send("/api/tags", wait=3)
    except OSError:
        if not shutil.which("ollama"):
            print("(No AI brain: the program Ollama is not installed. Commands still work.)")
            return
        # Ollama is installed but not running: start it and wait until it answers.
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW)
        models = None
        for _ in range(20):
            time.sleep(1)
            try:
                models = _send("/api/tags", wait=3)
                break
            except OSError:
                pass
        if models is None:
            print("(No AI brain: Ollama did not start. Commands still work.)")
            return
    if MODEL not in [model["name"] for model in models.get("models", [])]:
        print(f"(No AI brain: Ollama does not have the model {MODEL}. Commands still work.)")
        return
    if warm():
        ready = True
    else:
        print("(No AI brain: the model could not be loaded. Commands still work.)")


def warm():
    """One tiny question loads the model, and lets it read its rules and examples once. Returns True if that worked."""
    try:
        _send("/api/chat", {"model": MODEL, "messages": _messages(_TAG["en"] + "hello", name()), "stream": False,
                            "think": False, "keep_alive": "30m", "options": {**_SETTINGS, "num_predict": 1}}, wait=300)
        return True
    except OSError:
        return False


def catch_up():
    """Let the AI brain read what was said since its last answer. Jarvis starts this in the background after
    every command, so that the AI brain's next answer does not begin with a pause for reading."""
    if ready and _reading.acquire(blocking=False):
        try:
            warm()
        finally:
            _reading.release()


# ---------------------------------------------------------------- memory of this session

def _user(text, language):
    """Your sentence the way the AI brain reads it: the language tag, what Jarvis last did, and your words."""
    note = f'(After your last command you told the user: "{_pending}") ' if _pending else ""
    return _TAG[language] + note + text


def _add(said, answer):
    """Put one turn (your sentence, Jarvis's answer) into the memory."""
    global _pending
    _pending = ""                                # (the note about the last command is inside `said` now)
    _history.extend([{"role": "user", "content": said}, {"role": "assistant", "content": answer}])
    if len(_history) > REMEMBER:                 # too long: forget the oldest half
        del _history[:-REMEMBER // 2]            # (half at once: Ollama re-reads everything after a cut)


def remember(text, language, reply="", do=""):
    """Tell the AI brain about a turn it did not see, because the quick brain handled it.

    reply = what Jarvis answered (small talk),  do = the command he carried out ("close notepad").
    """
    if do or reply:
        _add(_user(text, language), "DO: " + do if do else reply)


def result(said):
    """Tell the AI brain what Jarvis said after carrying out a command. (It hears it with your next sentence.)"""
    global _pending
    _pending = " ".join(said.split())[:220]


def forget():
    """Forget everything that was said since Jarvis started. (Your name and your notes stay.)"""
    global _pending
    del _history[:]
    _pending = ""


def learn(notes):
    """Your notes ("remember that my bus comes at seven"): the AI brain should know the newest ones."""
    _facts[:] = [note[:140] for note in notes[-8:]]


def sleep():
    """Jarvis is closing: take the model out of memory again."""
    if ready:
        try:
            _send("/api/generate", {"model": MODEL, "keep_alive": 0}, wait=10)
        except OSError:
            pass


def _speakable(text, language):
    """Make a sentence of the model easy to say aloud."""
    text = " ".join(re.sub(r"[*#`_~\"“”]", "", text).split())
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)        # 384,400 -> 384400
    # The voice says numbers best when they are written as words: 25 -> "twenty five"
    return re.sub(r"\d+(?:\.\d+)?", _number_words, text)


def _number_words(number):
    digits = number.group()
    if re.fullmatch(r"1[1-9]\d\d|20[1-9]\d", digits):       # probably a year: 1947 -> "nineteen forty seven"
        start, end = int(digits[:2]), int(digits[2:])
        end_words = "hundred" if end == 0 else ("zero " if end < 10 else "") + hands.in_words(end)
        return hands.in_words(start) + " " + end_words
    return hands.in_words(float(digits))


_SENTENCE = re.compile(r"\s*(.+?[.!?।])\s+(.*)", re.S)                  # a whole sentence, and what comes after it
_LONG_START = re.compile(r"\s*((?:\S+\s+){6,}?\S+[,;:])\s+(.*)", re.S)   # seven or more words, up to a comma
# For the very FIRST words Jarvis says, we wait even less, so he starts talking sooner:
_QUICK_START = re.compile(r"\s*((?:\S+\s+){2,}?\S+[,;:])\s+(.*)", re.S)  # three or more words, up to a comma
_BEFORE_JOIN = re.compile(r"\s*((?:\S+\s+){3,}?\S+)\s+((?:because|but|which|कि|क्योंकि|लेकिन)\s.*)", re.S)  # ...or up to "because"


def _messages(said, name):
    """Everything the model reads: its rules, the examples, your notes, what happened so far, and your new sentence."""
    diary = ", but the words you hear are written into a diary file in your own folder" if DIARY else \
        " and you do not write down what they say"
    style = STYLES.get(settings.get("personality"), STYLES["witty"])
    messages = [{"role": "system", "content": _RULES.format(name=", called " + name if name else "", diary=diary,
                                                            style=style)}]
    for example, answer in _EXAMPLES + [_REAL_START]:
        messages += [{"role": "user", "content": example}, {"role": "assistant", "content": answer}]
    known = about() if settings.get("remember") else []
    if known:                                    # what you told him about yourself on other days (memory.json)
        messages += [{"role": "user", "content": _TAG["en"] + "(Things I told you about myself before. They are true: "
                      "use them when they fit.) " + " / ".join(known)},
                     {"role": "assistant", "content": "Got it. I remember all of that about you."}]
    if _facts:
        messages += [{"role": "user", "content": _TAG["en"] + "Remember these things I told you: " + " / ".join(_facts)},
                     {"role": "assistant", "content": "Got it. I will remember all of that."}]
    return messages + _history + [{"role": "user", "content": said}]


# Said to the AI brain when it promised something ("I will play it right away") or pretended ("I have closed it")
# without writing a DO line.
PROMISED = ("(You said you would do it, or that you did it, but nothing happened, because you did not write a DO line. "
            "If it is one of your actions, write the DO line now. If it is not, say in one short sentence that you can't.)")


def ask(text, language, name="", in_words=False, screen=None):
    """Ask the AI brain. The answer comes piece by piece, while the model is still writing:

        ("say", one sentence to speak)   - up to three of these, or
        ("do", a simple command sentence)

    So Jarvis can start speaking the first sentence while the model writes the second.
    If the AI brain is not available, nothing comes out at all.
    in_words=True asks for an answer in words (for when its command made no sense: a song for "tell me a story").
    screen = the text that Jarvis's eyes read on your screen, around the mouse pointer ("what is this?").
    """
    if not ready:
        return
    said = _user(text, language)
    question = said + (" (Answer this yourself, in words. Do not write a DO line.)" if in_words else "")
    if screen is not None:
        # The AI brain gets the text of the screen together with your question. Its memory of the conversation
        # keeps only a short note of it (the whole text every time would fill the memory up quickly).
        note = f'(After your last command you told the user: "{_pending}") ' if _pending else ""
        pointed = next((line[3:] for line in screen.split("\n") if line.startswith(">> ")), "")
        if pointed:      # (a small AI model mixes lines up, so the line you point at is told to it twice)
            shown = (f'(I am showing you my screen. My mouse pointer is on this line: "{pointed}". Here it is with the '
                     f"lines around it, marked with >> :\n{screen}\n)")
            task = "Answer about the line my pointer is on; the other lines only help you to understand it."
        else:
            shown = f"(I am showing you my screen. This is the text on it around my mouse pointer:\n{screen}\n)"
            task = "Answer from that text."
        tongue = " Reply in Hindi, in Devanagari script." if language == "hi" else ""
        question = (f"{_TAG[language]}{note}{shown} {text} ({task} Use what you know too. One or two short "
                    f"sentences, in words. Do not write a DO line.{tongue})")
        said = f"{_TAG[language]}{note}(I showed you my screen for this.) {text}"
    body = {"model": MODEL, "messages": _messages(question, name), "stream": True, "think": False,
            "keep_alive": "30m", "options": {**_SETTINGS, "num_predict": 140 if screen is not None else 110,
                                             "temperature": TEMPERATURE}}
    request = urllib.request.Request(SERVER + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    spoken = []      # the pieces already handed to Jarvis
    sentences = 0    # how many whole sentences that is
    waiting = ""     # what the model has written since then
    try:
        with urllib.request.urlopen(request, timeout=120) as stream:
            for line in stream:                  # the model sends its answer a few letters at a time
                piece = json.loads(line)
                waiting += piece.get("message", {}).get("content", "")
                finished = piece.get("done", False)
                if not spoken:                   # sometimes it starts with a tag of its own, like "[आप]": drop it
                    if re.match(r"\s*\[[^\]\n]{0,15}$", waiting) and not finished:
                        continue                 # (the tag is not complete yet)
                    waiting = re.sub(r"^\s*\[[^\]\n]{0,15}\]\s*", "", waiting)
                    # ...or it repeats the note about its last command "(After your last command ...)": drop that too
                    start, note = waiting.lstrip().lower(), "(after your last command"
                    if not finished and start.startswith("(") and ")" not in start \
                            and (note.startswith(start) or start.startswith(note)):
                        continue                 # (the note is not complete yet)
                    waiting = re.sub(r"^\s*\(After your last command[^)]*\)\s*", "", waiting, flags=re.I)
                if len(waiting.strip()) < 4 and not finished:
                    continue                     # too early to tell a command from a sentence
                if re.match(r"\s*DO\s*:", waiting, re.I) or "DO:" in waiting:
                    if not finished:
                        continue                 # a command: wait until it is complete
                    command = re.search(r"\bDO\s*:\s*([^\n]+)", waiting, re.I)
                    if command:
                        yield "do", command.group(1).strip(" .\"'")
                    return
                if finished and not spoken and re.fullmatch(r"[a-z0-9 ,']{4,80}", waiting.strip()):
                    yield "do", waiting.strip()  # all small letters and no full stop: a command, and the
                    return                       # model forgot to write "DO:" in front of it
                # Hand over every piece that is complete: a whole sentence,
                # or the first part of a long sentence, up to a comma.
                while sentences < 3:
                    ready_part = _SENTENCE.match(waiting) or _LONG_START.match(waiting)
                    if not ready_part and not spoken:
                        ready_part = _QUICK_START.match(waiting) or _BEFORE_JOIN.match(waiting)
                    if not ready_part and finished and waiting.strip():
                        ready_part = re.match(r"\s*(.+)()", waiting, re.S)
                    if not ready_part:
                        break
                    part, waiting = _speakable(ready_part.group(1), language), ready_part.group(2)
                    if part:
                        sentences += part[-1] in ".!?।"
                        spoken.append(part)
                        yield "say", part
                if finished or sentences >= 3:
                    break
    except (OSError, ValueError):
        pass                                     # Ollama stopped answering: say what we have
    finally:                                     # (also when you stop Jarvis in the middle of his answer)
        if spoken:                               # (a command is put into the memory by Jarvis, once it is done)
            _add(said, " ".join(spoken))


# ---------------------------------------------------------------- looking at the screen

_LOOKER = """You are Jarvis, a friendly voice assistant who lives in the user's laptop. The picture is the user's laptop screen at this moment, or the part of it around the mouse pointer: a small red ring marks what the user points at. Answer the user's question from what you really see in the picture. If they only ask you to look, say what the main thing on the screen is. Do not say that you are looking: start with the answer. Your reply is spoken aloud: use two or three short sentences, no lists, no emoji and no symbols. If the thing they ask about is not on the screen, or it is too small to read, say so honestly, and never make something up. Every message of the user starts with [English] or [Hindi]: that is the language you must reply in. For [Hindi], reply in Hindi written in Devanagari script, politely with आप; common English words may stay in English letters."""
LOOK_SECONDS = 10  # about how long the SLOW way takes on this laptop: studying a picture (Jarvis tells you, so that
#                    you don't think he is stuck). Text on the screen goes the fast way: eyes.py reads it, ask() answers.


def see(question, picture, language):
    """Show the AI brain a picture of the screen (from eyes.look) and ask it your question about it.

    The answer comes sentence by sentence, like in ask(). The picture is only inside this one request to the
    Ollama on this laptop: it is not saved and it is not kept in the AI brain's memory of the conversation.
    """
    if not ready:
        return
    body = {"model": MODEL, "stream": True, "think": False, "keep_alive": "30m",
            "messages": [{"role": "system", "content": _LOOKER},
                         {"role": "user", "content": _TAG[language] + question, "images": [picture]}],
            "options": {**_SETTINGS, "num_predict": 160, "temperature": 0.3}}
    request = urllib.request.Request(SERVER + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    sentences, waiting, started = 0, "", False
    try:
        with urllib.request.urlopen(request, timeout=300) as stream:
            for line in stream:
                piece = json.loads(line)
                waiting += piece.get("message", {}).get("content", "")
                finished = piece.get("done", False)
                if not started:                  # it likes to repeat the tag "[English]" first: drop it
                    if re.match(r"\s*\[[^\]\n]{0,15}$", waiting) and not finished:
                        continue                 # (the tag is not complete yet)
                    waiting = re.sub(r"^\s*\[[^\]\n]{0,15}\]\s*", "", waiting)
                    started = bool(waiting.strip())
                while sentences < 4:
                    ready_part = _SENTENCE.match(waiting) or _LONG_START.match(waiting)
                    if not ready_part and finished and waiting.strip():
                        ready_part = re.match(r"\s*(.+)()", waiting, re.S)
                    if not ready_part:
                        break
                    part, waiting = _speakable(ready_part.group(1), language), ready_part.group(2)
                    if part:
                        sentences += part[-1] in ".!?।"
                        yield part
                if finished or sentences >= 4:
                    break
    except (OSError, ValueError):
        pass                                     # Ollama stopped answering: Jarvis says what he has


# ---------------------------------------------------------------- writing for you

_WRITER ="""You are a writing helper for a school student in India. Write exactly what the user asks for, in simple and correct {language}. Give only the text itself: no title line unless asked, no comments before or after, no markdown and no symbols like * or #. Keep it short, about 100 words, unless the user asks for a number of lines or words. For a letter or application use the usual format with short lines."""


def write(request, language):
    """The AI brain writes an essay, poem, letter... The text comes in small pieces while it is being written.

    request is your own sentence ("write an essay on my school"); language is "en" or "hi".
    """
    if not ready:
        return
    rules = _WRITER.format(language="Hindi (in Devanagari script)" if language == "hi" else "English")
    body = {"model": MODEL, "stream": True, "think": False, "keep_alive": "30m",
            "messages": [{"role": "system", "content": rules}, {"role": "user", "content": request}],
            "options": {**_SETTINGS, "num_predict": 420, "temperature": 0.7}}
    request_ = urllib.request.Request(SERVER + "/api/chat", data=json.dumps(body).encode(),
                                      headers={"Content-Type": "application/json"})
    started = False
    try:
        with urllib.request.urlopen(request_, timeout=180) as stream:
            for line in stream:
                piece = re.sub(r"[*#`]", "", json.loads(line).get("message", {}).get("content", ""))
                if not started:
                    piece = piece.lstrip()       # no empty lines at the very top
                if piece:
                    started = True
                    yield piece
    except (OSError, ValueError):
        pass


# ---------------------------------------------------------------- your name

def _memory():
    try:
        kept = json.loads(MEMORY.read_text(encoding="utf-8"))
        return kept if isinstance(kept, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(memory):
    try:
        MEMORY.write_text(json.dumps(memory, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def name():
    """Your name, if you have told Jarvis ("My name is ..."), otherwise ""."""
    return str(_memory().get("name", ""))


def remember_name(new_name):
    memory = _memory()
    memory["name"] = new_name
    _keep(memory)


# ---------------------------------------------------------------- what you told him about yourself

ABOUT_MAX = 40                                   # he keeps the newest 40 things
# Sentences that tell something about you: "my favourite game is chess", "I love cricket", "mera exam monday ko hai".
_ABOUT_ME = [
    r"^my (?!name\b)((?:\w+ ){0,4}?\w+) (?:is|are|was|were|will be) (?:.+)$",
    r"^i (?:am|m) (?:in class|in grade|in std|in standard|a |an |\d+ years?|from|learning|studying|good at|bad at|scared of|"
    r"afraid of|a fan of|preparing|going to)(?:.+)$",
    r"^i (?:really |also |just )?(?:like|love|hate|dont like|do not like|enjoy|play|study|live|go to|want to be|want to become|"
    r"have a|have an|have two|have three|support|am learning|watch|read|collect)\b(?:.+)$",
    r"^(?:mera|meri|mere) ((?:\w+ ){0,3}?\w+) (?:.+ )?(?:hai|hain|tha|thi|the|hoga|hogi)$",
    r"^(?:mujhe|muje) (?:.+ )?(?:pasand hai|pasand hain|accha lagta hai|achha lagta hai|achchha lagta hai|nahi pasand|"
    r"pasand nahi|bahut pasand)(?: hai)?$",
    r"^(?:main|mai|me) (?:.+ )?(?:padhta|padhti|rehta|rehti|khelta|khelti|seekh raha|seekh rahi|banna chahta|banna chahti)"
    r"(?: hoon| hu| hun)?$",
]
_QUESTION = re.compile(r"^(?:what|which|who|whom|whose|when|where|why|how|do|does|did|is|are|can|could|will|would|should|"
                       r"kya|kaun|kaunsa|kaun sa|kab|kahan|kyun|kaise|kitna|kitni|kitne)\b|\b(?:kya|kaun|kab|kahan|kyun|kaise)\b.*\b(?:hai|hain|tha|thi)$")


def about():
    """What you told Jarvis about yourself on other days."""
    return [str(fact) for fact in _memory().get("about", [])][-ABOUT_MAX:]


def notice(text):
    """You said something about yourself ("my favourite game is chess"): keep it, so he still knows it tomorrow.
    Only when "Remember what you tell him" is on in Settings. Returns True when it was kept."""
    if not settings.get("remember") or "?" in text:
        return False
    said = " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("'", "")).split())
    said = re.sub(r"^(?:jarvis |hey jarvis |by the way |btw |actually |and |also |so |well |you know |listen |suno |"
                  r"accha |achha |acha |dekho )+", "", said)
    if not said or _QUESTION.search(said) or len(said.split()) > 25:
        return False
    for way in _ABOUT_ME:
        match = re.match(way, said)
        if match:
            fact = " ".join(text.strip().rstrip(".!।").split())
            fact = re.sub(r"^\W*(?:(?:hey )?jarvis|by the way|btw|actually)[\s,]+", "", fact, flags=re.I)
            subject = match.group(1) if match.groups() else None     # "my favourite game ..." replaces the old one
            memory = _memory()
            facts = [old for old in memory.get("about", []) if old.lower() != fact.lower() and not (
                subject and re.match(rf"^(?:my|mera|meri|mere) {re.escape(subject)}\b", old.lower()))]
            memory["about"] = (facts + [fact])[-ABOUT_MAX:]
            _keep(memory)
            return True
    return False


def forget_me():
    """'Forget everything about me': your name and what you told him are wiped (your notes stay)."""
    memory = _memory()
    for key in ("name", "about"):
        memory.pop(key, None)
    _keep(memory)
    forget()
