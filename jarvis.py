"""JARVIS - your own voice assistant that understands Hindi and English.

Stage 4 of 6: Jarvis can SPEAK, LISTEN, OBEY commands and CHAT with you, and wakes up when you say "Hey Jarvis".
Say "Hey Jarvis" - or press Enter in his window, or Ctrl + Alt + J in ANY window - and say something.

The parts of Jarvis:
    ears.py    hears what you say             mouth.py   speaks the answer
    wake.py    waits for "Hey Jarvis"
    brain.py   quick brain: which command?    chat.py    AI brain: chatting, writing, hard sentences
    hands.py   does things on the laptop      fingers.py types, clicks and handles windows
    files.py   files, folders and notes       draw.py    draws pictures in Paint
    music.py   finds and plays videos         apps.py    apps, websites and folders
    senses.py  reads the laptop's hardware    talk.py    ready-made small talk and jokes
"""
import ctypes
import io
import os
import queue
import random
import re
import sys
import threading
import time
import wave
import winsound
from ctypes import wintypes
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

import apps
import brain
import browser
import chat
import draw
import ears
import eyes
import files
import fingers
import hands
import mouth
import music
import senses
import talk
import face
import settings
import switches
import wake

HOTKEY = "J"                                        # Ctrl + Alt + this letter: Jarvis listens, in whatever window you are
# "Hey Jarvis" wakes him up, like the hotkey. False = only Enter and the hotkey (then the wake ear is switched off).
WAKE_WORD = True
WAKE_LEAD = 1.6     # after "Hey Jarvis", the recording starts this many seconds before the wake ear was sure (so it
#                     holds the whole name and the start of your command; the brain leaves the name out)
# Each time he wakes up (by "Hey Jarvis" or the hotkey) Jarvis takes one quick look at your screen, while you talk.
# Then "what is this?" or "who sings this song?" is answered from what was in front of you. The look stays in memory
# only until your command is done: it is never saved or sent anywhere. False = he looks only when you ask him to.
LOOK_ON_WAKE = True
# After his answer you may say one more thing without "Hey Jarvis", within this many seconds. 0 = always say his name.
# (Not while a song or video plays on the laptop: its words would be taken for yours.)
FOLLOW_UP = 5
# Jarvis's own window (face.py): a glowing ring that shows what he does, what you said and his answer, a Talk button
# and a box to type in. False = only this black window.
WINDOW = True
LOG = Path(__file__).parent / "jarvis_log.txt"       # a diary of what Jarvis heard and did (only when DIARY is True)
# The diary is switched OFF: Jarvis writes down nothing of what you say. With True he writes every sentence he heard
# and what he did with it into the file above (it stays on this laptop). That helps to find out why he got something wrong.
DIARY = False
chat.DIARY = DIARY                                  # (the AI brain must know it too, to answer honestly)
LONG_WAIT = 60                                     # "wait" up to this many seconds: Jarvis just waits. Longer: a timer.

CAN_DO = """
Things you can say, in English, Hindi or Hinglish:
  WAKE UP    Say "Hey Jarvis" or "Okay Jarvis", wait for the "ta-ding", then your command.   Or all at once: Hey Jarvis, open Notepad.
             (Or press Enter here, or Ctrl+Alt+J in any window.)
             After his answer you can say one more thing within 5 seconds, without his name.
  SLEEP      Go to sleep.   So jao.   (He stops listening for his name.)   Wake up.   Utho.   (Press Ctrl+Alt+J first.)
  WINDOW     His window shows what he does (blue: waiting, green: listening, orange: thinking, cyan: talking, grey:
             asleep). Its mic button is the same as Ctrl+Alt+J, and you can type a command into its box. The
             button at the bottom of its left bar makes it big or small; the pin keeps it on top. It can be
             maximized, and the gear opens Settings (always listen, personality, ta-ding, voice speed and more).
  ABOUT YOU  My favourite game is chess.   (He remembers it, only on this laptop.)   What do you know about me?
             Forget everything about me.   Personality in Settings: Witty, Buddy or Calm.
  MUSIC     Play Kesariya.   YouTube par Arijit Singh ke gaane chalao.   Play a random song.
             Play the latest song of Arijit Singh.   Next song.   Pause.   Resume.   Gaana band karo.   Which song is this?
  APPS       Open YouTube.   Calculator kholo.   Open Paint.   Close Notepad.   Open cricbuzz.com.
             Open Chrome with Papa's profile.   Search YouTube for funny cats.   Close Chrome and Notepad.
  MANY       Open Chrome for ten seconds and then close it.   Open Notepad, type hello and press Enter.
  IN ONE GO  Chrome kholo, das second ruko, phir band kar do.   Open Chrome 3 times.   Do it again.
             Do the same with Calculator.   Close Notepad after 5 minutes.   Type hello 5 times.
  FILES      Make a folder called Homework.   Desktop par Maths naam ka folder banao.   Open the Homework folder.
             Rename the folder Homework to Science.   Delete the folder Science.   What is in my Downloads?
             Open the file report in my school folder with Chrome.   Go to my AI folder.   Open that file in Notepad.
  WRITING    Type hello world.   Note likho ki kal maths ka test hai.   Read my notes.   Remove my last note.
             Write an essay on my school.   Diwali par ek nibandh likho.   (The AI brain writes it in Notepad.)
             Open ChatGPT and write a question in it.   How many words did you write?
  DRAWING    Draw a house.   Paint mein ek ped banao.   Draw a scenery.   What can you draw?   Clear the drawing.
  WINDOWS    Minimize Chrome.   Notepad ko maximize karo.   Go to Paint.   Chrome wapas lao.   Close Chrome.
             Minimize this.   Maximize.   Close this window.   Switch window.   Which apps are open?
             Minimize everything.   Bring everything back.   Maximize VS Code.   Minimize yourself.
  TABS       New tab.   Open 3 new tabs.   Close tab.   Close the YouTube tab.   Go to tab 2.   Next tab.
             Close the second tab.   Close all other tabs.   Which tabs are open?   Reopen the closed tab.
             Open google.com in a new tab.   Open history in Chrome.   Find science on this page.
  KEYS       Scroll down.   Copy.   Paste.   Select all.   Undo.   Save.   Press Enter.   Press Ctrl Shift T.
             Alt F4 dabao.   Click on File.   Read this.   Open the run box.   Show notifications.
  VIDEO      Skip 30 seconds.   Go back 10 seconds.   10 second aage karo.   Turn on captions.
  SWITCHES   Turn off Bluetooth.   Wifi chalu karo.   Is Bluetooth on?   Open Bluetooth settings.
             Change the wallpaper.   Open your settings.   (Airplane mode, hotspot and night light: he opens
             their page in Settings, because Windows does not let him flip them.)
  SEARCH     Search for Maggi recipe.   Google par cricket score search karo.   Weather.   News.
  SOUND      Volume up.   Aavaaz kam karo.   Set volume to 40.   Decrease the volume by 10.   Make it 35.
             What is the volume?   Mute.   Unmute.   Mute for ten seconds.
  SCREEN     Brightness badhao.   Set brightness to 60.   Take a screenshot.   Show desktop.   Dark mode.   Light mode.
  EYES       Put the mouse pointer on something, press Ctrl+Alt+J and ask:   What is this?   What's that?
             Explain this.   What does this mean?   Ye kya hai?   Iska matlab kya hai?   Look at my screen.
             (He reads the words around the pointer: a few seconds. A photo or a diagram takes about 10 seconds.
              He takes one quick look each time he wakes up. It is never saved or sent anywhere.)
  LAPTOP     What is the time?   Aaj kaun sa din hai?   Battery kitni bachi hai?   How much storage is left?
             Lock the laptop.   Sleep.   Shut down.   Restart.   (Jarvis asks "yes or no" before these three.)
  HARDWARE   System status.   Battery health.   How much RAM is used?   How busy is the processor?
             Is the internet working?   Laptop garam hai kya?   Why is my laptop slow?   Which laptop is this?
  HELPERS    Set a timer for 5 minutes.   Remind me to drink water in 10 minutes.   What is 25 times 4?
             Wake me up at 7.   Subah 6 baje ka alarm lagao.   Remind me at 5 pm to call grandma.
             Start the stopwatch.   How much time is on the stopwatch?   Stop the stopwatch.
             What day is tomorrow?   Kal kaun sa din hoga?   Take my photo.   Record my screen.   Sign out.
             Open Notepad and type hello.   (two commands in one go)
  TALK       Hello.   How are you?   Tell me a joke.   Ek fact batao.   Sing a song.   My name is ...
             Laugh five times.   Say hello.   What are your limits?   Is this conversation stored anywhere?
             Do you need the internet?   Can you copy my voice?
             Remember that my bus comes at seven.   Or ask and say anything! (He remembers what was said before.)
  PRIVACY    Forget this conversation.   (Your voice is never kept, and nothing you say leaves this laptop.)
  STOP       Goodbye.            (Press Enter or the hotkey while Jarvis talks, and he stops to listen.)"""

# What the AI brain is allowed to start. (Deleting and shutting down need your own clear words, and Jarvis asks
# "yes or no" first. Closing an app is allowed when YOUR sentence has a closing word in it: see ai_may.
# Without such a word Jarvis asks you first: see think_hard.)
AI_MAY_DO = {"play", "play latest", "random song", "next song", "pause", "resume", "stop music", "open", "volume up",
             "volume down", "brightness up", "brightness down", "time", "day", "battery", "talk", "search", "screenshot",
             "storage", "make folder", "look in", "note", "read notes", "draw", "can draw", "compose", "website", "timer",
             "remind", "app window", "show desktop", "restore all", "sense", "open new", "open apps", "sing",
             "set volume", "set brightness", "change volume", "change brightness", "volume", "mute", "unmute", "wait",
             "open path", "chrome profile", "youtube search", "type", "keys", "count words", "laugh", "say",
             "open notes", "write again", "dark mode", "light mode"}
# The AI brain may also LOOK at the screen ("see") - but only when your own sentence points at something in front
# of you (see ai_may). Otherwise every strange question would cost twenty seconds of looking.
_POINTING = re.compile(r"\b(?:this|these|here|screen|display|in front of me|looking at|open right now|popped up|showing|"
                       r"ye|yeh|yahan|yaha|idhar|isme|ismein|isko|ise|saamne|samne)\b", re.I)
_CLOSING =re.compile(r"\b(?:close|closed|band|bandh|shut|exit|quit|kill|cut|terminate|end|hatao|hata)\b", re.I)
# Commands that are about the volume or the brightness. After one of them, "make it 35" and "a little more" make sense.
_LEVELS = {"volume up": "volume", "volume down": "volume", "set volume": "volume", "change volume": "volume",
           "volume": "volume", "mute": "volume", "unmute": "volume", "brightness up": "brightness",
           "brightness down": "brightness", "set brightness": "brightness", "change brightness": "brightness"}
# Things Jarvis only does after your "yes". He never does them later by himself (see do_all).
_RISKY = {"close all", "close like", "delete", "delete all", "delete note", "forget", "sleep", "empty bin", "sign out"}
# File endings an app likes. When several files fit your words equally well, the one the app can show wins.
_LIKES = {"browser": (".html", ".htm", ".pdf", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".mp4", ".txt"),
          "notepad.exe": (".txt", ".md", ".csv", ".json", ".py", ".html", ".log"),
          "code": (".py", ".html", ".js", ".css", ".json", ".md", ".txt"), "mspaint.exe": (".png", ".jpg", ".jpeg", ".bmp"),
          "winword.exe": (".docx", ".doc", ".rtf", ".txt"), "excel.exe": (".xlsx", ".xls", ".csv"),
          "powerpnt.exe": (".pptx", ".ppt"), "vlc.exe": (".mp4", ".mkv", ".mp3", ".avi", ".wav"),
          "wmplayer.exe": (".mp4", ".mp3", ".wav"),
          None: (".pdf", ".docx", ".txt", ".html", ".xlsx", ".pptx", ".png", ".jpg", ".mp4", ".mp3", ".csv", ".md")}
_NEWEST = {"newest", "latest", "last", "recent", "most recent", "new", "naya", "nayi", "sabse nayi", "sabse naya"}

# Names for the window Jarvis himself lives in (when it has no better name).
_MY_WINDOW = {"jarvis", "terminal", "windows terminal", "powershell", "windows powershell", "command prompt", "cmd",
              "console"}

SIMPLE = {      # commands that are one job, and give back the two sentences to say
    "time": hands.tell_time, "day": hands.tell_day, "battery": senses.battery,
    "volume up": lambda: hands.change_volume(+1), "volume down": lambda: hands.change_volume(-1),
    "unmute": hands.unmute, "volume": hands.tell_volume,
    "brightness up": lambda: hands.change_brightness(+1), "brightness down": lambda: hands.change_brightness(-1),
    "screenshot": hands.take_screenshot,
    "cancel shutdown": hands.cancel_shutdown, "cancel timer": hands.cancel_timers,
    "weather": hands.show_weather, "news": hands.show_news,
    "storage": files.space, "clear drawing": draw.clear,
    "dark mode": lambda: hands.dark_mode(True), "light mode": lambda: hands.dark_mode(False),
}

# After these keys Jarvis stays quiet: you often want them several times in a row.
QUIET_KEYS = {"scroll down", "scroll up", "up", "down", "left", "right", "zoom in", "zoom out", "space", "backspace",
              "enter", "tab", "next tab", "previous tab"}

_last = None                # the last command, for "again" / "ek aur"
_last_plan = None           # all the commands of your last sentence, for "do it again" / "do the whole task again"
_written = ""               # the text Jarvis typed or wrote last, for "how many words is it?" and "write it in ChatGPT"
_last_path = None           # the file or folder Jarvis found last, for "open THAT file in Chrome"
_last_youtube = None        # (what you last searched on YouTube, when), for "play the first one"
_missed = False             # the last command found nothing to work on ("minimize Chrome", but no Chrome is open)
_quiet = False              # True while a command is done for the 2nd, 3rd ... time: Jarvis does not say it all again
_wanted = None              # the last song you asked for, so that "play it" knows what "it" is
_said = []                  # what Jarvis said aloud during the command that is going on (the AI brain is told)
_put_away = []              # the windows that "minimize everything" put away, for "bring everything back"
_spoke_of = []              # the windows of your last window command, so that "it" can mean them: "open it again"
_ai_waking = None           # the background job that loads the AI brain
_events = queue.Queue()     # what you did at the keyboard: a typed line, or "" for Enter / the hotkey / "Hey Jarvis"
_pressed = 0.0              # the moment you last pressed Enter or the hotkey (the ears start listening from there)
_idle = False               # True while Jarvis waits for you (only then may "Hey Jarvis" wake him up)
_woken = False              # True when the last "" came from "Hey Jarvis" (then _pressed is where the name ended)
_asleep = False             # "go to sleep": he does not listen for "Hey Jarvis" until you say "wake up" (the hotkey works)
_wake_on = False            # is the wake ear running at all?
_speaker = None             # the speaker ear (wake.py): what the laptop itself plays


# ---------------------------------------------------------------- small helpers

def greeting():
    """Pick the right greeting for the time of day."""
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def log(line):
    """Write one line into Jarvis's diary. Handy for finding out later what went wrong."""
    if not DIARY:
        return
    try:
        with open(LOG, "a", encoding="utf-8") as diary:
            diary.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")
    except OSError:
        pass


def _tone(*pitches):
    """A short, soft sound made of a few notes, ready to play."""
    rate = 22050
    # A Bluetooth speaker (like a JBL) needs a moment to wake up when a sound starts, and it swallows that moment.
    # So the notes come after 0.3 seconds of a hiss too quiet to hear, which wakes the speaker first.
    notes = [np.random.default_rng(7).uniform(-1, 1, int(rate * 0.3)) * 0.0003]
    for pitch in pitches:
        moments = np.arange(int(rate * 0.09)) / rate
        notes.append(np.sin(2 * np.pi * pitch * moments) * np.hanning(len(moments)) * 0.3)
    box = io.BytesIO()
    with wave.open(box, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes((np.concatenate(notes) * 32767).astype("<i2").tobytes())
    return box.getvalue()


I_LISTEN, I_HEARD = _tone(660, 880), _tone(880, 660)      # "ta-ding": speak now.  "ding-ta": got it.


def blip(sound):
    """A short sound. It plays beside everything else, so Jarvis never has to wait for it."""
    threading.Thread(target=winsound.PlaySound, args=(sound, winsound.SND_MEMORY), daemon=True).start()


def speak(text, keep=True):
    """Say something aloud (mouth.py does the work), and keep in mind that it was said."""
    if isinstance(text, str):
        if _quiet:                               # the same command once more ("open Chrome 5 times"): once is enough
            return True
        _said.append(text)
    return mouth.speak(text, keep)


def _in_background():
    """Is this a job that Jarvis does later, by a timer? Then he can't ask you anything."""
    return threading.current_thread() is not threading.main_thread()


def stop_asked():
    """Did you press Enter or the hotkey just now? During a long job that means: stop."""
    return not _events.empty()


def next_line(prompt):
    """Show a prompt and wait until you type a line, press Enter, or press the hotkey. "" means: listen to me."""
    global _idle
    print(prompt, end="", flush=True)
    face.state("asleep" if _asleep else "waiting")
    _idle = True
    mic_as_wanted()
    try:
        line = _events.get()
    finally:
        _idle = False
    while line == "" and not _events.empty() and _events.queue[0] == "":
        _events.get()                            # Enter pressed twice counts once
    return line


def say(sentences, language):
    """sentences = (English, Hindi). Jarvis answers in the language you spoke."""
    speak(sentences[1] if language == "hi" else sentences[0])


def may_i(question, language, typed):
    """For risky things Jarvis asks first, and only a clear "yes" counts."""
    if _in_background():                         # a job done later by a timer: nobody can be asked, so the answer is no
        print(f"   (Not done, because I could not ask you: {question[0]})")
        return False
    say(question, language)
    if typed:
        answers = [next_line("   Type yes or no: ")]
    else:
        print("Listening for yes or no...")
        ears.listen(fresh=True)
        answers = ears.last_guesses
        print("You said:", answers[0] if answers else "(nothing)")
    return brain.yes_or_no(answers) is True


_NEVER_MIND = re.compile(r"^(?:no|nope|nothing|cancel|cancel it|never ?mind|leave it|forget it|nahin?|nai|kuch nahin?|"
                         r"rehne do|rahne do|chhodo|chodo|jaane do)(?: (?:please|thanks|thank you|jarvis|ji))*$")


def hear(question, language, typed):
    """Ask you something, and give back what you answered (as text). "" if you said nothing, or "never mind"."""
    if _in_background():
        return ""
    say(question, language)
    if typed:
        text = next_line("   Type it: ").strip()
    else:
        print("Listening...")
        text = ears.listen(fresh=True)[0].strip()
        print("You said:", text or "(nothing)")
    if _NEVER_MIND.match(brain.plain(text)):     # "no", "nothing", "rehne do": you changed your mind
        return ""
    return text[:-1] if text.endswith(".") else text


def use_window(language):
    """Bring the window your command is meant for to the front. Returns it - or None, after saying why not."""
    window = fingers.target()
    if window is None or not fingers.focus(window):
        say(("I don't know which window you mean. Click on it once, and tell me again.",
             "मुझे समझ नहीं आया कि कौन सी window। एक बार उस पर click कीजिए, और फिर बोलिए।"), language)
        return None
    return window


def not_found(name, language):
    print(f'   I looked in your Desktop, Documents, Downloads, Pictures, Music and Videos for "{name}".')
    say((f"Sorry, I could not find {name} in your folders.", f"माफ़ कीजिए, {name} मुझे आपके folders में नहीं मिला।"), language)


# ---------------------------------------------------------------- bigger jobs

def play(video, language, query="", newest=False):
    """Say what is coming, then start it in the player window. newest=True: also say how old the video is."""
    if video is None and query:
        music.search_page(query)
        say(("I could not pick a video myself, so I opened the search for you.",
             "मैं खुद video नहीं चुन पाया, इसलिए search खोल दिया।"), language)
    elif video is None:
        say(("I can't reach YouTube. Is the internet on?", "YouTube तक नहीं पहुँच पा रहा। Internet चालू है क्या?"), language)
    else:
        print(f"   Video: {video['title']}")
        name = music.short_title(video)
        age = music.how_old(video) if newest else None
        if age:                                  # "the latest song": tell how new it really is
            say((f"Playing {name}. It came out {age[0]}.", f"{name} चला रहा हूँ। यह {age[1]} आया था।"), language)
        else:
            say((f"Playing {name}.", f"{name} चला रहा हूँ।"), language)
        if not music.show(video):
            print("   (The video is open, but I can't tell if it started. Click play if it stays silent.)")
    music.forget_hush()


def ring(language, about=None):
    """A timer is over. about = what Jarvis should remind you of (if anything)."""
    for _ in range(3):
        winsound.Beep(880, 250)
    if about:
        print(f"   REMINDER: {about}")
        say((f"Time is up! Here is your reminder: {about}.", f"Time पूरा हो गया! आपका reminder है: {about}."), language)
    else:
        say(("Time is up! Your timer is finished.", "Time पूरा हो गया! आपका timer खत्म हुआ।"), language)


def read_aloud(text, language):
    """Read some text aloud (not more than about a minute of it)."""
    text = " ".join(text.split())
    if not text:
        say(("I found no text to read. Select some text first.", "पढ़ने को कुछ नहीं मिला। पहले कुछ text select कीजिए।"), language)
        return
    if len(text) > 700:                          # stop at the end of a sentence
        text = text[:700]
        text = text[:max(text.rfind("."), text.rfind("।"), 300) + 1]
    speak(chat._speakable(text, language), keep=False)


def read_notes(language):
    notes = files.notes()
    if not notes:
        say(("You have no notes yet. Say: take a note, and then what I should write.",
             "अभी कोई note नहीं है। बोलिए: note likho, और फिर जो लिखना है।"), language)
        return
    print("   Your notes (the newest last):")
    for note in notes[-10:]:
        print("     -", note)
    count = hands.in_words(len(notes))
    say((f"You have {count} note{'s' if len(notes) != 1 else ''}. They are on the screen.",
         f"आपके पास {count} note हैं। वे screen पर हैं।"), language)
    if ears.language_of(notes[-1]) == "en":      # the voice can only read English letters as English
        say((f"The last one says: {notes[-1]}", f"आख़िरी note है: {notes[-1]}"), language)


def type_it(text, language, typed):
    """Type text into the window you were using."""
    if not text:
        text = hear(("What should I type?", "बताइए, क्या type करना है?"), language, typed)
        if not text:
            say(("Okay, nothing then.", "ठीक है, कुछ नहीं।"), language)
            return
    global _written
    window = use_window(language)
    if window is None:
        return
    if fingers.type_text(text, window):
        _written = text
        say(("Typed.", "Type कर दिया।"), language)
    else:
        say(("I stopped typing, because another window came in front.",
             "मैंने typing रोक दी, क्योंकि बीच में दूसरी window आ गई।"), language)


def notepad_page():
    """Open Notepad with an empty page, in front. Returns its window, or None."""
    before = set(hands.windows_titled("Notepad"))
    try:
        os.startfile("notepad.exe")
    except OSError:
        return None
    window = None
    for _ in range(30):                          # wait up to 6 seconds for the new window
        time.sleep(0.2)
        new = [w for w in hands.windows_titled("Notepad") if w not in before]
        if new:
            window = new[0]
            break
    if window is None:                           # Notepad put it into a window that was already open
        windows = hands.windows_titled("Notepad")
        window = windows[0] if windows else None
    if window is None or not fingers.focus(window):
        return None
    time.sleep(0.6)
    if fingers.title_of(window) != "Untitled - Notepad":     # Notepad came back with your old text:
        fingers.press("ctrl", "n")                           # open a fresh page beside it
        time.sleep(0.6)
    return window if fingers.front() == window else None


def writing_window(target, language):
    """The window Jarvis should write into. Returns it, or None (after saying why not).

    target = None: a new, empty Notepad page.  "here": the window you were using.  Or an app's name: "ChatGPT".
    """
    if target is None:
        window = notepad_page()
        if window is None:
            say(("Sorry, I could not get Notepad ready.", "माफ़ कीजिए, Notepad तैयार नहीं हो पाया।"), language)
        return window
    if target == "here":
        return use_window(language)
    found = apps.find(target)
    if not found:
        say((f"I can't find the app {target}.", f"{target} नाम का app मुझे नहीं मिला।"), language)
        return None
    name, app = found
    windows = fingers.windows_of(name, app["close"], target)
    if not windows:                              # it is not open yet: open it, and wait until it is there
        say(hands.open_app(name, app), language)
        settle({"do": "open", "what": name, "app": app})
        windows = fingers.windows_of(name, app["close"], target) or [fingers.front()]
    window = windows[0]
    if not window or fingers.is_own(window) or not fingers.focus(window):
        say((f"I could not get {name} ready.", f"{name} तैयार नहीं हो पाया।"), language)
        return None
    fingers.remember(window)
    time.sleep(0.5)
    return window


def compose(request, text_language, language, target=None):
    """The AI brain writes what you asked for, and Jarvis types it while it is being written.

    target says where: None = a new Notepad page, "here" = the window you were using, or an app's name.
    """
    global _written
    if not chat.ready:
        say(("My thinking brain is not awake, so I can't write that now.",
             "मेरा सोचने वाला दिमाग़ अभी जागा नहीं है, इसलिए अभी नहीं लिख सकता।"), language)
        return
    window = writing_window(target, language)
    if window is None:
        return
    # Say it and start writing at the same time.
    start = ("Okay, I am writing it in Notepad.", "ठीक है, Notepad में लिख रहा हूँ।") if target is None else \
        ("Okay, I am writing it there.", "ठीक है, मैं वहाँ लिख रहा हूँ।")
    threading.Thread(target=say, args=(start, language), daemon=True).start()
    letters, all_typed, waiting, whole = 0, True, "", ""
    writer = chat.write(request, text_language)
    try:
        for piece in writer:                     # the text arrives a few letters at a time
            waiting += piece
            whole += piece
            if len(waiting) >= 12:               # type it a few words at a time
                if not fingers.type_text(waiting, window, more=True):
                    all_typed = False
                    break
                letters, waiting = letters + len(waiting), ""
        if all_typed and waiting.strip() and fingers.type_text(waiting.rstrip(), window, more=True):
            letters += len(waiting)
    finally:
        writer.close()                           # tell the AI brain to stop writing
        fingers.done_typing()                    # give your own copied text back
    if letters:
        _written = whole.strip()                 # for "how many words is it?" and "write it in ChatGPT"
    threading.Thread(target=chat.warm, daemon=True).start()      # let the AI brain re-read its chat rules meanwhile
    if not all_typed:
        say(("I stopped writing, because another window came in front.",
             "मैंने लिखना रोक दिया, क्योंकि बीच में दूसरी window आ गई।"), language)
    elif letters:
        say(("Done. Have a look.", "हो गया। देख लीजिए।"), language)
    else:
        say(("Sorry, I could not write that.", "माफ़ कीजिए, यह नहीं लिख पाया।"), language)


def click(name, language, twice=False):
    """Click where the mouse is, or on the button with this name in the window you were using."""
    window = use_window(language)
    if window is None:
        return
    if name:
        found = fingers.find_named(window, name)
        if not found:
            say((f"I can't see anything called {name} in this window.",
                 f"इस window में {name} नाम की कोई चीज़ मुझे नहीं दिखी।"), language)
            return
        print(f"   Clicking: {found[0]}")
        fingers.click(found[1], found[2])
    else:
        fingers.click_here()
    if twice:
        fingers.click_here()
    say(("Clicked.", "Click कर दिया।"), language)


def _it(minimized=False):
    """The window that "it" means: a window from your last window command, if it is still there."""
    for window in _spoke_of:
        if fingers.is_window(window) and (not minimized or fingers.is_minimized(window)):
            return window
    return None


def window_job(job, language):
    """Minimize, maximize, restore, close or switch a window: the one you are using, or the one we last talked about."""
    global _spoke_of
    if job == "switch":
        fingers.press("alt", "tab")
        return
    if job == "close" and (music._hushed or (music.player_is_open() and music.is_playing())):
        music.close_player()                     # "isko band karo" while a song plays means the song
        music.forget_hush()
        say(("Stopped.", "बंद कर दिया।"), language)
        return
    if job == "restore":                         # "open it again": the window Jarvis put away for you
        window = _it(minimized=True) or _it() or fingers.target()
    else:
        window = fingers.target()
        if window != fingers.front():            # no other window is in front, so "it" is the one we last talked about
            window = _it() or window
    if window is None:
        use_window(language)                     # says: I don't know which window
        return
    _spoke_of = [window]
    if job == "close":
        if fingers.is_own(window):               # "close it", just after "minimize VS Code": that is his own home
            say(("That is the window I live in, so I will leave it open. Say goodbye if you want me to stop.",
                 "वह तो मेरी अपनी window है, उसे खुला रहने देता हूँ। मुझे बंद करना हो, तो goodbye बोलिए।"), language)
            return
        say(("Okay, closing it.", "ठीक है, बंद कर रहा हूँ।"), language)
        fingers.close(window)
        return
    if job != "restore":
        fingers.show(window, job)
    if job != "minimize":
        fingers.focus(window)                    # (this also brings a minimized window back)
        fingers.remember(window)
    say(("Done.", "हो गया।"), language)


def app_window(job, name, said, app, language):
    """Minimize, maximize or bring to the front the window of an app you NAMED: "minimize Chrome".

    job is "minimize", "maximize" or "front". said = the words you used for the app.
    app = what apps.py knows about it (None for a name Jarvis doesn't know).
    """
    global _spoke_of, _missed
    # own=True: Jarvis's own window counts too. ("Maximize VS Code", when he runs inside VS Code's terminal.)
    windows = fingers.windows_of(name, app["close"] if app else "", said, own=True)
    mine = fingers.own_window()
    hindi = name = name.title() if name.islower() else name      # a name found by its sound: "google chrome"
    if mine and (name == "Jarvis" or (not windows and {name.lower(), said.lower()} & _MY_WINDOW)):
        windows, name, hindi = [mine], "my own window", "अपनी window"      # "maximize the terminal": the one he lives in
    if not windows and job == "front" and app:   # "go to Chrome", but Chrome is not open yet: then open it
        say(hands.open_app(name, app), language)
        return
    if not windows:
        _missed = True                           # (so that "... for 5 seconds" has nothing to undo afterwards)
        say((f"I can't see an open window of {name}.", f"{name} की कोई window अभी खुली नहीं है।"), language)
        return
    _spoke_of = windows                          # so that "open it again" knows what "it" is
    if job == "minimize":
        for window in windows:                   # an app can have several windows: all of them go down
            fingers.show(window, "minimize")
        say((f"Okay, I minimized {name}.", f"ठीक है, {hindi} को minimize कर दिया।"), language)
        return
    window = windows[0]                          # the one you used last
    if job == "maximize":
        fingers.show(window, "maximize")
    fingers.focus(window)
    if not fingers.is_own(window):
        fingers.remember(window)                 # "type hello" after this is meant for this window
    if job == "maximize":
        say((f"Okay, I maximized {name}.", f"ठीक है, {hindi} को बड़ा कर दिया।"), language)
    else:
        say((f"Here is {name}.", f"ये लीजिए, {hindi} सामने है।"), language)


def selected_text():
    """The text you have selected in the window you were using ("" if none). Your own copied text is put back."""
    yours, before = fingers.copied(), fingers.copy_count()
    fingers.press("ctrl", "c")                   # copy what you selected...
    time.sleep(0.4)
    text = fingers.copied() if fingers.copy_count() != before else ""
    if text and yours:
        fingers.put_copied(yours)                # ...and give back what you had copied yourself
    return text


# A question about something that cannot be READ (a photo, a diagram, a colour): then the AI brain has to study
# the picture itself, and that is the slow way.
_PICTURE_ASKED = re.compile(r"\b(?:picture|pictures|pic|photo|photos|image|images|diagram|drawing|logo|icon|colou?rs?|"
                            r"who is (?:this|that|he|she)|looks? like|face|animal|flower|bird|shape|map|"
                            r"tasveer|tasvir|chitra|rang|kaun hai|kiski photo)\b", re.I)
_ai_knows = False    # did the AI brain itself answer this sentence? (then it has the turn in its memory already)


_glance = None      # the quick look at the screen from the moment Jarvis woke up (or None)
_glancing = None    # (the thread that takes it, while you talk)
# Sentences that point at something in front of you ("who is the singer of this song?", "isko translate karo"). When the
# quick brain does not know them and Jarvis has just looked, the AI brain answers them from the look.
_POINTS = re.compile(r"\b(?:this|these|here|screen|video|page|song|article|website|channel|comment|post|email|message|"
                     r"error|photo|picture|image|chart|graph|paragraph|sentence|question|ye|yeh|ise|isko|isse|iska|"
                     r"iski|iske|isme|ismein|yahan|idhar)\b", re.I)


def glance():
    """The quick look when Jarvis wakes up: a picture of the screen and the words around your mouse pointer.

    Runs in its own thread while you are still talking, so it costs no time. Kept in memory only until your command
    is done (see forget_glance), never saved or sent. Not when Jarvis's own window is in front (you pressed Enter
    here): then look() fetches the window you used before, as always.
    """
    global _glance
    _glance = None
    if fingers.is_own(fingers.front()):
        return
    dots = eyes.grab()
    if dots is None:
        return
    point = eyes.pointer()
    try:
        written, words = eyes.read_around(dots, point)
    except Exception:
        written, words = None, 0
    _glance = {"dots": dots, "point": point, "written": written, "words": words}


def start_glance():
    global _glancing
    if LOOK_ON_WAKE and settings.get("look_on_wake"):
        _glancing = threading.Thread(target=glance, daemon=True)
        _glancing.start()


def the_glance():
    """The look from this wake-up (waits for it if it is still being taken), or None."""
    if _glancing is not None:
        _glancing.join(timeout=3)
    return _glance


def forget_glance():
    global _glance, _glancing
    _glance, _glancing = None, None


def look(question, language):
    """ "What is this?", "Look at my screen": Jarvis looks at the screen as it is at this moment.

    The fast way: Windows' text reader finds the words around your mouse pointer, and the AI brain answers from
    them. The slow way (when there is nothing to read, or you ask about a picture): the AI brain studies the
    part of the screen around the pointer as a picture.
    The picture is made in memory (eyes.py), is used only on this laptop, and is not saved.
    """
    global _ai_knows
    if not chat.ready:
        if _ai_waking is not None and _ai_waking.is_alive():
            say(("One moment, my thinking brain is still waking up. Please say it again in a few seconds.",
                 "एक moment, मेरा सोचने वाला दिमाग़ अभी जाग रहा है। थोड़ी देर में फिर से बोलिए।"), language)
        else:
            say(("I need my thinking brain to understand what I see, and it is not running.",
                 "देखी हुई चीज़ समझने के लिए मुझे अपना सोचने वाला दिमाग़ चाहिए, पर वह अभी बंद है।"), language)
        return
    # Is my own window in front? Then you typed or pressed Enter here, and the thing you want to show me is the
    # window you used before. That one comes to the front for the look, and afterwards I come back.
    seen = the_glance()                          # he looked already when he woke up: that look is used
    if seen:
        dots, point = seen["dots"], seen["point"]
    else:
        mine = fingers.front() if fingers.is_own(fingers.front()) else None
        yours = fingers.target() if mine else None
        switched = bool(yours) and not fingers.is_minimized(yours) and fingers.focus(yours)
        if switched:
            time.sleep(0.5)                      # the window needs a moment to paint itself
        dots = eyes.grab()
        # Where you point. (Not when my own window was in front: then the pointer was resting on me, not on a topic.)
        point = None if mine else eyes.pointer()
        if switched:
            fingers.focus(mine)
    if dots is None:
        say(("Sorry, I could not get a picture of the screen.", "माफ़ कीजिए, मुझे screen की तस्वीर नहीं मिल पाई।"), language)
        return
    if _PICTURE_ASKED.search(question):
        written, words = None, 0
    elif seen:
        written, words = seen["written"], seen["words"]
    else:
        written, words = eyes.read_around(dots, point)
    told = []
    if written is not None and words >= 1:       # the fast way: there is text, and the AI brain answers from it
        where = "around your mouse pointer" if point else "in the middle of the screen"
        print(f"   (I read {words} words {where}. Nothing is saved.)")

        def answer():
            yield "ठीक है, मैं देखता हूँ।" if language == "hi" else "Let me see."
            for kind, piece in chat.ask(question, language, chat.name(), screen=written):
                if kind == "say":
                    told.append(piece)
                    yield piece
        _ai_knows = True
    else:                                        # the slow way: the AI brain studies the picture itself
        picture = eyes.picture_around(dots, point)
        print(f"   (I study the picture itself: about {chat.LOOK_SECONDS} seconds. It is not saved.)")

        def answer():                            # Jarvis says the first line while the AI brain studies the picture
            yield "एक moment, मैं आपकी screen देख रहा हूँ।" if language == "hi" else "Let me look at your screen."
            for piece in chat.see(question, picture, language):
                told.append(piece)
                yield piece
    del dots                                     # (the picture of the screen is thrown away)
    forget_glance()
    finished = speak(answer(), keep=False)
    _said.append(" ".join(told))                 # (so that the AI brain knows later what he saw)
    if finished and not told:
        say(("Sorry, I could not make sense of what I saw.", "माफ़ कीजिए, जो दिखा वह मुझे समझ नहीं आया।"), language)
    log(f"looked at the screen for: {question!r}")


def count_words(selected, language):
    """ "How many words did you write?": count the text Jarvis wrote last - or the text you selected."""
    text, where = ("" if selected else _written), ("what I wrote last", "जो मैंने अभी लिखा था, उसमें")
    if not text:
        if use_window(language) is None:
            return
        text, where = selected_text(), ("the text you selected", "आपके select किए हुए text में")
    count = len(text.split())
    if count == 1:
        print("   1 word")
        say((f"There is only one word in {where[0]}.", f"{where[1]} सिर्फ़ one शब्द है।"), language)
    elif count:
        print(f"   {count} words")
        say((f"There are {hands.in_words(count)} words in {where[0]}.", f"{where[1]} {hands.in_words(count)} शब्द हैं।"),
            language)
    else:
        say(("I have not written anything yet. Select some text first, and ask me again.",
             "मैंने अभी तक कुछ लिखा नहीं है। पहले कोई text select कीजिए, और फिर पूछिए।"), language)


def laugh(count, language):
    """Laugh as often as you said: "laugh five times". (Two hundred is his limit.)"""
    most = 200
    if count > most:
        say((f"That is a lot! {hands.in_words(most).capitalize()} laughs is my limit.",
             f"यह तो बहुत ज़्यादा है! मैं {hands.in_words(most)} बार तक हँस सकता हूँ।"), language)
        count = most
    elif count > 20:
        say((f"Okay, {hands.in_words(count)} laughs. Press Enter if it gets too much.",
             f"ठीक है, {hands.in_words(count)} बार हँसता हूँ। ज़्यादा लगे, तो Enter दबा दीजिए।"), language)
    done = 0
    while done < count:
        some = min(10, count - done)
        if not mouth.speak("Ha" + " ha" * (some - 1) + "!") or stop_asked():
            break                                # you stopped him
        done += some
    if count > 10:
        print(f"   (I laughed {done} times.)")
    _said.append(f"(laughed {done} times)")


def close_tab(name, language):
    """A website has no window of its own. "Close YouTube" closes its tab - if that tab is the one showing in a browser."""
    browsers = {os.path.splitext(browser)[0] for browser in apps.BROWSERS}
    for window in fingers.all_windows():
        if name.lower() in fingers.title_of(window).lower() and fingers._program(window) in browsers:
            fingers.focus(window)
            time.sleep(0.3)
            fingers.press("ctrl", "w")
            say((f"Closed the {name} tab.", f"{name} का tab बंद कर दिया।"), language)
            return True
    say((f"I can't see a {name} tab in front. Go to that tab, and say: close tab.",
         f"{name} का कोई tab मुझे सामने नहीं दिखा। उस tab पर जाइए, और बोलिए: close tab."), language)
    return False


def open_path(what, app, heard, language, typed):
    """Open a file or folder that you DESCRIBED: its name, the folder it is in, and the app to open it with.

    "Open the file battery tracker that is in my AI folder with Chrome."  Any of the three parts may be missing.
    """
    global _last_path
    name, kind, inside, with_ = what["name"], what["kind"], what["inside"], what["with"]
    program = app["program"] if app else None
    file_name = os.path.basename(program).lower() if program else None
    browser = file_name in apps.BROWSERS
    if with_ and not program:
        say((f"I can't find the app {with_}, so I will open it the usual way.",
             f"{with_} नाम का app मुझे नहीं मिला, इसलिए इसे वैसे ही खोल रहा हूँ।"), language)

    # ---- a website, in the browser you named:  "open youtube.com in Chrome", "open YouTube in Edge"
    known = apps.find(name) if name and not kind and not inside else None
    site = brain.website_in(heard) or (known[1]["open"] if known and known[1]["open"].startswith("http") else None)
    if site and not kind and not inside:
        address = site if site.startswith("http") else "https://" + site
        if program and apps.start_with(program, address):
            say((f"Opening it in {with_}.", f"इसे {with_} में खोल रहा हूँ।"), language)
        else:
            say(hands.open_site(address.split("//", 1)[1]), language)
        return

    # ---- find it
    likes = _LIKES["browser"] if browser else _LIKES.get(file_name, _LIKES[None])
    if re.search(r"\b(?:run|start|launch|chalao|chala do)\b", heard.lower()):
        likes = (".exe", ".bat", ".cmd", ".lnk")                 # "run it": then the program itself is meant
    folder = _last_path if inside == "<that>" else inside
    if isinstance(folder, Path) and folder.is_file():
        folder = folder.parent
    print("   (looking for it...)")
    if name is None and inside and inside != "<that>":           # "open the file that is in my AI folder": which file?
        path, missing = files.find_folder(inside), "folder"
    elif name is None:                                           # "open THAT file in Chrome": the one found last
        path, missing = _last_path, "that"
    elif name in _NEWEST and kind != "folder":                   # "open the newest file in Downloads"
        place = files.find_folder(folder) if isinstance(folder, str) else folder or files.PLACES["downloads"]
        path, missing = (files.newest_in(place) if place else None), "name"
    elif kind == "folder" and not folder:
        path, missing = files.find_folder(name) or files.locate(name, "folder")[0], "name"
    else:
        path, missing = files.locate(name, kind, folder, likes)
    if path is None or not path.exists():
        if missing == "folder":
            say((f"I could not find a folder called {inside}.", f"{inside} नाम का folder मुझे नहीं मिला।"), language)
        elif missing == "that":
            say(("I don't know which one you mean. Tell me its name.", "मुझे समझ नहीं आया कि कौन सी, आप उसका नाम बताइए।"), language)
        elif isinstance(folder, Path) or inside:
            where = folder.name if isinstance(folder, Path) else inside
            say((f"I found the folder {where}, but nothing called {name} in it.",
                 f"{where} folder तो मिल गया, पर उसमें {name} नाम की कोई चीज़ नहीं मिली।"), language)
        else:
            say((f"Sorry, I could not find {name} on this laptop.", f"माफ़ कीजिए, {name} मुझे इस laptop में नहीं मिला।"), language)
        return
    print(f"   Found: {path}")
    _last_path = path
    shown = files.say_name(path)

    # ---- open it
    if path.is_dir() and browser and files.page_in(path):        # "open that folder in Chrome": the web page inside it
        path = files.page_in(path)
        print(f"   Its web page: {path.name}")
    elif path.is_dir() and program and not browser and file_name not in ("code", "code.cmd", "explorer.exe"):
        say((f"{with_} can't open a folder, so I open it in File Explorer.",
             f"{with_} folder नहीं खोल सकता, इसलिए इसे File Explorer में खोल रहा हूँ।"), language)
        program = None
    if path.is_file() and path.suffix.lower() in files.RUNNABLE and not program and not may_i(
            (f"{shown} is a program. Should I run it? Say yes or no.",
             f"{shown} एक program है। क्या मैं इसे चला दूँ? हाँ बोलिए, या नहीं बोलिए।"), language, typed):
        say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
        return
    if program and apps.start_with(program, path):
        say((f"Opening {shown} in {with_}.", f"{shown} को {with_} में खोल रहा हूँ।"), language)
    else:
        say(files.open_it(path), language)


def pause(seconds, language):
    """ "... wait ten seconds ...": wait in the middle of a job. Returns False if you pressed Enter or the hotkey to stop it."""
    end = time.time() + seconds
    if seconds >= 5:
        long, long_hindi = hands._how_long(int(seconds))
        say((f"Waiting {long}.", f"{long_hindi} रुक रहा हूँ।"), language)
    while time.time() < end:
        if stop_asked():
            say(("Okay, I stop here.", "ठीक है, मैं यहीं रुक गया।"), language)
            return False
        time.sleep(0.1)
    return True


def later(seconds, rest, language, typed):
    """The rest of a sentence comes after a LONG wait ("... after ten minutes"): a timer does it, and Jarvis is free meanwhile."""
    long, long_hindi = hands._how_long(int(seconds))
    if len(rest) == 1 and rest[0]["do"] in ("shutdown", "restart"):      # Windows can wait with that itself
        restart = rest[0]["do"] == "restart"
        ask = (f"Should I {'restart' if restart else 'shut down'} the laptop in {long}? Say yes or no.",
               f"क्या {long_hindi} बाद laptop {'restart' if restart else 'बंद'} कर दूँ? हाँ बोलिए, या नहीं बोलिए।")
        if may_i(ask, language, typed):
            hands.shut_down(restart=restart, seconds=seconds)
            say((f"Okay. It happens in {long}. Say cancel shutdown to stop it.",
                 f"ठीक है, {long_hindi} बाद हो जाएगा। रोकना हो तो बोलिए: cancel shutdown."), language)
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
        return
    if any(command["do"] in _RISKY | {"shutdown", "restart"} for command in rest):
        say(("That needs your yes at the moment it happens, so I don't do it later by myself. Tell me again when it is time.",
             "इस काम के लिए उसी समय आपकी हाँ चाहिए, इसलिए मैं इसे बाद में अपने आप नहीं करता। समय आने पर फिर से बोलिए।"), language)
        return

    def now():
        try:
            do_all(rest, language, True)
        except Exception as problem:             # (a timer job must never stop Jarvis)
            log(f"PROBLEM in a later job: {problem!r}")
            print(f"   (Something went wrong in the later job: {problem})")

    hands.set_timer(seconds, now)
    say((f"Okay. I will do that in {long}. Say cancel timer to stop it.",
         f"ठीक है, यह काम {long_hindi} बाद कर दूँगा। रोकना हो तो बोलिए: cancel timer."), language)


def old_recordings():
    """Sound files of your voice that are still on the laptop, from the time when Jarvis kept them."""
    folder = Path(__file__).parent
    return list(ears.HEARD.glob("*.wav")) + list((folder / "my_voice_test").rglob("*.wav"))


def forget_all():
    """Wipe the diary, forget this conversation, and delete every old recording of your voice."""
    global _last, _last_plan, _written, _last_path, _last_youtube, _wanted
    try:
        LOG.unlink(missing_ok=True)              # (if the diary is switched on, a new one begins by itself)
    except OSError:
        pass
    for sound in old_recordings():
        try:
            sound.unlink()
        except OSError:
            pass
    chat.forget()
    _last = _last_plan = _last_path = _last_youtube = _wanted = None
    _written = ""


# ---------------------------------------------------------------- obeying one command

# ---------------------------------------------------------------- tabs, keys, switches, alarms (Stage 5, step 3)

_WINDOWS_KEYS = {"start menu", "windows search", "notifications", "quick settings", "clipboard history", "task view",
                 "run box"}                     # (Windows itself answers these: no window is needed)
_TAB_KEYS = {"new tab", "close tab", "next tab", "previous tab", "reopen tab"}
_BROWSER_KEYS = {"history", "downloads page", "bookmarks", "bookmark", "incognito", "clear browsing data",
                 "duplicate tab"}
_VIDEO_KEYS = {"video forward", "video back", "captions", "video full screen"}
# Apps whose tabs the tab keys may move. (Not VS Code: there Ctrl+T is no new tab, and its tabs hold your work.)
_TABBED = browser.BROWSERS + ("notepad", "explorer", "windowsterminal", "firefox")
_KEY_SAID = {"new tab": ("Here is a new tab.", "नया tab खुल गया।"), "close tab": ("Tab closed.", "Tab बंद कर दिया।"),
             "reopen tab": ("I opened the last closed tab again.", "पिछला बंद tab फिर से खोल दिया।"),
             "incognito": ("Here is an incognito window.", "Incognito window खुल गई।"),
             "bookmark": ("I bookmarked this page.", "ये page bookmark कर दिया।"),
             "history": ("Here is your history.", "ये रही आपकी history।"),
             "downloads page": ("Here are your downloads.", "ये रहे आपके downloads।"),
             "bookmarks": ("Here are your bookmarks.", "ये रहे आपके bookmarks।")}
_stopwatch = None           # when the stopwatch was started (time.time()), or None


def _open_browser():
    """Open Chrome and wait for its window (up to 10 seconds). Returns the window, or None."""
    found = apps.find("chrome")
    if found is None:
        return None
    hands.open_app(*found)                       # (its "Opening Chrome" is not said: the job itself is the answer)
    for _ in range(40):
        time.sleep(0.25)
        window = browser.window()
        if window is not None:
            fingers.focus(window)
            return window
    return None


def _browser_window(language, open_it=True):
    """The browser window a browser job is for, brought to the front. Opens Chrome if none is open (open_it)."""
    window = browser.window()
    if window is not None and fingers.focus(window):
        return window, False
    window = _open_browser() if open_it else None
    if window is None:
        say(("No browser is open." if not open_it else "I could not open Chrome.",
             "कोई browser खुला नहीं है।" if not open_it else "Chrome नहीं खुल पाया।"), language)
        return None, False
    return window, True


def _video_window(language):
    """The window with the YouTube video, brought to the front. None (after saying so) if there is none."""
    for window in [fingers.target()] + fingers.all_windows():
        if window and "youtube" in fingers.title_of(window).lower() and fingers.focus(window):
            return window
    if browser.go_to("youtube"):                 # a YouTube tab that is not the one shown
        return fingers.front()
    say(("No YouTube video is open.", "कोई YouTube video खुला नहीं है।"), language)
    return None


def press_keys(what, language):
    """A named shortcut ("new tab", "history", "captions"...), pressed in the window it is meant for."""
    if what in _WINDOWS_KEYS:
        fingers.press_named(what)
        print("   (pressed)")
        return
    if what in _VIDEO_KEYS:
        if _video_window(language) is None:
            return
    elif what in _TAB_KEYS:
        window = fingers.target()
        if not (window and fingers._program(window) in _TABBED and fingers.focus(window)):
            window, fresh = _browser_window(language, open_it=(what == "new tab"))
            if window is None:
                return
            if fresh:                            # a new Chrome already shows a new tab
                say(_KEY_SAID["new tab"], language)
                return
    elif what in _BROWSER_KEYS:
        window = fingers.target()
        if not (browser.is_browser(window) and fingers.focus(window)):
            if _browser_window(language)[0] is None:
                return
    elif use_window(language) is None:
        return
    time.sleep(0.1)
    fingers.press_named(what)
    if what in QUIET_KEYS:
        print("   (pressed)")
    else:
        say(_KEY_SAID.get(what, ("Done.", "हो गया।")), language)


def _short_tab(name):
    """ "Cats - YouTube - Google Chrome" -> "Cats - YouTube" (not longer than about 45 letters)."""
    name = re.sub(r"\s+-\s+(?:Google Chrome|Microsoft Edge|Brave|Mozilla Firefox)$", "", name).strip()
    name = re.sub(r"^\(\d+\)\s*", "", name)      # ("(3) YouTube": the 3 is a count of new things)
    return name if len(name) <= 45 else name[:42].rsplit(" ", 1)[0] + "..."


def _tabs(number):
    return f"{number} tab" if number == 1 else f"{number} tabs"


def tab_job(kind, value, language, typed):
    """Chrome tabs: go to / close by number or by name, close the others, close all, list them."""
    if not browser.windows():
        if kind == "close" and "youtube" in value and music.close_player():
            say(("Stopped.", "बंद कर दिया।"), language)     # (the video window Jarvis plays songs in)
        else:
            say(("No browser is open, so there are no tabs.", "कोई browser खुला नहीं है, इसलिए कोई tab नहीं है।"),
                language)
        return
    window = browser.window()
    all_tabs = browser.tabs(window)
    count = len(all_tabs)
    if kind in ("go number", "close number"):
        if value == 0 or value > count:
            say((f"There is no tab {value}. This window has {count} tabs.",
                 f"Tab {value} नहीं है। इस window में {count} tabs हैं।"), language)
            return
        name, tab = all_tabs[value - 1 if value > 0 else -1]
        if kind == "go number":
            browser.pick(tab)
            fingers.focus(window)
            say((f"Here: {_short_tab(name)}.", f"ये रहा: {_short_tab(name)}।"), language)
            return
        if not browser.close_tab(tab):
            browser.pick(tab)
            fingers.focus(window)
            fingers.press("ctrl", "w")
        say((f"Closed {_short_tab(name)}.", f"{_short_tab(name)} बंद कर दिया।"), language)
    elif kind == "close others":
        if count <= 1:
            say(("There is only this one tab.", "बस यही एक tab खुला है।"), language)
        elif may_i((f"Close the other {_tabs(count - 1)}?", f"बाकी {count - 1} tabs बंद कर दूँ?"), language, typed):
            closed = browser.close_others(window)
            say((f"Closed {_tabs(closed)}.", f"{closed} tabs बंद कर दिए।"), language)
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif kind == "close all":
        if may_i((f"Close all {_tabs(count)} of this window?" if count > 1 else "Close this window's only tab?", f"इस window के सारे {count} tabs बंद कर दूँ?"), language,
                 typed):
            fingers.focus(window)
            fingers.press("ctrl", "shift", "w")
            say(("Closed.", "बंद कर दिया।"), language)
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif kind == "list":
        names = [_short_tab(name) for name in browser.names()]
        for number, name in enumerate(names, 1):
            print(f"   {number}. {name}")
        some = "; ".join(names[:6]) + (f", and {len(names) - 6} more" if len(names) > 6 else "")
        say((f"{len(names)} tabs are open: {some}.", f"{len(names)} tabs खुले हैं: {some}।"), language)
    elif kind == "go":
        name = browser.go_to(value)
        if name:
            say((f"Here: {_short_tab(name)}.", f"ये रहा: {_short_tab(name)}।"), language)
        else:
            say((f"I can't find a tab called {value}.", f"{value} नाम का कोई tab नहीं मिला।"), language)
    elif kind == "close":
        name = browser.close_named(value)
        if name:
            say((f"Closed {_short_tab(name)}.", f"{_short_tab(name)} बंद कर दिया।"), language)
        elif "youtube" in value and music.close_player():
            say(("Stopped.", "बंद कर दिया।"), language)
        else:
            say((f"I can't find a tab called {value}.", f"{value} नाम का कोई tab नहीं मिला।"), language)


_NICE = {"WiFi": "Wi-Fi", "Bluetooth": "Bluetooth"}


def radio_job(kind, on, language):
    """Wi-Fi or Bluetooth on or off."""
    nice, want = _NICE[kind], ("On" if on else "Off")
    if switches.states().get(kind) == want:
        say((f"{nice} is already {want.lower()}.", f"{nice} पहले से {'चालू' if on else 'बंद'} है।"), language)
        return
    answer = switches.switch(kind, on)
    if answer == "done":
        say((f"{nice} is now {want.lower()}.", f"{nice} {'चालू' if on else 'बंद'} कर दिया।"), language)
    elif answer == "missing":
        say((f"I can't find a {nice} switch on this laptop.", f"इस laptop पर मुझे {nice} का switch नहीं मिला।"), language)
    else:
        switches.open_page("network-wifi" if kind == "WiFi" else "bluetooth")
        say((f"Windows did not let me switch {nice}, so I opened its settings. You can switch it there.",
             f"Windows ने मुझे {nice} बदलने नहीं दिया, इसलिए उसकी settings खोल दीं। वहाँ से बदल लीजिए।"), language)


def _clock(hour, minute):
    """(18, 30) -> ("6:30 PM", "शाम 6:30 बजे")."""
    twelve = hour % 12 or 12
    time_ = f"{twelve}" if minute == 0 else f"{twelve}:{minute:02d}"
    part = "सुबह" if 4 <= hour < 12 else "दोपहर" if hour < 16 else "शाम" if hour < 20 else "रात"
    return f"{time_} {'AM' if hour < 12 else 'PM'}", f"{part} {time_} बजे"


def alarm_job(seconds, label, hour, minute, language):
    clock, clock_hindi = _clock(hour, minute)
    long, long_hindi = hands._how_long(max(60, int(seconds) // 60 * 60))
    if label:
        hands.set_timer(seconds, lambda: ring(language, label))
        say((f"Okay. At {clock} I will remind you to {label}. That is in {long}.",
             f"ठीक है। {clock_hindi} मैं आपको याद दिलाऊँगा: {label}। यानी {long_hindi} बाद।"), language)
    else:
        hands.set_timer(seconds, lambda: alarm_ring(clock, clock_hindi, language))
        say((f"Alarm set for {clock}, in {long}.", f"{clock_hindi} का alarm लगा दिया, यानी {long_hindi} बाद।"), language)


def alarm_ring(clock, clock_hindi, language):
    for _ in range(5):
        winsound.Beep(988, 300)
        time.sleep(0.15)
    say((f"It is {clock}. This is your alarm!", f"{clock_hindi} हो गए। ये आपका alarm है!"), language)


def stopwatch_job(what, language):
    global _stopwatch
    if what == "start":
        if _stopwatch is not None:
            long, long_hindi = hands._how_long(max(1, int(time.time() - _stopwatch)))
            say((f"It is already running: {long}.", f"वो पहले से चल रही है: {long_hindi}।"), language)
            return
        _stopwatch = time.time()
        say(("Stopwatch started.", "Stopwatch चालू।"), language)
        return
    if _stopwatch is None:
        say(("No stopwatch is running. Say: start the stopwatch.", "कोई stopwatch नहीं चल रही। बोलिए: start the stopwatch."),
            language)
        return
    long, long_hindi = hands._how_long(max(1, int(time.time() - _stopwatch)))
    if what == "stop":
        _stopwatch = None
        say((f"Stopped at {long}.", f"{long_hindi} पर रोक दी।"), language)
    else:
        say((f"{long[0].upper() + long[1:]} so far.", f"अभी तक {long_hindi}।"), language)


def day_job(days, language):
    when = datetime.now() + timedelta(days=days)
    day, day_hindi = when.strftime("%A"), hands._DAYS_HINDI[when.weekday()]
    date = f"{when.day} {when.strftime('%B')}"
    english = {1: f"Tomorrow will be {day}, {date}.", -1: f"Yesterday was {day}, {date}.",
               2: f"The day after tomorrow will be {day}, {date}.", -2: f"The day before yesterday was {day}, {date}."}
    hindi = {1: f"कल {day_hindi}, {date} होगा।", -1: f"कल {day_hindi}, {date} था।",
             2: f"परसों {day_hindi}, {date} होगा।", -2: f"परसों {day_hindi}, {date} था।"}
    if days > 0:
        default = f"In {days} days it will be {day}, {date}.", f"{days} दिन बाद {day_hindi}, {date} होगा।"
    else:
        default = f"{-days} days ago it was {day}, {date}.", f"{-days} दिन पहले {day_hindi}, {date} था।"
    say((english.get(days, default[0]), hindi.get(days, default[1])), language)


def photo_job(language):
    """Open the Camera app and take one photo after a short countdown. The photo stays in Pictures, Camera Roll."""
    try:
        os.startfile("microsoft.windows.camera:")
    except OSError:
        say(("I could not open the camera.", "Camera नहीं खुल पाया।"), language)
        return
    say(("Opening the camera. Smile!", "Camera खोल रहा हूँ। Smile कीजिए!"), language)
    window = None
    for _ in range(40):
        time.sleep(0.25)
        window = next((one for one in fingers.all_windows() if fingers.title_of(one).strip() == "Camera"), None)
        if window:
            break
    if window is None or not fingers.focus(window):
        say(("The camera did not open in time. Press its round button yourself.",
             "Camera time पर नहीं खुला। उसका गोल button खुद दबा दीजिए।"), language)
        return
    time.sleep(2.5)                              # (the camera needs a moment to start)
    say(("Three, two, one.", "तीन, दो, एक।"), language)
    if fingers.front() != window:                # you clicked somewhere else: no key goes to another window
        say(("You moved away from the camera, so I did not take the photo.",
             "आप camera से हट गए, इसलिए photo नहीं ली।"), language)
        return
    fingers.press("space")
    say(("Click! The photo is in Pictures, in the folder Camera Roll.", "Click! Photo Pictures के Camera Roll folder में है।"),
        language)


def obey(command, language, typed=False):
    """Do what the brain decided. Returns False when it is time to say goodbye."""
    global _last, _spoke_of, _wanted, _written, _last_youtube, _asleep
    if command["do"] == "repeat":
        if _last is None:
            say(("There is nothing to repeat yet.", "अभी दोहराने को कुछ नहीं है।"), language)
            return True
        command = _last
    _last = command
    do, what = command["do"], command["what"]
    if do in _LEVELS:                            # so that "make it 35" and "a little more" make sense afterwards
        brain.TOPIC = (_LEVELS[do], time.time())

    if do in SIMPLE:
        say(SIMPLE[do](), language)
    elif do == "mute":
        say(("Okay, muting.", "ठीक है, mute कर रहा हूँ।"), language)      # say it first: afterwards nobody hears him
        hands.mute()
    elif do == "set volume":
        say(hands.set_volume(what), language)
    elif do == "change volume":                  # "decrease the volume by 10"
        say(hands.change_volume_by(what), language)
    elif do == "set brightness":
        say(hands.change_brightness(exact=what), language)
    elif do == "change brightness":
        say(hands.change_brightness(by=what), language)
    elif do == "wait":                           # (inside a sentence with several commands, do_all does the waiting)
        pause(what, language)
    elif do == "see":                            # "look at my screen and tell me ...": your own sentence is the question
        look(command["heard"], language)

    # ---- apps and the web
    elif do in ("open", "open new"):
        app = command["app"]
        there = fingers.windows_of(what, app["close"], anywhere=False, own=True) if do == "open" and app["close"] else []
        if there:                                # it is open already: bring that window back, don't start a second one
            _spoke_of = there
            fingers.focus(there[0])
            if not fingers.is_own(there[0]):
                fingers.remember(there[0])
            say((f"{what} is already open. Here it is.", f"{what} पहले से खुला है, ये लीजिए।"), language)
        else:
            say(hands.open_app(what, app), language)
    elif do == "close":
        app = command["app"]
        targets = hands.windows_titled(app["close"]) if app["close"] else []
        # Is ANY of these windows one of Jarvis's own? (Every single one is checked, not only "his" window.)
        mine = [window for window in targets if fingers.is_own(window)]
        if not targets and what.lower() in _MY_WINDOW and fingers.own_window():
            mine = [fingers.own_window()]        # "close the terminal": the one he lives in
        if mine:
            # "Close VS Code" - but Jarvis is running inside it. Closing it stops him too: ask first.
            if may_i(("That is the window I live in. If I close it, I stop too. Should I close it? Say yes or no.",
                      "वह तो मेरी अपनी window है। उसे बंद किया, तो मैं भी बंद हो जाऊँगा। तो क्या इसे बंद कर दूँ? हाँ बोलिए, या नहीं बोलिए।"),
                     language, typed):
                say(("Goodbye!", "फिर मिलेंगे!"), language)
                for window in mine:
                    fingers.close(window, mine_too=True)     # the only place where Jarvis may close his own window
                return False
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
        elif not app["close"]:                   # a website ("close YouTube"): close its tab in the browser
            close_tab(what, language)
        else:
            say(hands.close_app(what, app), language)
    elif do == "chrome profile":                 # "open Chrome with Papa's profile": Chrome has several users
        found = apps.chrome_profile(what)
        if not apps.where_is("chrome.exe"):
            say(("I can't find Chrome on this laptop.", "इस laptop में Chrome मुझे नहीं मिला।"), language)
        elif not found:
            names = [names[0] for names in apps.chrome_profiles().values() if names]
            print("   Chrome's profiles:", ", ".join(names) or "(none)")
            say(("I could not tell which Chrome profile you mean. Their names are on the screen.",
                 "मुझे समझ नहीं आया कि Chrome का कौन सा profile। उनके नाम screen पर हैं।"), language)
        elif apps.open_chrome_profile(found[0]):
            say((f"Opening Chrome for {found[1]}.", f"{found[1]} का Chrome खोल रहा हूँ।"), language)
        else:
            say(("Sorry, I could not start Chrome.", "माफ़ कीजिए, Chrome चालू नहीं हो पाया।"), language)
    elif do == "open path":                      # "open the file report in my school folder with Chrome"
        open_path(what, command["app"], command["heard"], language, typed)
    elif do == "close all":                      # risky: ask first. (Jarvis's own window stays.)
        windows = fingers.all_windows()
        count = hands.in_words(len(windows))
        if not windows:
            say(("There is no window to close.", "बंद करने के लिए कोई window नहीं है।"), language)
        elif may_i((f"Should I close all {count} windows? Say yes or no.",
                    f"क्या मैं सारी {count} windows बंद कर दूँ? हाँ बोलिए, या नहीं बोलिए।"), language, typed):
            for window in windows:
                fingers.close(window)
            say(("Okay, closing them. An app with unsaved work will ask you first.",
                 "ठीक है, बंद कर रहा हूँ। जिस app में काम save नहीं है, वह पहले आपसे पूछेगा।"), language)
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do == "close like":                     # the name was badly heard, and Jarvis guessed it by its sound: ask first
        windows, name = fingers.named(what), what.title()
        if windows and may_i((f"Do you mean {name}? Should I close it? Say yes or no.",
                              f"क्या आपका मतलब {name} है? उसे बंद कर दूँ? हाँ बोलिए, या नहीं बोलिए।"), language, typed):
            for window in windows:
                fingers.close(window)
            say((f"Okay, closing {name}.", f"ठीक है, {name} बंद कर रहा हूँ।"), language)
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do == "unknown app":                    # not an app: maybe one of your own files or folders?
        heard = command["heard"].lower()
        kind = "folder" if "folder" in heard else "file" if " file" in heard else None
        path = files.find(what, kind)
        like = None if path else apps.find_like(what)
        if not path and not like:                # not in your own folders: look in the rest of the laptop too
            path = files.locate(what, kind, likes=_LIKES[None])[0]
        if path and path.is_file() and path.suffix.lower() in files.RUNNABLE:
            path = None                          # (a program found by a guess is not started without being asked for)
        if path:
            print(f"   Found: {path}")
            say(files.open_it(path), language)
        elif like:                               # no such app or file, but one app SOUNDS like it: "rootpad" - Notepad
            print(f'   (I heard "{what}". I think you mean {like[0]}.)')
            return obey({"do": "open", "what": like[0], "app": like[1], "heard": command["heard"]}, language, typed)
        else:
            print(f'   I could not find "{what}" among the apps or in your folders. You can teach me in apps.py.')
            say(("Sorry, I could not find that on this laptop.", "माफ़ कीजिए, यह मुझे इस laptop में नहीं मिला।"), language)
    elif do == "website":
        print(f"   Website: {what}")
        say(hands.open_site(what), language)
    elif do == "search":
        print(f"   Searching Google for: {what}")
        say(hands.search_google(what), language)
    elif do == "youtube search":                 # "search YouTube for funny cats": show the results, don't play
        print(f"   Searching YouTube for: {what}")
        music.search_page(what)
        _last_youtube = (what, time.time())
        say((f"Here are the YouTube results for {what}.", f"ये रहे {what} के YouTube results।"), language)

    # ---- music
    elif do == "play":
        if what in brain._FIRST_ONE and _last_youtube and time.time() - _last_youtube[1] < 600:
            what = _last_youtube[0]              # "play the first one": of the YouTube search you just made
            command = dict(command, what=what)
        _wanted = command
        play(music.pick(what), language, what)
    elif do == "play latest":                    # "the latest song of Arijit Singh": his newest, not his most famous
        _wanted = command
        play(music.pick_latest(what), language, what + " latest song", newest=True)
    elif do == "sing":
        speak(talk.answer("sing", language))
    elif do == "random song":
        play(music.pick_random(), language)
    elif do == "next song":
        play(music.pick_next(), language)
    elif do == "pause":
        if music._hushed or music.pause():           # Jarvis already hushed it to listen to you
            music.forget_hush()
            say(("Paused.", "रोक दिया।"), language)
        else:
            say(("Nothing is playing right now.", "अभी कुछ चल ही नहीं रहा।"), language)
    elif do == "resume":
        if music._hushed or music.resume():
            say(("Okay, playing.", "ठीक है, चला रहा हूँ।"), language)
        elif _wanted:                            # nothing is paused: then "play it" means the song you asked for last
            return obey(_wanted, language, typed)
        else:
            say(("Nothing is paused. Say: play a random song.", "कुछ रुका हुआ नहीं है। बोलिए: कोई गाना चलाओ।"), language)
    elif do in ("stop music", "stop"):
        if music.close_player() or music._hushed:
            music.forget_hush()
            say(("Stopped.", "बंद कर दिया।"), language)
        elif do == "stop":
            say(("Okay.", "ठीक है।"), language)
        elif re.search(r"\byou ?tube\b", command["heard"].lower()):
            close_tab("YouTube", language)       # "close this YouTube": not his own player, but a tab in your browser
        else:
            say(("Nothing is playing right now.", "अभी कुछ चल ही नहीं रहा।"), language)
    elif do == "now playing":
        name = music.title()
        if name:
            print(f"   Playing: {name}")
            say((f"This is {name}.", f"यह गाना है, {name}."), language)
        else:
            say(("Nothing is playing right now.", "अभी कुछ चल ही नहीं रहा।"), language)

    # ---- files and folders
    elif do in ("make folder", "make file"):
        name, place = what
        if not name:
            name = brain.name_from(hear(("What should I call it?", "बताइए, उसका नाम क्या रखना है?"), language, typed))
            if not name:
                say(("Okay, I will not make it.", "ठीक है, नहीं बनाता।"), language)
                return True
        say(files.make_folder(name, place) if do == "make folder" else files.make_file(name, place), language)
    elif do == "look in":
        say(files.look_in(what), language)
    elif do == "rename":
        old, new, kind = what
        path = files.find(old, kind)
        if path is None:
            not_found(old, language)
        else:
            print(f"   Found: {path}")
            say(files.rename(path, new), language)
    elif do == "move":
        name, kind, place = what
        path = files.find(name, kind)
        if path is None:
            not_found(name, language)
        else:
            print(f"   Found: {path}")
            say(files.move(path, place), language)
    elif do == "delete":                         # risky: ask first, and it only goes to the Recycle Bin
        name, kind, place = what
        path = files.find(name, kind)
        if path is None:
            not_found(name, language)
        else:
            print(f"   Found: {path}")
            thing, shown = ("folder" if path.is_dir() else "file"), files.say_name(path)
            if may_i((f"Should I delete the {thing} {shown}? It goes to the Recycle Bin. Say yes or no.",
                      f"{shown} नाम का {thing} delete कर दूँ? वह Recycle Bin में जाएगा। हाँ बोलिए, या नहीं बोलिए।"), language, typed):
                say(files.delete(path), language)
            else:
                say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do == "delete all":
        say(("I never delete many things at once. Tell me the name of one file or folder.",
             "मैं एक साथ बहुत सारी चीज़ें कभी delete नहीं करता। किसी एक file या folder का नाम बताइए।"), language)
    elif do == "empty bin":
        os.startfile("shell:RecycleBinFolder")
        say(("Emptying the bin can't be undone, so I leave that to you. I opened the Recycle Bin.",
             "Recycle Bin खाली करने के बाद चीज़ें वापस नहीं आतीं, इसलिए यह आप ही कीजिए। मैंने Recycle Bin खोल दिया।"), language)

    # ---- notes, typing, writing
    elif do == "note":
        text = what or hear(("What should I write down?", "बताइए, क्या लिखना है?"), language, typed)
        if text:
            say(files.add_note(text), language)
            chat.learn(files.notes())            # the AI brain should know it too: "when does my bus come?"
        else:
            say(("Okay, nothing then.", "ठीक है, कुछ नहीं।"), language)
    elif do == "read notes":
        read_notes(language)
    elif do == "open notes":                     # "open your notes": the file itself
        if files.NOTES.exists():
            say(files.open_it(files.NOTES), language)
        else:
            say(("You have no notes yet. Say: take a note, and then what I should write.",
                 "अभी कोई note नहीं है। बोलिए: note likho, और फिर जो लिखना है।"), language)
    elif do == "delete note":                    # "remove the note I just gave you": ask first
        notes = files.notes()
        last = " ".join(notes[-1].split()[:12]) if notes else ""
        if not notes:
            say(("You have no notes, so there is nothing to remove.", "आपका कोई note है ही नहीं, तो हटाऊँ क्या।"), language)
        elif may_i((f"Your last note says: {last}. Should I remove it? Say yes or no.",
                    f"आपका आख़िरी note है: {last}. क्या मैं इसे हटा दूँ? हाँ बोलिए, या नहीं बोलिए।"), language, typed):
            say(files.delete_last_note(), language)
            chat.learn(files.notes())
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do == "forget":                         # "delete your diary", "forget this conversation": ask first
        old = len(old_recordings())
        diary = LOG.exists() and LOG.stat().st_size > 0
        if not diary and not old and re.search(r"\b(?:diary|log|history|recordings?)\b", command["heard"].lower()):
            say(("I keep no diary and no recordings of you.", "मैं आपकी कोई diary या recording नहीं रखता।"), language)
        jobs = [("wipe my diary", "अपनी diary मिटा दूँ")] if diary else []       # (he only names what is really there)
        if old:
            jobs.append((f"delete {hands.in_words(old)} old recordings of your voice",
                         f"आपकी आवाज़ की {hands.in_words(old)} पुरानी recordings हटा दूँ"))
        jobs.append(("forget this conversation", "ये बातचीत भूल जाऊँ"))
        ask = [", ".join(parts[:-1]) + (joiner if len(parts) > 1 else "") + parts[-1]
               for parts, joiner in (([job[0] for job in jobs], ", and "), ([job[1] for job in jobs], ", और "))]
        if may_i((f"Should I {ask[0]}? Your notes and your name stay. It can't be undone. Say yes or no.",
                  f"क्या मैं {ask[1]}? आपके notes और आपका नाम बचे रहेंगे। यह वापस नहीं आएगा। हाँ बोलिए, या नहीं बोलिए।"),
                 language, typed):
            forget_all()
            if diary or old:
                say(("Done. It is all wiped, and I have forgotten this conversation.",
                     "हो गया, सब कुछ मिटा दिया, और ये बातचीत मैं भूल गया।"), language)
            else:
                say(("Done. I have forgotten this conversation.", "हो गया, ये बातचीत मैं अब भूल गया।"), language)
        else:
            say(("Okay, I keep it.", "ठीक है, मैं इसे रहने देता हूँ।"), language)
    elif do == "type":
        type_it(what, language, typed)
    elif do == "compose":
        compose(what[0], what[1], language, what[2] if len(what) > 2 else None)
    elif do == "write again":                    # "write it in ChatGPT": the text Jarvis wrote last, once more, over there
        if not _written:
            say(("I have not written anything yet.", "मैंने अभी तक कुछ लिखा नहीं है।"), language)
        else:
            window = writing_window(what, language)
            if window is not None and fingers.type_text(_written, window):
                say(("Done. Have a look.", "हो गया। देख लीजिए।"), language)
            elif window is not None:
                say(("I stopped writing, because another window came in front.",
                     "मैंने लिखना रोक दिया, क्योंकि बीच में दूसरी window आ गई।"), language)
    elif do == "count words":                    # "how many words did you write?"
        count_words(what == "selected", language)
    elif do == "laugh":                          # "laugh five times"
        laugh(int(what or 1), language)
    elif do == "say":                            # "say hello three times": exactly these words
        for _ in range(min(int(command.get("times") or 1), 20)):
            if not mouth.speak(what[:1].upper() + what[1:] + ".") or stop_asked():
                break

    # ---- drawing
    elif do == "draw":
        say(("Okay, watch this.", "ठीक है, अभी बनाता हूँ।"), language)
        say(draw.draw(random.choice(list(draw.DRAWINGS)) if what == "anything" else what), language)
    elif do == "cant draw":
        print("   I can draw:", ", ".join(draw.names()))
        say(("I have not learned to draw that yet. The pictures I know are on the screen.",
             "यह बनाना मैंने अभी सीखा नहीं है। जो मैं बना सकता हूँ, वह screen पर है।"), language)
    elif do == "can draw":
        print("   I can draw:", ", ".join(draw.names()))
        say(("I can draw a house, a tree, a car, a rocket, a cat, the flag, a whole scenery, and many more. "
             "The full list is on the screen.",
             "मैं घर, पेड़, car, rocket, बिल्ली, झंडा, पूरी scenery, और भी बहुत कुछ बना सकता हूँ। पूरी list screen पर है।"),
            language)

    # ---- keys, clicks and windows (they work on the window you were using)
    elif do == "keys":
        press_keys(what, language)
    elif do == "tab":
        tab_job(*what, language, typed)
    elif do == "radio":
        radio_job(*what, language)
    elif do == "radio state":
        state = switches.states().get(what)
        if state:
            say((f"{_NICE[what]} is {state.lower()}.", f"{_NICE[what]} {'चालू' if state == 'On' else 'बंद'} है।"), language)
        else:
            say((f"I can't find a {_NICE[what]} switch on this laptop.", f"इस laptop पर {_NICE[what]} का switch नहीं मिला।"),
                language)
    elif do == "settings page":
        page, how = what
        switches.open_page(page)
        if how == "switch":
            say(("I can't flip that switch myself, so I opened its page in Settings. You can switch it there.",
                 "वो switch मैं खुद नहीं बदल सकता, इसलिए Settings में उसका page खोल दिया। वहाँ से बदल लीजिए।"), language)
        elif how == "clean":
            say(("I don't delete files myself. I opened Storage in Settings: press Temporary files there, and choose "
                 "what to remove.", "मैं files खुद delete नहीं करता। Settings में Storage खोल दिया: वहाँ Temporary files "
                 "दबाइए और चुनिए क्या हटाना है।"), language)
        else:
            say(("Here are the settings.", "ये रहीं settings।"), language)
    elif do == "jarvis settings":
        if face.running:
            face.view(page="settings")
            say(("Here are my settings.", "ये रहीं मेरी settings।"), language)
        else:
            say(("My window is switched off, so I have no settings page now.",
                 "मेरी window बंद है, इसलिए अभी settings page नहीं है।"), language)
    elif do == "press":
        if tuple(what) in (("shift", "delete"), ("delete", "shift")):
            say(("I don't press Shift Delete: it deletes for ever, without the Recycle Bin.",
                 "Shift Delete मैं नहीं दबाता: उससे चीज़ Recycle Bin में नहीं जाती, हमेशा के लिए मिट जाती है।"), language)
        elif "win" in what:
            fingers.press(*what)
            print("   (pressed)")
        elif use_window(language) is not None:
            time.sleep(0.1)
            fingers.press(*what)
            print("   (pressed)")
    elif do == "find on page":
        window = use_window(language)
        if window is not None:
            fingers.press("ctrl", "f")
            time.sleep(0.5)
            if fingers.type_text(what, window):
                say((f"I searched this page for {what}.", f"इस page पर {what} ढूँढ दिया।"), language)
    elif do == "video jump":
        if _video_window(language) is not None:
            seconds = abs(what)
            tens, fives = seconds // 10, round(seconds % 10 / 5)
            for _ in range(min(tens, 60)):       # YouTube: L = 10 seconds on, J = 10 back; the arrows = 5
                fingers.press("l" if what > 0 else "j")
                time.sleep(0.05)
            for _ in range(fives if tens else max(1, fives)):
                fingers.press("right" if what > 0 else "left")
                time.sleep(0.05)
            print("   (pressed)")
    elif do == "alarm":
        seconds, label, (hour, minute) = what
        alarm_job(seconds, label, hour, minute, language)
    elif do == "stopwatch":
        stopwatch_job(what, language)
    elif do == "day offset":
        day_job(what, language)
    elif do == "photo":
        photo_job(language)
    elif do == "record screen":
        found = apps.find("snipping tool")
        if found is None:
            say(("I can't find the Snipping Tool on this laptop.", "इस laptop पर Snipping Tool नहीं मिला।"), language)
        else:
            hands.open_app(*found)
            say(("I opened the Snipping Tool. Choose Record, the little video camera, then press New and draw the part "
                 "of the screen.", "Snipping Tool खोल दिया। उसमें Record (छोटा video camera) चुनिए, फिर New दबाकर screen का "
                 "हिस्सा चुनिए।"), language)
    elif do == "sign out":
        if may_i(("Sign out of Windows? All open programs will close, and I close too.",
                  "Windows से sign out करूँ? सारे खुले programs बंद हो जाएँगे, मैं भी।"), language, typed):
            say(("Okay. Signing out.", "ठीक है, sign out कर रहा हूँ।"), language)
            os.system("shutdown /l")
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do == "mic":
        if what == "off":
            say(("If I switch the microphone off, I can't hear you any more. Say go to sleep instead: then I stop "
                 "listening for my name, and the hotkey still works.", "अगर मैं mic बंद कर दूँ तो आपको सुन ही नहीं पाऊँगा। "
                 "उसकी जगह बोलिए: so jao। तब मैं अपना नाम सुनना बंद कर दूँगा, और hotkey फिर भी चलेगी।"), language)
        else:
            say(("The microphone is on. I can hear you.", "Mic चालू है। मैं आपको सुन रहा हूँ।"), language)
    elif do in ("click", "double click"):
        click(what, language, twice=(do == "double click"))
    elif do == "window":
        window_job(what, language)
    elif do == "app window":
        app_window(*what, command["app"], language)
    elif do == "show desktop":                   # "minimize everything": every window goes down, Jarvis's own too
        _put_away[:] = fingers.minimize_all()
        say(("Okay, everything is minimized.", "ठीक है, सब कुछ minimize कर दिया।"), language)
    elif do == "restore all":                    # "bring everything back", "maximize everything again"
        count = fingers.restore_all(_put_away or None) or fingers.restore_all()
        del _put_away[:]
        if count:
            say(("Okay, your windows are back.", "ठीक है, आपकी windows वापस आ गईं।"), language)
        elif "maxim" in command["heard"].lower():        # nothing was minimized, and you said "maximize": make them all big
            for window in fingers.all_windows(own=True):
                fingers.show(window, "maximize")
            say(("Okay, I maximized all your windows.", "ठीक है, सारी windows बड़ी कर दीं।"), language)
        else:
            say(("No window is minimized right now.", "अभी कोई भी window minimize नहीं है।"), language)
    elif do == "open apps":                      # "which apps are open?"
        names = []
        for title, program in fingers.open_names():
            name = (title or program).title()
            if name not in names:
                names.append(name)
        if names:
            print("   Open right now:", ", ".join(names))
            count, some = hands.in_words(len(names)), ", ".join(names[:6])
            say((f"You have {count} {'app' if len(names) == 1 else 'apps'} open: {some}.",
                 f"अभी आपके {count} apps खुले हैं: {some}."), language)
        else:
            say(("No app is open right now.", "अभी कोई भी app खुला नहीं है।"), language)
    elif do == "read this":
        if use_window(language) is not None:
            yours, before = fingers.copied(), fingers.copy_count()
            fingers.press("ctrl", "c")           # copy what you selected...
            time.sleep(0.4)
            text = fingers.copied() if fingers.copy_count() != before else ""
            if text and yours:
                fingers.put_copied(yours)        # ...give back what you had copied yourself...
            read_aloud(text, language)           # ...and read it
    elif do == "read clipboard":
        read_aloud(fingers.copied(), language)

    # ---- the laptop's hardware (senses.py only reads, so this is always safe)
    elif do == "sense":
        say(senses.TELL[what](), language)

    # ---- helpers
    elif do == "timer":
        say(hands.set_timer(what, lambda: ring(language)), language)
    elif do == "remind":
        seconds, about = what
        if not seconds:
            seconds = brain.seconds_from(hear(("In how many minutes?", "बताइए, कितने minute बाद याद दिलाना है?"), language, typed))
        if seconds:
            hands.set_timer(seconds, lambda: ring(language, about))
            how_long, how_long_hindi = hands._how_long(int(seconds))
            say((f"Okay, I will remind you in {how_long}.", f"ठीक है, {how_long_hindi} बाद याद दिला दूँगा।"), language)
        else:                                    # no time understood: at least don't lose it
            files.add_note("Reminder: " + about)
            say(("I did not get the time, so I wrote it in your notes instead.",
                 "Time समझ नहीं आया, इसलिए मैंने इसे आपके notes में लिख दिया।"), language)
    elif do == "sum":
        say(hands.work_out(*what), language)
    elif do == "set name":
        chat.remember_name(what)
        say((f"Nice to meet you, {what}. I will remember your name.",
             f"आपसे मिलकर अच्छा लगा, {what}। मैं आपका नाम याद रखूँगा।"), language)
    elif do == "about me":                       # "what do you know about me?"
        known, who = chat.about(), chat.name()
        if not settings.get("remember"):
            say(("Remembering is switched off in my Settings, so I only know what you told me since I started.",
                 "मेरी Settings में याद रखना बंद है, इसलिए मुझे बस वही पता है जो आपने मेरे शुरू होने के बाद बताया।"), language)
        elif not known and not who:
            say(("You have not told me anything about yourself yet. Tell me, for example: my favourite game is chess.",
                 "आपने अभी अपने बारे में कुछ नहीं बताया। जैसे बोलिए: my favourite game is chess।"), language)
        else:
            parts = ([f"your name is {who}"] if who else []) + [as_yours(fact) for fact in known[-6:]]
            say(("I know that " + ", and ".join(parts) + ".",
                 "आपने मुझे बताया था: " + ", ".join(([f"आपका नाम {who} है"] if who else []) + known[-6:]) + "।"), language)
    elif do == "forget me":                      # "forget everything about me": ask first
        if not chat.about() and not chat.name():
            say(("I don't know anything about you yet, so there is nothing to forget.",
                 "मुझे अभी आपके बारे में कुछ पता ही नहीं है, तो भूलने को कुछ नहीं है।"), language)
        elif may_i(("Should I forget everything you told me about yourself, and your name? Your notes stay. It can't be "
                    "undone. Say yes or no.",
                    "क्या मैं आपके बारे में बताई हर बात और आपका नाम भूल जाऊँ? आपके notes बचे रहेंगे। यह वापस नहीं आएगा। "
                    "हाँ बोलिए, या नहीं बोलिए।"), language, typed):
            chat.forget_me()
            say(("Done. I have forgotten everything about you.", "हो गया, आपके बारे में सब कुछ भूल गया।"), language)
        else:
            say(("Okay, I keep it.", "ठीक है, मैं इसे रहने देता हूँ।"), language)
    elif do == "my name":
        if chat.name():
            say((f"Your name is {chat.name()}.", f"आपका नाम {chat.name()} है।"), language)
        else:
            say(("You have not told me yet. Say: my name is, and then your name.",
                 "आपने अभी बताया नहीं। बोलिए: मेरा नाम, और फिर अपना नाम।"), language)
    elif do == "talk":
        # (Two answers are about the diary. They must be true: with the diary switched off he says so.)
        topic = what + " off" if what in ("privacy", "ram") and not DIARY else what
        speak(talk.answer(topic, language, chat.name()))
        if what in ("privacy", "ram") and settings.get("remember") and chat.about():
            say(("One more thing: what you tell me about yourself, like your favourite game, I keep in a file on this "
                 "laptop, so that I still know it tomorrow. Say: forget everything about me, to wipe it.",
                 "एक बात और: आप अपने बारे में जो बताते हैं, जैसे आपका favourite game, वो मैं इसी laptop की एक file में रखता हूँ, "
                 "ताकि कल भी याद रहे। उसे मिटाने के लिए बोलिए: forget everything about me।"), language)
        old = len(old_recordings()) if what == "privacy" else 0
        if old:                                  # the honest rest of the answer
            say((f"But {hands.in_words(old)} old recordings of your voice are still in my folder, from before. "
                 "Say: delete your diary, and I remove them too.",
                 f"पर आपकी आवाज़ की {hands.in_words(old)} पुरानी recordings अभी मेरे folder में हैं। बोलिए: delete your diary, "
                 "तो मैं उन्हें भी हटा दूँगा।"), language)
    elif do == "help":
        print(CAN_DO)
        say(("I can play music, open apps, make and find your files and folders, type and write for you, draw in "
             "Paint, handle your windows, change the settings, check the laptop's battery, memory and health, "
             "and chat with you. The full list is on the screen.",
             "मैं गाने चला सकता हूँ, apps खोल सकता हूँ, आपके files और folders बना और ढूँढ सकता हूँ, आपके लिए type कर "
             "सकता हूँ, Paint में drawing बना सकता हूँ, laptop की battery और memory बता सकता हूँ, और आपसे बातें कर "
             "सकता हूँ। पूरी list screen पर है।"), language)

    # ---- risky things: ask first
    elif do == "lock":
        say(("Locking the laptop.", "Laptop lock कर रहा हूँ।"), language)
        hands.lock()
    elif do == "sleep":
        if may_i(("Should I put the laptop to sleep? Say yes or no.", "Laptop को sleep कर दूँ? हाँ बोलिए, या नहीं बोलिए।"), language, typed):
            say(("Good night!", "Good night!"), language)
            hands.sleep()
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do in ("shutdown", "restart"):
        ask = (("Should I shut down the laptop? Say yes or no.", "Laptop बंद कर दूँ? हाँ बोलिए, या नहीं बोलिए।") if do == "shutdown"
               else ("Should I restart the laptop? Say yes or no.", "Laptop को बंद करके दोबारा चालू कर दूँ? हाँ बोलिए, या नहीं बोलिए।"))
        if may_i(ask, language, typed):
            hands.shut_down(restart=(do == "restart"))
            say(("Okay. It happens in twenty seconds. Say cancel shutdown to stop it.",
                 "ठीक है। Twenty seconds में हो जाएगा। रोकना हो तो बोलिए: cancel shutdown."), language)
        else:
            say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
    elif do == "ears off":
        _asleep = True
        say(("Okay, I am going to sleep. I won't listen for my name now. To wake me up, press Control Alt J and say: "
             "wake up.", "ठीक है, मैं सो रहा हूँ। अब मैं अपना नाम नहीं सुनूँगा। जगाने के लिए Control Alt J दबाइए और "
             "बोलिए: wake up."), language)
    elif do == "ears on":
        if _wake_on and not settings.get("wake_word"):     # ("Always listen" was switched off in Settings)
            _asleep = False
            settings.set("wake_word", True)
            say(("Okay, I listen for my name again. Say Hey Jarvis whenever you need me.",
                 "ठीक है, मैं फिर से अपना नाम सुनूँगा। जब भी ज़रूरत हो, Hey Jarvis बोलिए।"), language)
        elif not _wake_on:
            say(("I can't listen for my name on this laptop, so please use Control Alt J.",
                 "मैं इस laptop पर अपना नाम नहीं सुन सकता, इसलिए Control Alt J इस्तेमाल कीजिए।"), language)
        elif _asleep:
            _asleep = False
            say(("I am awake! Say Hey Jarvis whenever you need me.", "मैं जाग गया! जब भी ज़रूरत हो, Hey Jarvis बोलिए।"),
                language)
        else:
            say(("I am awake and listening for my name.", "मैं जागा हुआ हूँ और अपना नाम सुन रहा हूँ।"), language)
    elif do == "bye":
        say(("Goodbye!", "फिर मिलेंगे!"), language)
        return False
    return True


# ---------------------------------------------------------------- from hearing to doing

def show(command):
    line = command["do"] + (f" | {command['what']}" if command["what"] is not None else "")
    print(f"   Brain: {line}")
    log(f"heard: {command['heard']!r}  ->  {line}")


def settle(command):
    """Between two commands of one sentence: wait until the app that was just opened is really there, and in front."""
    if command["do"] in ("open", "open new") and command["app"] and command["app"]["close"]:
        for _ in range(30):
            windows = hands.windows_titled(command["app"]["close"])
            if windows:
                time.sleep(0.8)
                fingers.focus(windows[0])
                fingers.remember(windows[0])     # the next command is meant for this window
                return
            time.sleep(0.2)
    elif command["do"] in ("open", "open new", "unknown app", "make file", "website", "search", "chrome profile",
                           "open path", "youtube search"):
        time.sleep(2.5)
        window = fingers.front()                 # what just opened is in front now: the next command is meant for it
        if window and not fingers.is_own(window):
            fingers.remember(window)
    else:
        time.sleep(0.4)


def ai_may(command, heard=""):
    """May the AI brain start this command by itself? heard = your own sentence.

    Closing something is only allowed when YOUR sentence has a closing word in it ("close", "band", "cut" ...).
    """
    if _closes(command):
        return bool(_CLOSING.search(heard))
    if command["do"] == "see":                   # looking takes long: only when you pointed at something
        return bool(_POINTING.search(heard))
    return command["do"] == "window" or command["do"] in AI_MAY_DO


def do_all(commands, language, typed):
    """Do one command - or all the commands of one sentence - in order. Returns False when it is time to say goodbye.

    A sentence can also say "wait ten seconds" between two commands, "5 times" after one, and "do it again".
    """
    global _last_plan, _quiet, _missed
    if len(commands) == 1 and commands[0]["do"] == "repeat" and _last_plan:
        show(commands[0])                        # "do it again": your whole last sentence, not only its last command
        other, commands = commands[0], [dict(command) for command in _last_plan]
        if other["what"]:                        # "do the same with Calculator": the same steps, for another app
            commands = for_other_app(commands, other["what"], other["app"])
            if commands is None:
                say(("My last job was not about an app, so I can't do it with another one. Tell me the whole command.",
                     "मेरा पिछला काम किसी app का नहीं था, इसलिए उसे दूसरे app के साथ नहीं कर सकता। आप पूरा command फिर से बोलिए।"), language)
                return True
            _last_plan = [dict(command) for command in commands]     # ("again" now means this new one)
    elif not _in_background() and not any(command["do"] == "repeat" for command in commands):
        _last_plan = [dict(command) for command in commands]
    plan = _last_plan
    skip = set()
    for number, command in enumerate(commands):
        if number in skip:
            continue
        rest = commands[number + 1:]
        show(command)
        do, times = command["do"], int(command.get("times") or 1)
        if do == "wait":
            if rest and what_is_long(command["what"]):
                later(command["what"], rest, language, typed)    # a long wait: a timer does the rest
                return True
            if not pause(command["what"], language):
                return True                      # you stopped it
            if len(commands) == 1:               # only "wait five seconds", and nothing after it
                say(("Done waiting. What now?", "मैंने रुक लिया, अब बताइए क्या करूँ?"), language)
            continue
        # ---- "... 5 times"
        if times > 1 and do in ("volume up", "volume down", "brightness up", "brightness down"):
            size = (10 if "volume" in do else 20) * times * (1 if do.endswith("up") else -1)
            command, times = dict(command, do="change " + do.split()[0], what=size), 1
        elif times > 1 and do == "laugh":
            command, times = dict(command, what=times), 1
        elif times > 1 and do == "say":
            times = 1                            # (obey says it that often itself)
        elif times > 1 and do == "type" and command["what"]:
            # "type hello 5 times": one line for each, typed in one go
            command, times = dict(command, what="\n".join([command["what"]] * min(times, 100))), 1
        elif times > 1 and do == "open":
            command = dict(command, do="open new")               # "open Chrome 3 times": three windows
        most = 50 if do == "keys" else 20 if do in ("click", "double click", "talk", "sing") else 10
        if times > most:
            say((f"I do that {hands.in_words(most)} times at most.", f"यह मैं ज़्यादा से ज़्यादा {hands.in_words(most)} बार करता हूँ।"),
                language)
            times = most
        for turn in range(times):
            _quiet = turn > 0                    # he says "Opening Chrome" only the first time
            _missed = False
            try:
                carry_on = obey(command, language, typed)
            finally:
                _quiet = False
            if _missed:                          # "minimize Chrome for 5 seconds", but no Chrome is open:
                place = number + 1               # then there is nothing to wait for, and nothing to undo
                if len(commands) > place + 1 and commands[place]["do"] == "wait" and commands[place + 1].get("auto"):
                    skip.add(place)
                    place += 1
                while place < len(commands) and commands[place].get("auto"):
                    skip.add(place)
                    place += 1
            if not carry_on:
                return False
            if turn < times - 1:
                if stop_asked():
                    say(("Okay, I stop here.", "ठीक है, मैं यहीं रुक गया।"), language)
                    return True
                time.sleep(0.1 if do == "keys" else 0.7)
        if times > 1:
            say((f"Done, {hands.in_words(times)} times.", f"हो गया, पूरे {hands.in_words(times)} बार।"), language)
        if rest:
            settle(command)
    then = commands[-1].get("then") if commands else None
    if then:                                     # the sentence went on with something for the AI brain
        print(f'   And then: "{then}"')
        more = brain.plan([then]) or think_hard(then, language, typed)
        carry_on = do_all(more, language, typed) if more else True
        _last_plan = plan                        # ("do it again" still means the WHOLE sentence)
        return carry_on
    return True


def for_other_app(commands, name, app):
    """The same steps, but for another app: "open Notepad for 5 seconds", and then "do the same with Calculator".

    Returns the new steps - or None, if no step was about an app.
    """
    changed, new = False, []
    for command in commands:
        if command["do"] in ("open", "open new", "close") and command["app"]:
            command, changed = dict(command, what=name, app=app), True
        elif command["do"] == "app window" and command["app"] and command["what"][1] != "Jarvis":
            command, changed = dict(command, what=(command["what"][0], name, name.lower()), app=app), True
        new.append(command)
    return new if changed else None


def what_is_long(seconds):
    """Is this wait too long to just stand there? Then a timer does the rest, and Jarvis stays free for you."""
    return seconds > LONG_WAIT


# "I will play it right away." - words like these from the AI brain are a promise. If it then wrote no command,
# nothing would happen. So Jarvis does not say them, and asks it once more: do it now, or say honestly that you can't.
_PROMISE = re.compile(r"\b(?:i will|i'll|i am going to|i'm going to|let me|right away|one moment|just a moment|"
                      r"just a second|give me a moment|working on it)\b|(?:चला|खोल|कर|ढूँढ|बजा|लगा|दिखा|बना|खोज) "
                      r"(?:देता|रहा|दूँगा|लेता) |(?:चलाता|खोलता|करता|ढूँढता|बजाता|लगाता|दिखाता|बनाता|खोजता) हूँ|"
                      r"(?:चलाऊँगा|खोलूँगा|करूँगा|ढूँढूँगा|बजाऊँगा|लगाऊँगा)", re.I)
_CANT = re.compile(r"\b(?:can't|cannot|can not|sorry|unable|not able)\b|नहीं कर सकता|माफ़", re.I)
_A_JOB = re.compile(r"\b(?:play|open|close|search|minimi[sz]e|maximi[sz]e|type|write|draw|download|bring|show|"
                    r"chalao|chala|bajao|kholo|khol|band|dhundo|dikhao|dikha|banao|lagao|laga|song|video|gaana|gaane)\b", re.I)
_ADVICE = re.compile(r"\bwhat (?:should|shall|do|can|could|must) i do\b|\bwhat to do\b|\b(?:ab )?(?:main |mai |mein )?kya "
                     r"(?:karu|karun|karoon|karoo|karna chahiye|kar sakta|kar sakti)\b", re.I)
# "Ek kavita sunao" / "tell me a poem": you want to HEAR it.  "Ek kavita likho" / "write a poem": you want it typed.
_HEAR_IT = re.compile(r"\b(?:sunao|sunaao|suna|sunana|sunna|tell|recite|hear|bolo|batao)\b", re.I)
_WRITE_IT = re.compile(r"\b(?:likh\w*|write|written|writing|type|typed|note|notepad|file|save)\b", re.I)
# "I will lower the volume for you." - a promise of one of his OWN actions is empty, whatever your sentence was
# ("it is so loud, my ears hurt" has no command word in it).
_OWN_JOB = re.compile(r"\b(?:i will|i'll|i am going to|i'm going to|let me)\b.{0,40}\b(?:volume|sound|brightness|lower|raise|"
                      r"increase|decrease|reduce|turn (?:it|that|the|this)|mute|unmute|open|close|play|pause|minimi[sz]e|"
                      r"maximi[sz]e|remind|timer|alarm|screenshot)\b", re.I)
# "I have closed the notepad for you." - said without a command, that is PRETENDING: nothing was closed.
_CLAIM =re.compile(r"\b(?:i have|i've|i just|i have just|i've just|i already|i have already) (?:now )?(?:closed|opened|"
                    r"played|launched|minimi[sz]ed|maximi[sz]ed|searched|removed|deleted|stopped|paused|saved|typed|"
                    r"drawn|created|moved|hidden|increased|decreased|lowered|raised|muted|unmuted|switched|downloaded|"
                    r"shut|restarted|locked|renamed|sent|turned (?:on|off|up|down)|put on|taken a screenshot|"
                    r"set (?:a|the|your) (?:timer|alarm|reminder|volume|brightness)|made (?:a|the) (?:folder|file))\b|"
                    r"मैंने .{0,40}(?:कर दिया|कर दी|कर दिए|खोल दिया|खोल दी|चला दिया|हटा दिया|हटा दी|लगा दिया|लगा दी|"
                    r"बना दिया|बना दी|बजा दिया|रोक दिया)", re.I)
# ...unless you asked about something that happened before ("what did you just do?").
_ABOUT_BEFORE = re.compile(r"\b(?:did you|what did|have you|had you|you just|just now|kya kiya|kya bola|kya kaha|"
                           r"abhi kya|pehle kya)\b", re.I)


def _empty_words(piece, heard):
    """Did the AI brain only PROMISE ("I will play it right away") or PRETEND ("I have closed it")?

    piece = a sentence it wants to say, heard = your own sentence. Such words come without a command,
    so nothing would really happen: Jarvis does not say them, and asks the AI brain to really do it.
    """
    if _CANT.search(piece):
        return False                             # "Sorry, I can't ..." is honest
    if _PROMISE.search(piece) and (_A_JOB.search(heard) or _OWN_JOB.search(piece)):
        return True
    return bool(_CLAIM.search(piece)) and not _ABOUT_BEFORE.search(heard)


def _closes(command):
    """Is this a command that closes something?"""
    return command["do"] in ("close", "close like") or (command["do"] == "window" and command["what"] == "close") \
        or (command["do"] == "keys" and command["what"] in ("close tab", "delete"))


def think_hard(text, language, typed=False):
    """The quick brain does not know: ask the AI brain.

    It either answers in words (Jarvis says them, and this gives back None), or it turns your sentence
    into simple commands for the quick brain (then those are given back, to be done).
    """
    if not chat.ready and _ai_waking is not None and _ai_waking.is_alive():
        say(("One moment, my thinking brain is still waking up. Please say it again in a few seconds.",
             "एक moment, मेरा सोचने वाला दिमाग़ अभी जाग रहा है। थोड़ी देर में फिर से बोलिए।"), language)
        return None
    print("   (thinking...)")
    # "I spilled water on my keyboard, what should I do?" asks for ADVICE: an answer in words, never an action.
    # (Unless you point at something - "this box popped up, what should I do with it?" - then he may look.)
    question, in_words, nudged = text, bool(_ADVICE.search(text)) and not _POINTING.search(text), False
    for _ in range(3):
        told = {"said": []}

        def answer():                            # hands the AI brain's sentences to the mouth, one by one
            for kind, piece in chat.ask(question, language, chat.name(), in_words=in_words):
                if kind == "do":                 # the AI brain turned it into a simple command
                    told["do"] = piece
                    return
                if _empty_words(piece, text):    # a promise, or "I have done it" - but there is no command:
                    told["empty"] = piece        # that would be a lie, so it is not said aloud
                    return
                told["said"].append(piece)
                yield piece

        if not speak(answer(), keep=False):      # Jarvis starts talking while the rest is still being written
            log(f"heard: {text!r}  ->  AI brain was stopped after: {' '.join(told['said'])!r}")
            return None                          # you stopped him
        spoken = " ".join(told["said"])
        if "do" in told:
            commands = brain.plan([told["do"]])  # (it may be two in one: "open paint and draw a rocket")
            # "Ek kahani sunao" - and the AI brain wants to play a song? That is never right: ask it once more.
            # (The same for writing it into Notepad: "kavita SUNAO" wants to hear the poem, not to get it typed.)
            to_hear = commands and commands[0]["do"] == "compose" and _HEAR_IT.search(text) and not _WRITE_IT.search(text)
            if commands and (to_hear or commands[0]["do"] in ("play", "random song") and brain.asks_to_tell(text)) and not in_words:
                log(f"heard: {text!r}  ->  AI brain wanted {told['do']!r} for something to tell: asked again")
                in_words = True
                continue
            # It wants to look at the screen, but you did not point at anything ("what is a noun?"): no long look,
            # it is asked to answer from its own head.
            if commands and commands[0]["do"] == "see" and not ai_may(commands[0], text) and not in_words:
                log(f"heard: {text!r}  ->  AI brain wanted to look at the screen without a reason: asked again")
                in_words = True
                continue
            if commands and all(ai_may(command, text) for command in commands):
                for command in commands:
                    command["heard"] = text
                chat.remember("yes, do it" if nudged else text, language, do=told["do"])
                return commands
            # It wants to CLOSE something, but you did not say a closing word ("I am done with Notepad").
            # Closing is never guessed: Jarvis asks you first.
            if commands and all(ai_may(command, text) or _closes(command) for command in commands):
                log(f"heard: {text!r}  ->  AI brain wanted {told['do']!r}: asked first")
                if may_i((f"Do you want me to {told['do']}? Say yes or no.",
                          f"क्या आप चाहते हैं कि मैं यह करूँ: {told['do']}? हाँ बोलिए, या नहीं बोलिए।"), language, typed):
                    for command in commands:
                        command["heard"] = text
                    chat.remember("yes, do it" if nudged else text, language, do=told["do"])
                    return commands
                say(("Okay, I will not.", "ठीक है, नहीं करता।"), language)
                return None
            log(f"heard: {text!r}  ->  not understood (AI brain wanted: {told['do']!r})")
        elif "empty" in told:
            log(f"heard: {text!r}  ->  AI brain only said {(spoken + ' ' + told['empty']).strip()!r}, without a command")
            if not nudged:                       # ask it once more: do it now, or say honestly that you can't
                question, in_words, nudged = chat.PROMISED, False, True
                continue
            say(("Sorry, I could not do that. Please say it in a simpler way.",
                 "माफ़ कीजिए, यह मुझसे नहीं हो पाया। थोड़ा आसान शब्दों में बोलिए।"), language)
            return None
        elif spoken:
            log(f"heard: {text!r}  ->  AI brain said: {spoken!r}")
            return None
        else:
            log(f"heard: {text!r}  ->  not understood")
        say(("Sorry, I did not understand that.", "माफ़ कीजिए, मुझे समझ नहीं आया।"), language)
        return None
    return None


def handle(guesses, language, typed):
    """From what was heard to what is done. Returns False when it is time to say goodbye."""
    global _ai_knows
    del _said[:]
    _ai_knows = False
    heard = guesses[0]
    brain.NOW_OPEN = fingers.open_names()        # the apps that are open now: a badly heard name is probably one of them
    commands = brain.plan(guesses)               # the quick brain: one command, or a few ("open notepad and type hello")
    if commands is None and _POINTS.search(brain._tidy(heard)) and the_glance():
        # "Who is the singer of this song?": he looked at your screen when he woke up, so he answers from that look
        commands = [{"do": "see", "what": heard.strip(), "app": None, "heard": heard}]
    quick = commands is not None
    try:
        if not quick:
            chat.notice(heard)                   # "my favourite game is chess": kept for tomorrow (Settings: Remember)
            commands = think_hard(heard, language, typed)       # the AI brain: it chats, or it finds the commands
            if commands is None:
                return True
        return do_all(commands, language, typed)
    finally:
        # Tell the AI brain what happened, so that it can make sense of "what do you mean?" or "no, the other one".
        said = " ".join(_said)
        if quick and all(command["do"] in ("talk", "sing") for command in commands):
            chat.remember(heard, language, reply=said)
        elif quick and _ai_knows:
            pass                                 # (a question about the screen: the AI brain answered it itself)
        elif quick:
            chat.remember(heard, language, do=brain.plain(heard))
            chat.result(said)
        elif commands:
            chat.result(said)
        threading.Thread(target=chat.catch_up, daemon=True).start()     # ...and let it read that in the background


# ---------------------------------------------------------------- the keyboard and the hotkey

def _window_talk():
    """The Talk button in his window: the same as Ctrl+Alt+J."""
    global _pressed
    _pressed = time.time()
    mouth.stop()
    _events.put("")


def _window_typed(text):
    """A command typed into the box in his window."""
    global _pressed
    _pressed = time.time()
    mouth.stop()
    _events.put(text.strip())


def _keyboard():
    """Runs in the background: waits for lines typed (or just Enter pressed) in Jarvis's window."""
    global _pressed
    while True:
        try:
            line = input()
        except EOFError:                         # the window is gone
            _events.put("q")
            return
        _pressed = time.time()
        mouth.stop()                             # if Jarvis is talking, he stops to listen
        _events.put(line.strip())


def _hotkey():
    """Runs in the background: waits for Ctrl + Alt + J, pressed in ANY window."""
    global _pressed
    user = ctypes.windll.user32
    if not user.RegisterHotKey(None, 1, 0x4003, ord(HOTKEY)):      # 0x4003 = Ctrl + Alt, and no repeating
        print(f"(Another program already uses Ctrl + Alt + {HOTKEY}, so only Enter works.)")
        return
    message = wintypes.MSG()
    while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == 0x0312:            # Windows' message for "your hotkey was pressed"
            _pressed = time.time()
            mouth.stop()
            _events.put("")


def _wake_ear():
    """Runs in the background: listens for "Hey Jarvis", and then does what the hotkey does."""
    global _pressed, _woken
    try:
        ear = wake.WakeEar(wake.load_checker(ears._english) if ears._english is not None else None)
    except Exception as problem:
        print(f"\n(The wake ear could not start, so please use Enter or Ctrl+Alt+{HOTKEY}. The reason: {problem})")
        return
    global _speaker
    speaker = _speaker = wake.speaker_ear()      # hears what the laptop itself plays (a video, a song)
    pieces = queue.Queue(maxsize=100)            # (10 seconds of sound: if the wake ear ever falls behind, it skips some)
    ears.listeners.append(pieces.put_nowait)
    while True:
        try:
            piece = pieces.get(timeout=1)
        except queue.Empty:
            continue
        # Only while Jarvis waits for you: not while he listens, works or talks (he must not wake himself up by
        # saying his own name), and not in the first 1.5 seconds after he spoke.
        try:
            free = (_idle and _events.empty() and not mouth.talking and time.time() - mouth.quiet_since > 1.5
                    and hearing_name())
            if ear.hear(piece, decide=free) and _idle and _events.empty():
                if speaker is not None and speaker.said_it(ear.word_end, ear.checker):
                    continue                     # the name came out of the laptop's speaker (a video, a song): not you
                _pressed, _woken = ear.word_end, True
                _events.put("")
        except Exception:                        # one bad piece of sound must never stop the wake ear for good
            time.sleep(0.1)


def hello(name):
    """His first words, in his personality (Settings)."""
    style = settings.get("personality")
    if style == "buddy":
        return f"Hey{' ' + name if name else ''}, {greeting().lower()}! Your buddy Jarvis is here. What is the plan today?"
    if style == "calm":
        return f"{greeting()}{', ' + name if name else ''}. I am ready."
    return f"{greeting()}{', ' + name if name else ''}! Jarvis at your service. What shall we do today?"


_YOUR = {"my": "your", "mine": "yours", "myself": "yourself", "i": "you", "im": "you are", "i'm": "you are", "am": "are",
         "me": "you", "was": "were"}


def as_yours(fact):
    """ "my favourite game is chess" -> "your favourite game is chess" (for saying it back to you)."""
    words = fact.split()
    if not words or words[0].lower() not in ("my", "i", "i'm", "im"):
        return fact
    swapped = [_YOUR.get(word.lower(), word) if word.lower() != "am" or place and words[place - 1].lower() == "i" else word
               for place, word in enumerate(words)]
    return " ".join(swapped)


def hearing_name():
    """Does Jarvis listen for "Hey Jarvis" right now? Not when "Always listen" is off in Settings, or he sleeps."""
    return _wake_on and settings.get("wake_word") and not _asleep


def mic_as_wanted():
    """While Jarvis waits: the microphone is on only when he listens for his name (Settings: "Always listen")."""
    if hearing_name():
        ears.open_mic()
    elif _idle and not ears._recording:          # (never in the middle of hearing a command)
        ears.close_mic()
    if _speaker is not None:
        _speaker.paused = not hearing_name()     # (the speaker ear is only needed for the name, too)


_awake_changed = threading.Event()


def _keep_awake():
    """Windows puts the laptop to sleep after some minutes without a key press or mouse move (on this laptop: 10
    minutes on battery). Talking to Jarvis is no key press, so the laptop fell asleep and he could not hear "Hey
    Jarvis" any more. While Jarvis runs, this asks Windows to stay awake (the screen may still switch off; he keeps
    hearing you). "Keep the laptop awake" in Settings switches it off, to save battery."""
    while True:
        try:
            on = settings.get("keep_awake")
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0))  # CONTINUOUS|SYSTEM
        except Exception:
            pass
        _awake_changed.wait()
        _awake_changed.clear()


def _no_console_pause():
    """In the black window, a mouse click can start "select" mode. While it lasts, Windows PAUSES Jarvis as soon as he
    writes something there, so he seemed deaf until a key was pressed. That mode is switched off here.
    (Text can still be copied: right-click the title bar > Edit > Mark.)"""
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)
        mode = wintypes.DWORD()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, (mode.value & ~0x0040) | 0x0080)
    except Exception:
        pass


SPEEDS = {"slow": 1.0, "normal": 1.15, "fast": 1.3}


def _setting_changed(key, value):
    """Someone changed a setting in the window: use it at once."""
    if key in ("wake_word",):
        mic_as_wanted()
        face.state("asleep" if _asleep else "waiting") if _idle else None
    elif key == "keep_awake":
        _awake_changed.set()
    elif key == "voice_speed":
        mouth.SPEED = SPEEDS.get(value, mouth.SPEED)
    elif key in ("personality", "remember"):     # the AI brain reads its new rules now, not when you next ask it
        threading.Thread(target=chat.catch_up, daemon=True).start()


# How the ears may write the name: Jarvis, Jaarvis, Charvis, Jervis, Travis, Jarbis, जार्विस ...
_NAME_LIKE = re.compile(r"^(?:[a-z]*(?:rvis|rvi|rvees|rvish|rbis)|[a-z]{0,4}(?:vis|bis)|जार्विस|जारविस|जार्वीस|जार्विश|जारवीस)$")
_MARKS = r"[.,!?।;:'\"()\-]"                     # (not \W: that would cut the Hindi vowel signs off too)
_after_wake = False                              # True while the ears listen after "Hey Jarvis"


def after_the_name(text):
    """What you said after "Hey Jarvis":  "Hey Jarvis, open Notepad." -> "open Notepad."

    The recording after "Hey Jarvis" starts a little before the name, so the name (and maybe a word before it)
    is in it. Without a name in the first words, the text stays as it is.
    """
    words = text.split()
    for place, word in enumerate(words[:6]):
        bare = re.sub(_MARKS, "", word.lower())
        if _NAME_LIKE.match(bare) or (len(bare) >= 5 and brain._alike(bare, "jarvis") >= 0.7):     # ("Jarvitt")
            return " ".join(words[place + 1:]).lstrip(" ,.!?।;:-")
    return text.strip()


def just_a_name(text):
    """After "Hey Jarvis" the ears sometimes write the name strangely ("Hijar."). One or two words that sound a bit
    like it, and that are no command at all: then you only said the name."""
    words = re.sub(_MARKS, "", text.lower()).split()
    return (1 <= len(words) <= 2 and any(max(brain._alike(word, "jarvis"), brain._alike(word, "heyjarvis")) >= 0.5
                                         for word in words) and brain.plan([text]) is None)


def only_the_name(text):
    """Did you only say "Hey Jarvis" (and nothing else yet)?"""
    return not re.sub(_MARKS, "", after_the_name(text)).strip()


def _judge(guesses):
    """Helps the ears notice an unfinished sentence (the brain's judge, and: only "Hey Jarvis" so far)."""
    if _after_wake and guesses and only_the_name(guesses[0]):
        return "name"
    return brain.judge(guesses)


def follow_up_ok():
    """May Jarvis listen once more, without his name? Not while asleep, not when you pressed a key or typed meanwhile,
    and not when something plays on the laptop: a song he just started would be taken for your words."""
    if not FOLLOW_UP or not settings.get("follow_up") or _asleep or not _events.empty():
        return False
    time.sleep(0.3)                              # (a song that was paused for you needs a moment to go on again)
    if music.is_playing():
        return False
    return not played_since(mouth.quiet_since + 0.5)


def played_since(moment):
    """Did the laptop's speaker play anything after this moment? (His own voice ends at mouth.quiet_since.)"""
    return _speaker is not None and _speaker.last_sound > moment


def main():
    global _ai_waking, _woken, _after_wake, _wake_on
    fingers.watch()                              # start remembering which window you use
    try:                                         # keep the diary small
        if LOG.stat().st_size > 300_000:
            LOG.write_bytes(LOG.read_bytes()[-150_000:])
    except OSError:
        pass
    log("--- Jarvis started")
    _no_console_pause()
    print("Waking up Jarvis...")
    mouth.SPEED = SPEEDS.get(settings.get("voice_speed"), mouth.SPEED)
    ears.can_restart_sound = lambda: not mouth.talking    # (the watchdog may restart the sound system only then)
    threading.Thread(target=_keep_awake, daemon=True).start()
    settings.watch(_setting_changed)
    threading.Thread(target=apps.load_installed, daemon=True).start()     # the list of installed apps
    _ai_waking = threading.Thread(target=chat.wake_up, daemon=True)       # the AI brain (takes the longest)
    _ai_waking.start()
    ears.wake_up()
    ears.judge = _judge                          # the brain helps the ears notice an unfinished sentence
    chat.learn(files.notes())                    # the AI brain should know your notes
    print(f"(Ears: {ears.using})")
    print(CAN_DO)
    if senses.on_battery():
        print("\n(Tip: the laptop is running on battery. With the charger plugged in, I think about twice as fast.)")
    threading.Thread(target=_keyboard, daemon=True).start()
    threading.Thread(target=_hotkey, daemon=True).start()
    if WINDOW:
        mouth.watchers.append(face.him)
        mouth.sound_watchers.append(face.sound)  # his voice moves the sound bars...
        ears.listeners.append(face.sound)        # ...and so does yours (only drawn, never kept)
        face.start(talk=_window_talk, typed=_window_typed, close=lambda: _events.put("q"),
                   is_talking=lambda: mouth.talking, name=chat.name, big=settings.get("start_big"))
    waking_word = _wake_on = WAKE_WORD and wake.ready()
    if waking_word:
        threading.Thread(target=_wake_ear, daemon=True).start()
    elif WAKE_WORD:
        print(f"\n(The wake ear's model files are missing in {wake.FOLDER}, so \"Hey Jarvis\" does not work yet.)")
    name = chat.name()
    speak(hello(name))

    ask = (f'Say "Hey Jarvis" or "Okay Jarvis", or press Enter here (or Ctrl+Alt+{HOTKEY} anywhere) and speak.' if waking_word else
           f"Press Enter here (or Ctrl+Alt+{HOTKEY} anywhere) and speak.")
    asleep = f"I am asleep (I don't listen for my name). Press Enter here (or Ctrl+Alt+{HOTKEY} anywhere) and speak."
    plain = f"Press Enter here (or Ctrl+Alt+{HOTKEY} anywhere) and speak."      # ("Always listen" is off)
    carry_on, again = True, False
    while carry_on:
        if again and follow_up_ok():
            typed = ""                           # one more command without the name (see FOLLOW_UP)
        else:
            again = False
            typed = next_line(f"\n{asleep if _asleep else ask if hearing_name() else plain} Or type a command, or q to quit: ")
        if typed.lower() == "q":
            speak("Goodbye!")
            break
        music.hush()                             # pause the music so Jarvis hears you, not the song
        try:
            if typed:                            # you typed the command instead of saying it
                guesses, language = [typed], ears.language_of(typed)
                face.you(typed)
                face.state("thinking")
            elif again:                          # right after his answer: no name needed
                again = False
                start_glance()
                print(f"   (Anything else? For {FOLLOW_UP} seconds you can speak without my name.)")
                face.state("listening")
                started = time.time()
                text, language, seconds = ears.listen(fresh=True, wait=FOLLOW_UP)
                if not text or played_since(started):
                    continue                     # nothing said (or it was the laptop's own sound): wait for the name
                guesses = [guess for guess in ears.last_guesses if guess.strip()] or [text]
                blip(I_HEARD)
                print(f"You said: {text}    (understood {seconds:.1f} seconds after your last word)")
                face.you(text)
                face.state("thinking")
            else:
                woke, _woken = _woken, False
                start_glance()                   # one quick look at your screen, while you talk
                print('Listening...   (you called me)' if woke else "Listening...")
                face.state("listening")
                if settings.get("ta_ding"):
                    blip(I_LISTEN)
                if woke:
                    # "Hey Jarvis, open Notepad" in one breath: the recording starts just before the name, so the
                    # command right behind it is not lost. (The ears hear the whole sentence better; the brain
                    # leaves "Hey Jarvis" out.)
                    _after_wake = True
                    try:
                        text, language, seconds = ears.listen(since=_pressed, lead=WAKE_LEAD)
                    finally:
                        _after_wake = False
                    ears.last_guesses = [after_the_name(guess) for guess in ears.last_guesses]
                    text = after_the_name(text)
                else:
                    # Start from the moment you pressed the key, so your first word is never lost.
                    # (Not when a song was just paused: then that bit of sound is the song.)
                    # People often start talking just BEFORE they press: so the sound of the moment before the key
                    # counts too - but not if Jarvis himself was still talking then.
                    early = ears.LEAD if _pressed - mouth.quiet_since > ears.LEAD + 0.7 and not mouth.talking else 0.3
                    text, language, seconds = ears.listen(since=None if music._hushed else _pressed, lead=early)
                guesses = [guess for guess in ears.last_guesses if guess.strip()] or [text]
                if woke and (not re.sub(_MARKS, "", text).strip() or just_a_name(text)):
                    text = ""                        # "Hey Jarvis" ... and then nothing yet: he asks, and listens again
                if woke and not text:
                    speak("Yes?")
                    text, language, seconds = ears.listen(fresh=True)
                    guesses = ears.last_guesses
                if not text:
                    speak("Sorry, I didn't hear anything.")
                    continue
                blip(I_HEARD)
                print(f"You said: {text}    (understood {seconds:.1f} seconds after your last word)")
                face.you(text)
                face.state("thinking")
                if len(guesses) > 1:             # the ears' other ideas go into the diary: handy when he misheard
                    log(f"ears also thought: {guesses[1:4]!r}")
            carry_on = handle(guesses, language, bool(typed))
            again = not typed                    # you spoke: you may say one more thing without the name
        except Exception as problem:             # one broken command must not stop Jarvis
            again = False
            log(f"PROBLEM with {guesses if 'guesses' in dir() else typed!r}: {problem!r}")
            print(f"   (Something went wrong: {problem})")
            speak("Sorry, something went wrong with that.")
        finally:
            forget_glance()                      # (the look at the screen is thrown away)
            music.unhush()                       # ...and let the music go on
    music.forget_hush()
    chat.sleep()
    log("--- Jarvis stopped")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)                                  # the background helpers are still waiting for keys: stop them too
