"""Jarvis's BRAIN (the quick part): works out which command you mean.

The ears hand the brain a few guesses of what you said, best guess first:
    "Aavaaz kab kar."     "Aavaaz kam karo."
The brain tries three things, from strict to loose:

  1. EXAMPLE SENTENCES. Every command has example sentences. The brain compares
     your sentence with them letter by letter and takes the most similar one,
     so a small hearing mistake ("kab kar" for "kam karo") does not matter.
  2. PATTERNS for commands with a free part, like  "play ... on YouTube"
     or  "5 minute ka timer lagao".
  3. KEY WORDS. "zara volume thoda sa kam kar do na" has a volume word and a
     "less" word, so it must mean: volume down.

If none of these fit, the brain says "I don't know" (None), and Jarvis asks his
slower but smarter AI brain in chat.py.

The brain only DECIDES. Doing the thing is the job of hands.py and music.py.
"""
import re
import time
from difflib import SequenceMatcher

from datetime import datetime, timedelta

import apps
import switches
import draw
from talk import TALK

SURE_ENOUGH = 0.8      # how similar (0 to 1) a guess must be to an example sentence
CLEAR_WINNER = 0.05    # and how far ahead of the second-best command it must be

# ---------------------------------------------------------------- 1. example sentences
# Small letters, and without the word "Jarvis".
SENTENCES = {
    "time": ["what is the time", "what is the time right now", "what time is it", "tell me the time",
             "time kya hua hai", "samay kya hua hai", "kitne baje hain", "kitna baja hai", "time batao",
             "samay batao", "abhi kya time hua hai", "time kya ho raha hai"],
    "day": ["what day is it", "what day is it today", "which day is it today", "what is the date",
            "what is the date today", "what is todays date", "aaj kaun sa din hai", "aaj kya din hai",
            "aaj kaun sa day hai", "aaj kya date hai", "aaj ki date kya hai", "aaj kya tareekh hai", "date batao"],
    "battery": ["how much battery is left", "what is the battery level", "battery status", "how much charge is left",
                "battery kitni bachi hai", "battery kitni hai", "kitni battery bachi hai", "battery kitna bacha hai",
                "battery kitne percent hai", "battery batao", "charging kitni hai", "what is the charge of my laptop",
                "how much charge do i have", "is the laptop charging", "laptop kitna charge hai", "kitna charge bacha hai",
                "charge kitna hai", "kya charger laga hai", "check the battery"],
    "volume up": ["increase the volume", "volume up", "turn up the volume", "turn the volume up", "raise the volume",
                  "make it louder", "louder", "volume badhao", "volume badha do", "volume zyada karo", "volume tez karo",
                  "aavaaz badhao", "aavaaz badha do", "aavaaz zyada karo", "aavaaz tez karo"],
    "volume down": ["decrease the volume", "volume down", "turn down the volume", "turn the volume down",
                    "lower the volume", "reduce the volume", "make it quieter", "volume kam karo", "volume kam kar do",
                    "volume ghatao", "volume dheere karo", "aavaaz kam karo", "aavaaz kam kar do",
                    "aavaaz dheere karo", "aavaaz dheemi karo"],
    "mute": ["mute", "mute the volume", "mute the sound", "mute karo", "mute kar do", "aavaaz band karo",
             "volume band karo", "sound off"],
    "unmute": ["unmute", "unmute the volume", "unmute karo", "aavaaz chalu karo", "sound on", "aavaaz wapas lao"],
    "brightness up": ["increase the brightness", "brightness up", "make the screen brighter", "brightness badhao",
                      "brightness badha do", "brightness zyada karo", "screen ki roshni badhao", "roshni badhao"],
    "brightness down": ["decrease the brightness", "brightness down", "lower the brightness", "reduce the brightness",
                        "dim the screen", "brightness kam karo", "brightness kam kar do", "roshni kam karo",
                        "screen ki roshni kam karo"],
    "screenshot": ["take a screenshot", "take screenshot", "screenshot", "capture the screen", "screenshot lo",
                   "screenshot le lo", "screenshot lelo", "screen ki photo lo", "screenshot khicho"],
    "lock": ["lock the laptop", "lock the screen", "lock the computer", "lock my pc", "laptop lock karo",
             "screen lock karo", "lock kar do", "computer lock kar do"],
    "sleep": ["sleep", "put the laptop to sleep", "sleep mode", "go to sleep mode", "laptop ko sleep karo",
              "laptop sleep kar do", "laptop ko sula do", "computer ko sleep mode mein daalo"],
    "shutdown": ["shut down", "shutdown", "shut down the laptop", "shut down the computer", "turn off the laptop",
                 "turn off the computer", "switch off the laptop", "laptop band karo", "laptop band kar do",
                 "computer band karo", "computer band kar do", "laptop shutdown karo", "system band kar do"],
    "restart": ["restart", "restart the laptop", "restart the computer", "reboot", "laptop restart karo",
                "computer restart kar do", "laptop dobara chalu karo"],
    "cancel shutdown": ["cancel shutdown", "cancel the shutdown", "stop the shutdown", "do not shut down",
                        "shutdown cancel karo", "shutdown mat karo", "shutdown rok do", "band mat karo"],
    "show desktop": ["show desktop", "show the desktop", "minimize everything", "minimize all windows",
                     "hide all windows", "desktop dikhao", "sab minimize karo", "sab window minimize kar do",
                     "saari windows hatao"],
    "restore all": ["maximize everything", "maximize everything again", "maximize all windows", "maximize all the windows",
                    "maximize all the open windows", "bring everything back", "bring all windows back",
                    "bring all the windows back", "bring back all the windows", "restore everything",
                    "restore all windows", "show all windows", "show all the windows again", "open everything again",
                    "open all the windows again", "unminimize everything", "undo minimize", "sab wapas lao",
                    "sab kuch wapas lao", "sab window wapas lao", "saari windows wapas lao", "sab maximize karo",
                    "sab kuch wapas kholo", "sab windows wapas kholo", "sab wapas kholo"],
    # Jarvis asks "yes or no" before this one.
    "close all": ["close everything", "close all windows", "close all the windows", "close all apps",
                  "close all the apps", "close all open windows", "sab band karo", "sab kuch band karo",
                  "sab windows band karo", "saari windows band kar do", "sab apps band karo"],
    "open apps": ["which apps are open", "what apps are open", "which windows are open", "what windows are open",
                  "what is open right now", "what all is open", "which apps are running", "what apps are running",
                  "list the open windows", "list the open apps", "show me the open apps", "how many windows are open",
                  "how many apps are open", "kaun kaun se apps khule hain", "kaun se apps khule hain",
                  "kya kya khula hai", "kaun si windows khuli hain", "kitni windows khuli hain", "kitne apps khule hain"],
    "sing": ["sing a song", "sing a song for me", "sing for me", "sing something", "sing me a song", "sing",
             "do you sing", "gaana gao", "ek gaana gao", "gaana gaa do", "kuch gao", "gaa kar sunao",
             "gaana gaakar sunao", "gaana gaa kar sunao", "tum gaana gaa sakte ho", "tum gao"],
    "pause": ["pause", "pause it", "pause the music", "pause the song", "pause the video", "pause karo",
              "pause kar do", "gaana roko", "gaana rok do", "video roko", "video rok do", "ruko", "ruk jao",
              "hold on", "wait"],
    "resume": ["resume", "resume the music", "resume the song", "continue", "continue the song", "play", "play it",
               "unpause", "resume karo", "play karo", "wapas chalao", "phir se chalao", "gaana wapas chalao",
               "chalu karo", "continue karo"],
    "stop music": ["stop the music", "stop the song", "stop the video", "stop music", "close the music",
                   "close the song", "close the video", "gaana band karo", "gaana band kar do", "music band karo",
                   "video band karo", "song band karo", "gaane band karo", "youtube band karo", "close youtube",
                   "gaana hatao"],
    "next song": ["next song", "next", "next video", "play the next song", "play another song", "another song",
                  "change the song", "skip", "skip this song", "agla gaana", "agla gaana chalao", "doosra gaana",
                  "doosra gaana chalao", "doosra gaana lagao", "gaana badlo", "gaana badal do", "koi aur gaana chalao",
                  "ye gaana achha nahi hai"],
    "random song": ["play a random song", "play a song", "play any song", "play some music", "play music",
                    "play something", "play some songs", "random song", "koi gaana chalao", "gaana chalao",
                    "gaane chalao", "koi bhi gaana chalao", "random gaana chalao", "music chalao", "gaana bajao",
                    "kuch gaane sunao", "ek gaana sunao", "gaana sunao", "gaana lagao", "kuch music lagao",
                    "mujhe gaana sunna hai", "gaana sunne ka mann hai", "gaana sunne ka man hai",
                    "i want to listen to music", "i want to hear a song"],
    "now playing": ["what song is this", "which song is this", "what is playing", "what is this song",
                    "name of this song", "ye kaun sa gaana hai", "kaun sa gaana chal raha hai", "ye gaana kaun sa hai",
                    "is gaane ka naam kya hai"],
    "cancel timer": ["cancel the timer", "stop the timer", "cancel timer", "timer cancel karo", "timer band karo",
                     "timer hatao", "timer rok do"],
    "weather": ["weather", "mausam", "what is the weather", "how is the weather", "weather today", "what is the weather today",
                "will it rain today", "mausam kaisa hai", "aaj mausam kaisa hai", "aaj ka mausam", "weather batao",
                "mausam batao", "kya aaj baarish hogi"],
    "news": ["news", "show me the news", "todays news", "what is the news", "aaj ki news", "news dikhao",
             "news sunao", "aaj ki khabar", "khabrein dikhao", "taaza khabar"],
    "about me": ["what do you know about me", "what do you remember about me", "tell me what you know about me",
                 "what have i told you about me", "what all do you know about me", "what did i tell you about me",
                 "what did i tell you about myself", "what do you know about myself", "tell me about myself",
                 "mere baare mein kya jaante ho", "mere baare mein kya pata hai", "tum mere baare mein kya jaante ho",
                 "aap mere baare mein kya jaante ho", "mere baare mein kya yaad hai", "mere baare mein batao"],
    "my name": ["what is my name", "who am i", "do you know my name", "mera naam kya hai", "main kaun hoon",
                "mera naam batao", "kya tumhe mera naam pata hai"],
    "repeat": ["again", "once more", "one more", "one more time", "do it again", "say that again", "repeat",
               "say it again", "say again", "tell me again", "tell me that again", "dobara bolo", "phir se batao",
               "ek aur", "ek aur sunao", "phir se", "dobara", "ek baar aur", "phir se bolo",
               "do it", "do that again", "do this again", "do it once more", "do it one more time", "repeat that",
               "repeat it", "repeat the task", "do the whole task again", "do the whole thing again",
               "do the task again", "do the same again", "do the same thing again", "same again", "same thing again",
               "wahi dobara karo", "wahi phir se karo", "phir se karo", "dobara karo",
               "ek baar aur karo", "sab dobara karo", "poora kaam dobara karo"],
    "volume": ["what is the volume", "what is the volume level", "what is the volume right now", "how loud is it",
               "tell me the volume", "current volume", "volume kitna hai", "volume kitni hai", "aavaaz kitni hai",
               "volume kitne par hai", "volume batao"],
    "open notes": ["open my notes file", "open the notes file", "open notes file", "show me the notes file",
                   "open jarvis notes", "notes wali file kholo", "notes ki file kholo", "open your notes", "open my notes"],
    "stop": ["stop", "stop it", "enough", "bas", "bas karo", "band karo", "chup", "chup ho jao", "be quiet"],
    "help": ["what can you do", "help", "help me", "what are your commands", "tum kya kar sakte ho",
             "tum kya kya kar sakte ho", "aap kya kar sakte ho", "aap kya kya kar sakte hain", "kya kya kar sakte ho"],
    "bye": ["goodbye", "bye", "bye bye", "see you", "see you later", "exit", "quit", "band ho jao",
            "alvida", "tata", "phir milenge", "chalo bye"],
    # Jarvis stops (or starts again) listening for "Hey Jarvis". The hotkey always works.
    "ears off": ["go to sleep", "jarvis go to sleep", "you can go to sleep", "you can sleep now", "sleep now jarvis",
                 "stop listening", "stop listening to me", "don't listen to me", "do not listen", "take a rest",
                 "so jao", "ab so jao", "jarvis so jao", "tum so jao", "sun na band karo", "mat suno", "aaram karo"],
    "ears on": ["wake up", "jarvis wake up", "wake up jarvis", "start listening", "start listening again",
                "listen again", "listen to me again", "jaag jao", "utho", "uth jao", "jarvis utho", "phir se suno",
                "sunna shuru karo"],
    "dark mode": ["dark mode", "turn on dark mode", "dark mode on", "switch to dark mode", "enable dark mode",
                  "dark mode chalu karo", "dark mode kar do", "dark mode laga do", "dark theme", "dark theme laga do"],
    "light mode": ["light mode", "turn on light mode", "light mode on", "switch to light mode", "turn off dark mode",
                   "dark mode off", "dark mode band karo", "dark mode hatao", "light mode kar do",
                   "light mode chalu karo", "light theme"],
    "storage": ["how much storage is left", "how much space is left", "how much disk space is left", "disk space",
                "how much storage do i have", "kitni storage bachi hai", "kitna space bacha hai", "storage kitni hai",
                "kitni jagah bachi hai", "storage batao", "laptop mein kitni jagah hai", "laptop kitna bhara hai",
                "laptop kitna bhara hua hai", "mera laptop kitna bhara hua hai", "storage kitni bhari hai",
                "how full is my laptop", "is my laptop full", "check the storage", "check storage", "check my storage",
                "check the disk space", "storage check karo"],
    "read notes": ["read my notes", "read my note", "read the notes", "what are my notes", "show my notes",
                   "show me my notes", "what did i note", "open my notes", "mere notes padho", "mere notes sunao",
                   "mere notes dikhao", "notes padho", "notes dikhao", "notes sunao", "maine kya note kiya tha",
                   "mere notes batao"],
    "clear drawing": ["clear the drawing", "clear the page", "clear the canvas", "clean the page", "erase everything",
                      "erase the drawing", "clear paint", "page saaf karo", "drawing saaf karo", "drawing mita do",
                      "sab mita do", "page saaf kar do", "drawing hatao", "paint saaf karo"],
    "can draw": ["what can you draw", "what all can you draw", "which pictures can you draw", "what do you draw",
                 "tum kya kya bana sakte ho", "tum kya draw kar sakte ho", "kya kya draw kar sakte ho",
                 "aap kya draw kar sakte hain", "tum kya bana sakte ho"],
    "read this": ["read this", "read it", "read this for me", "read the selected text", "read it aloud",
                  "read this aloud", "read this out", "ye padho", "isko padho", "ise padho", "ye padh kar sunao",
                  "padh kar sunao", "isko padh kar sunao", "ye padhkar sunao"],
    "read clipboard": ["read the clipboard", "what did i copy", "what is in the clipboard", "clipboard padho",
                       "maine kya copy kiya", "maine kya copy kiya tha"],
    "empty bin": ["empty the recycle bin", "empty recycle bin", "clear the recycle bin", "empty the dustbin",
                  "recycle bin khali karo", "recycle bin saaf karo", "dustbin khali karo", "recycle bin khali kar do"],
    # Jarvis never does this one. It is here so that it is not mistaken for "select everything".
    "delete all": ["delete everything", "delete all", "delete all my files", "delete all the files", "delete all files",
                   "delete all my folders", "remove everything", "sab kuch delete kar do", "sab delete kar do",
                   "sab kuch delete karo", "sab delete karo", "saari files delete kar do", "sab kuch uda do",
                   "sab files delete kar do", "sab kuch hata do"],
}

# Keyboard shortcuts: the name of the shortcut (see fingers.SHORTCUTS) and the ways to ask for it.
KEYS = {
    "copy": ["copy", "copy this", "copy it", "copy that", "copy karo", "copy kar do", "isko copy karo", "ise copy karo"],
    "paste": ["paste", "paste it", "paste here", "paste that", "paste karo", "paste kar do", "yahan paste karo"],
    "cut": ["cut this", "cut it", "cut karo", "cut kar do", "isko cut karo"],
    "undo": ["undo", "undo that", "undo it", "undo karo", "undo kar do", "wapas karo", "wapas kar do",
             "pehle jaisa kar do", "undo the last thing", "undo the last change", "undo what i did"],
    "redo": ["redo", "redo that", "redo karo", "redo kar do"],
    "select all": ["select all", "select everything", "select all the text", "sab select karo", "sab select kar do",
                   "sab kuch select karo", "saara select karo", "pura select karo"],
    "save": ["save", "save it", "save this", "save the file", "save this file", "save karo", "save kar do",
             "isko save karo", "file save karo", "file save kar do", "ise save kar do"],
    "print": ["print this", "print it", "print this page", "print karo", "print kar do", "isko print karo",
              "print nikalo"],
    "new tab": ["new tab", "open a new tab", "open new tab", "naya tab kholo", "naya tab", "ek naya tab kholo",
                "new tab kholo", "add a new tab", "add new tab", "add a tab", "add one more tab", "open another tab",
                "one more tab", "ek aur tab kholo", "naya tab add karo", "new tab add karo", "tab add karo",
                "make a new tab", "create a new tab"],
    "close tab": ["close tab", "close this tab", "close the tab", "tab band karo", "ye tab band karo",
                  "tab band kar do", "is tab ko band karo", "remove this tab", "remove that tab", "remove the tab",
                  "delete this tab", "delete that tab", "close that tab", "close the current tab", "tab hatao",
                  "ye tab hatao", "is tab ko hatao", "tab remove karo", "ye tab remove karo"],
    "next tab": ["next tab", "go to the next tab", "agla tab", "agle tab par jao", "doosra tab"],
    "previous tab": ["previous tab", "go to the previous tab", "pichla tab", "pichle tab par jao"],
    "reopen tab": ["reopen tab", "reopen the closed tab", "open the closed tab again", "band tab wapas kholo",
                   "tab wapas kholo"],
    "refresh": ["refresh", "refresh the page", "reload", "reload the page", "refresh karo", "refresh kar do",
                "page refresh karo", "reload karo"],
    "go back": ["go back", "back", "previous page", "peeche jao", "wapas jao", "back jao", "pichla page"],
    "go forward": ["go forward", "forward", "next page", "aage jao", "agla page"],
    "enter": ["press enter", "enter", "hit enter", "enter dabao", "enter karo", "enter press karo", "new line",
              "next line", "nayi line", "agli line", "go to the next line"],
    "escape": ["press escape", "escape", "escape dabao"],
    "backspace": ["press backspace", "backspace", "backspace dabao", "delete the last letter", "ek letter mitao"],
    "scroll down": ["scroll down", "go down", "page down", "scroll down a little", "neeche jao", "niche jao",
                    "neeche scroll karo", "niche scroll karo", "neeche karo", "scroll karo"],
    "scroll up": ["scroll up", "go up", "page up", "upar jao", "upar scroll karo", "oopar jao", "upar karo"],
    "top": ["go to the top", "scroll to the top", "top of the page", "sabse upar jao", "bilkul upar jao",
            "top par jao"],
    "bottom": ["go to the bottom", "scroll to the bottom", "bottom of the page", "end of the page",
               "sabse neeche jao", "bilkul neeche jao", "sabse niche jao"],
    "zoom in": ["zoom in", "zoom karo", "bada karo", "zoom in karo", "make it bigger", "isko bada karo",
                "bada kar do", "increase the font size", "make the text bigger", "increase the text size",
                "bigger text", "font bada karo", "text bada karo"],
    "zoom out": ["zoom out", "chhota karo", "zoom out karo", "make it smaller", "isko chhota karo", "chhota kar do",
                 "decrease the font size", "make the text smaller", "decrease the text size", "smaller text",
                 "font chhota karo", "text chhota karo"],
    "reset zoom": ["reset zoom", "reset the zoom", "normal zoom", "zoom reset karo", "actual size", "zoom normal karo",
                   "back to normal size"],
    # (step 3) the browser
    "history": ["show my history", "open history", "show history", "show the history", "open my history",
                "open chrome history", "show chrome history", "browsing history", "history kholo", "history dikhao"],
    "downloads page": ["chrome downloads", "open chrome downloads", "show my chrome downloads", "browser downloads",
                       "open the browser downloads", "chrome downloads kholo"],
    "bookmarks": ["open my bookmarks", "show my bookmarks", "show bookmarks", "open bookmarks", "bookmarks kholo",
                  "bookmarks dikhao"],
    "bookmark": ["bookmark this page", "bookmark this", "bookmark it", "add a bookmark", "add this to bookmarks",
                 "save this page as a bookmark", "bookmark karo", "isko bookmark karo", "ye page bookmark karo"],
    "incognito": ["open an incognito window", "open incognito", "open incognito mode", "incognito mode",
                  "go incognito", "open a private window", "incognito tab kholo", "incognito window kholo",
                  "open an incognito tab", "incognito kholo", "private window kholo"],
    "clear browsing data": ["clear browsing history", "clear browsing data", "clear my browsing history",
                            "delete browsing history", "clear chrome history", "clear the browser history",
                            "browsing history delete karo", "browsing history clear karo", "chrome history delete karo"],
    "duplicate tab": ["duplicate this tab", "duplicate the tab", "duplicate tab", "copy this tab", "tab duplicate karo",
                      "is tab ki copy banao"],
    "new window": ["open a new window", "new window", "naya window kholo", "nayi window kholo", "ek nayi window kholo",
                   "open a new chrome window"],
    # Windows itself
    "start menu": ["open the start menu", "open start menu", "start menu", "show the start menu", "start menu kholo",
                   "press the windows key", "press windows key", "windows key", "windows button dabao"],
    "windows search": ["open windows search", "open the search box", "windows search", "search box kholo",
                       "open the search bar", "search bar kholo"],
    "notifications": ["open notifications", "show notifications", "show my notifications", "open the notifications",
                      "notifications kholo", "notifications dikhao", "open notification center"],
    "quick settings": ["open quick settings", "show quick settings", "quick settings kholo", "open action center",
                       "open the quick settings"],
    "emoji": ["open the emoji panel", "open emojis", "emoji panel", "show emojis", "emoji kholo", "emoji panel kholo",
              "open emoji keyboard"],
    "clipboard history": ["open clipboard history", "show clipboard history", "clipboard history", "clipboard kholo",
                          "show what i copied", "clipboard history kholo"],
    "task view": ["open task view", "task view", "show all windows", "show all my windows", "saari windows dikhao"],
    "run box": ["open run", "open the run box", "run box", "open the run dialog", "run box kholo"],
    # a YouTube video
    "video forward": ["skip 10 seconds", "skip ten seconds", "forward 10 seconds", "go forward 10 seconds",
                      "skip ahead", "skip forward", "10 second aage karo", "video aage karo", "thoda aage karo",
                      "fast forward"],
    "video back": ["go back 10 seconds", "rewind", "rewind 10 seconds", "back 10 seconds", "10 second peeche karo",
                   "video peeche karo", "thoda peeche karo", "rewind the video"],
    "captions": ["turn on captions", "turn on subtitles", "subtitles on", "captions on", "turn off captions",
                 "turn off subtitles", "show subtitles", "hide subtitles", "subtitles on karo", "subtitles band karo",
                 "captions on karo", "captions band karo"],
    "video full screen": ["make the video full screen", "video full screen karo", "full screen the video",
                          "video ko full screen karo", "make the video bigger", "video ko bada karo",
                          "exit full screen video"],
    # text
    "select line": ["select this line", "select the line", "select the whole line", "ye line select karo",
                    "line select karo"],
    "delete line": ["delete this line", "delete the line", "delete the whole line", "ye line mitao", "line delete karo",
                    "ye line hatao", "remove this line"],
    "delete word": ["delete this word", "delete the last word", "delete the word", "remove the last word",
                    "last word mitao", "ek word mitao", "pichla word mitao"],
    "start of line": ["go to the start of the line", "go to the beginning of the line", "start of the line",
                      "line ke shuru mein jao"],
    "end of line": ["go to the end of the line", "end of the line", "line ke end mein jao", "line ke aakhir mein jao"],
    "full screen": ["full screen", "fullscreen", "go full screen", "make it full screen", "full screen karo",
                    "full screen kar do", "exit full screen", "full screen hatao"],
    "snap left": ["snap left", "move this window to the left", "window left mein karo", "isko left mein lagao",
                  "left side mein karo"],
    "snap right": ["snap right", "move this window to the right", "window right mein karo", "isko right mein lagao",
                   "right side mein karo"],
    "bold": ["make it bold", "bold karo", "bold kar do"],
}

# Things to do with the window you were using.
WINDOWS = {
    "minimize": ["minimize", "minimize this", "minimize this window", "minimize the window", "minimize it",
                 "isko minimize karo", "minimize karo", "minimize kar do", "window chhoti karo",
                 "ye window neeche karo", "isko neeche kar do", "window hatao"],
    "maximize": ["maximize", "maximize this", "maximize this window", "maximize the window", "maximize it",
                 "make this window big", "isko maximize karo", "maximize karo", "maximize kar do", "window badi karo",
                 "window poori karo", "poori screen par karo", "make it as big as possible", "make it as big as it can be",
                 "make that window as big as it can be", "make this window as big as possible",
                 "make the window as big as possible"],
    "restore": ["bring it back", "bring the window back", "restore the window", "window wapas lao", "isko wapas lao",
                "open it again", "open that again", "open this again", "open it back", "open again", "show it again",
                "bring that back", "bring it back again", "restore it", "unminimize it", "isko wapas kholo",
                "ise wapas kholo", "usko wapas kholo", "wapas kholo", "dobara kholo", "isko dobara kholo", "phir se kholo",
                "usko wapas lao", "wapas lao"],
    "close": ["close this", "close this window", "close the window", "close it", "close this app", "ye band karo",
              "isko band karo", "ise band karo", "ye window band karo", "window band karo", "window band kar do",
              "is window ko band karo", "ye app band karo", "isko band kar do"],
    "switch": ["switch window", "switch the window", "switch windows", "change window", "next window",
               "go to the other window", "other window", "window badlo", "doosri window", "doosri window par jao",
               "agli window", "window change karo", "alt tab"],
}

# One long list of (example sentence, what to do, with what). The small-talk examples come from talk.py.
_EXAMPLES = [(sentence, do, None) for do, sentences in SENTENCES.items() for sentence in sentences]
_EXAMPLES += [(sentence, "talk", topic) for topic, lines in TALK.items() for sentence in lines["say"]]
_EXAMPLES += [(sentence, "keys", name) for name, sentences in KEYS.items() for sentence in sentences]
_EXAMPLES += [(sentence, "window", name) for name, sentences in WINDOWS.items() for sentence in sentences]

# Questions about the laptop's hardware (senses.py answers them). Most of them are found by their key words,
# further down in _sense(). Here are only the sentences that would otherwise be mistaken for something else.
SENSES = {
    "status": ["how is my laptop", "how is my laptop doing", "how is the laptop", "how is my computer",
               "give me a full report", "full report", "give me a report", "give me the report", "system report",
               "status report", "full system report", "mera laptop kaisa hai", "poori report do", "report do"],
}
_EXAMPLES += [(sentence, "sense", name) for name, sentences in SENSES.items() for sentence in sentences]

# ---------------------------------------------------------------- 2. patterns
# (...) is the free part of the sentence.
_PLAY = ("(?:chalao|chala do|chala|chalo|chaloo|chalu karo|chalu kar do|bajao|baja do|baja|sunao|suna do|suna|"
         "lagao|laga do|laga|play karo|play kar do|dikhao|dikha do|dikha)")
_YOUTUBE = "(?:youtube|you tube|yt)"
_ON = "(?:par|pe|per|pay|mein|me|se)"
_SEARCH = "(?:search karo|search kar do|dhundo|dhoondo|dhundho|khojo)"

YOUTUBE_WAYS = [                                           # these name YouTube, so they are certain
    rf"^{_YOUTUBE} {_ON} (.+?) (?:{_PLAY}|{_SEARCH})$",     # YouTube par ... chalao
    rf"^(.+?) {_YOUTUBE} {_ON} (?:{_PLAY}|{_SEARCH})$",     # ... YouTube par chalao
    rf"^(?:play|search for|search|look for|find|put on|show me|show|open) (.+?) (?:on|in|from) {_YOUTUBE}(?: music)?$",
    rf"^(?:search|check|look on|look in) {_YOUTUBE} for (.+)$",     # search YouTube for ...
    rf"^{_YOUTUBE} {_ON} (.+)$",                            # YouTube par ...
]
# "Search the newest Carpetman video on YouTube and put it on": finding AND playing is one wish: play it.
_PLAY_IT = ("(?:play (?:it|that|them|this)|put (?:it|that|them|this) on|start (?:it|that)|run (?:it|that)|"
            "(?:use |usko |isko |usse |ise |woh |wo |vo )?(?:chalao|chala do|chala dena|bajao|baja do|laga do|lagao))")
_FIND_AND_PLAY = re.compile(rf"^(?:search for|search|find|look for|look up) (.+?)(?: (?:on|in|from) {_YOUTUBE})?(?: music)? "
                            rf"(?:and then|and|aur|then|phir) {_PLAY_IT}(?: (?:on|in|from) {_YOUTUBE})?$")
_FIND_AND_PLAY_2 = re.compile(rf"^(.+?) (?:dhundo|dhoondo|dhundho|khojo|search karo|search kar|search) "      # kesariya dhundo aur chala do
                              rf"(?:aur|and|phir|then) {_PLAY_IT}$")
_FIND_AND_OPEN = re.compile(r"^(?:search for|search|find|look for) (?:my |the )?(.+?) (?:and then|and|aur|then|phir) "
                            r"(?:open|show|run) (?:it|that|them|this)((?: (?:in|with|using) .+)?)$")                  # find my homework folder and open it (in Chrome)
# "carpet man ka naya gaana search karke chalao": the searching words are not part of the song's name.
_BY_SEARCHING = re.compile(r" (?:search|dhundh|dhund|dhoondh|dhoond|khoj) ?(?:karke|kar ke|kar|ke)$")
PLAY_WAYS = [                                              # these don't name YouTube, but mean "play"
    r"^(?:play|put on) (.+)$",                             # play ...
    r"^i want to (?:listen to|hear|watch|see) (.+)$",      # I want to listen to ...
    r"^mujhe (.+?) (?:sunna|sunni|sunne|dekhna|dekhni|dekhne) (?:hai|hain)$",   # mujhe ... sunna hai
    rf"^(.+?) {_PLAY}$",                                   # ... chalao
]
SEARCH_WAYS = [
    rf"^(?:google|internet|net) {_ON} (.+?)(?: {_SEARCH}| dekho)?$",       # Google par ... search karo
    rf"^(.+?) (?:{_SEARCH}|google karo|google kar do)$",                   # ... google karo
    r"^(?:search for|search google for|google search|search|google|look up|find) (.+)$",    # search ...
]
YT_SEARCH_WAYS = [
    r"^(?:search for|search|find|look up|look for) (.+?) (?:on|in|at) (?:youtube|you tube|yt)$",
    r"^(?:search|find)(?: on| in)? (?:youtube|you tube|yt) for (.+)$",
    r"^(?:youtube|you tube|yt) (?:par|pe|per|mein|me|on) (.+?) (?:search|dhundo|dhoondo|khojo)(?: karo| kar do| kar)?$",
    r"^(.+?) (?:youtube|you tube|yt) (?:par|pe|per|mein|me) (?:search|dhundo|dhoondo|khojo)(?: karo| kar do| kar)?$",
]
NAME_WAYS = [r"^(?:my name is|call me|you can call me) (.+)$",
             r"^(?:mera naam|mera name) (.+?)(?: hai)?$",
             r"^mujhe (.+?) (?:bulao|bulana|kaho|kehna)$"]

# "... chalao" with one of these words is not a song request ("timer lagao", "fan chalao").
_NOT_SONGS = set("timer alarm volume aavaaz awaaz brightness screenshot battery laptop computer screen light "
                 "fan ac tv bulb pankha batti wallpaper mode theme folder file tab window page note notes".split())
# "kahani sunao" means "TELL me a story", not "play it". (The AI brain tells it.)
_TELL = re.compile(r" (?:sunao|suna do|suna)$")
_TO_TELL = set("kahani kahaani story joke jokes chutkula kavita poem shayari baat fact paheli riddle".split())
# "mujhe calculator chahiye", "I need a calculator"
WANT_WAYS = [r"^(?:mujhe |mujhko )?(.+?) (?:chahiye|chaiye|chahie)$", r"^i (?:want|need) (?:the |a |an |my )?(.+)$"]

# Words that say nothing about WHICH song: "koi achha sa gaana" just means "any song".
_ANY_SONG = set("a an the some any random koi bhi kuch ek achha accha acha sa si song songs gaana gaane gana gane "
                "music mujhe please good nice badhiya".split())
_MUSIC = set("song songs gaana gaane gana gane music video videos".split())
# "the latest song of Arijit Singh": then Jarvis looks for that singer's NEWEST video, not the most famous one.
_NEWEST = "latest|newest|most recent|recent|brand new|new|naya|nayi|naye|sabse naya|sabse nayi|sabse latest"
_SONGS = "songs?|videos?|tracks?|music videos?|gaana|gaane|gana|gane|release|album"
LATEST_WAYS = [
    rf"^(?:the |ek )?(?:{_NEWEST}) (?:{_SONGS}) (?:of|by|from) (?:the )?(.+)$",        # the latest song of Carpetman
    rf"^(?:the )?(.+?) (?:ka|ke|ki) (?:{_NEWEST}) (?:wala |wali )?(?:{_SONGS})$",      # Arijit Singh ka naya gaana
    rf"^(?:the )?(.+?) (?:{_NEWEST}) (?:{_SONGS})$",                                   # Carpetman latest song
    rf"^(?:the )?(?:{_NEWEST}) (.+?) (?:{_SONGS})$",                                   # latest Arijit Singh song
]

# ---------------------------------------------------------------- 2b. patterns with a free part of your own
# Notes, writing, files and folders, typing, drawing and clicking. In these the
# free part can be anything: a name you choose, or a whole sentence to write down.

_PLACE = "(desktop|documents?|downloads?|pictures?|photos|music|videos?)"
_PLACES = {"desktop": "desktop", "document": "documents", "documents": "documents", "download": "downloads",
           "downloads": "downloads", "picture": "pictures", "pictures": "pictures", "photos": "pictures",
           "music": "music", "video": "videos", "videos": "videos"}

NOTE_WAYS = [
    r"^(?:take|make|write|add|save|write down) (?:a |one |this )?(?:quick )?note(?: down)?(?: that| saying| of| about)? (.+)$",
    r"^(?:ek |ye |yeh )?note (?:likho|likh lo|likh do|kar lo|karo|kar do|bana lo|banao|lo|le lo)(?: ki| ke)? (.+)$",
    r"^note (?!(?:pad|pen|pet)\b)(?:down |that |this |it )*(.+)$",     # (not "note pad kholo": that is Notepad)
    r"^(?:remember|yaad rakho|yaad rakhna|yaad rakh|yaad rakhiye) (?:that |this |ki |ke |ye |yeh )*(.+)$",
    r"^(.+?) (?:note kar lo|note karo|note kar do|note kar|ye note kar lo|note likh lo|yaad rakhna|yaad rakho|yaad rakh lo)$",
]
# "take a note" without saying what: Jarvis asks you for it.
_NOTE_ALONE = (r"^(?:(?:take|make|write|add) (?:a |one )?(?:quick )?note|note down|"
               r"(?:ek )?note (?:likho|likh lo|kar lo|karo|bana lo|lo|le lo))$")

# Things the AI brain can write for you.
_WRITINGS = ("essay|nibandh|paragraph|para|poem|kavita|story|kahani|kahaani|letter|patr|chitthi|speech|bhashan|"
             "application|article|lekh|summary|lines?|sentences?|points?|slogans?|dialogue|script|program|code|report|"
             "email|mail|message|notice|invitation|caption|shayari|rhyme|song|blog|joke|jokes|riddles?|"
             "questions?|sawal|sawaal|prashn|answer|reply|comment|review|prompt|bio|description|introduction|intro|"
             "headline|title|tweet|post|status|wish|quote|thought|list|recipe|plan")
_HINDI_WRITINGS = set("nibandh kavita kahani kahaani patr chitthi bhashan lekh shayari".split())
WRITE_WAYS = [
    # write an essay on my school / write me a short poem about rain / write 10 lines on the cow
    rf"^(?:write|compose|draft|type|make|create|give me|prepare)(?: me| down| out| up)? "
    rf"(?:a |an |one |some |few |a few |two |three |four |five |ten |\d+ )(?:\w+ ){{0,2}}?(?:{_WRITINGS})\b.*$",
    # write essay on diwali  (no "a": then it needs "on", "about"...; "write second line" is plain typing)
    rf"^(?:write|compose|draft)(?: me| down| out| up)? (?:\w+ ){{0,2}}?(?:{_WRITINGS}) (?:on|about|for|to|of|regarding) .+$",
    # diwali par ek nibandh likho / mere dost ko ek letter likho
    rf"^.+ (?:{_WRITINGS}) (?:likho|likh do|likh kar do|likhkar do|likh|likhna hai|likh ke do|bana do|bana kar do|"
    rf"taiyar karo|likh dijiye)$",
    # write about tigers / tigers ke baare mein likho
    r"^(?:write|type)(?: something| a little| a bit| few words| some words)? about .+$",
    r"^.+ ke (?:baare|bare) (?:mein|me) (?:kuch |thoda |thoda sa )?(?:likho|likh do|likh kar do|type karo)$",
    # anything else that starts with "write a ..."
    r"^(?:write|compose|draft)(?: me| down| out)? (?:a|an|some|few|two|three|four|five|ten|\d+) .+$",
]

LOOK_WAYS = [
    rf"^(?:what is|whats|what are|show me what is|tell me what is|what do i have|what all is|which files are|"
    rf"what files are)(?: there| kept| stored| lying)* (?:in|on|inside) (?:my |the )?{_PLACE}(?: folder)?$",
    rf"^(?:mere |meri |mera |apne )?{_PLACE}(?: folder)? (?:par|pe|per|mein|me|ke andar) (?:kya|kaun|kitni|kitne)"
    rf"(?: (?:kya|hai|hain|rakha|pada|padha|files?|folders?|cheezein|cheez|kuch|si|sa|kaun|saman|sab))*$",
    rf"^(?:list|count|tell me) (?:the |my |all the |all )?(?:files|things|items|everything|folders)(?: i have)? "
    rf"(?:in|on) (?:my |the )?{_PLACE}(?: folder)?$",
]
RENAME_WAYS = [
    r"^rename (?:the |my |this )?(.+?) (?:to|as|into) (.+)$",
    r"^change the name of (?:the |my )?(.+?) (?:to|into|as) (.+)$",
    r"^(.+?) (?:ka|ki|ke) (?:naam|name) (?:badal kar |badalkar |badal ke |change karke |change kar ke )?(.+?) "
    r"(?:kar do|karo|rakh do|rakho|kar dena|rakh dena|kar|rakh)$",
    r"^(.+?) ko rename (?:karke |kar ke )?(.+?) (?:kar do|karo|kar)$",
]
MOVE_WAYS = [
    rf"^(?:move|shift|put|send|transfer) (?:the |my |this )?(.+?) (?:to|into|in|on) (?:the |my )?{_PLACE}(?: folder)?$",
    rf"^(.+?) (?:ko )?{_PLACE}(?: folder)? (?:mein|me|par|pe) (?:daal do|daalo|dalo|dal do|rakh do|rakho|move karo|"
    rf"move kar do|bhej do|le jao|shift karo|shift kar do)$",
]
DELETE_WAYS = [
    r"^(?:delete|remove|erase|trash)(?: the| my| this| that)? (.+)$",
    r"^(.+?) (?:ko )?(?:delete karo|delete kar do|delete kar|delete kardo|delete kar dena|remove karo|remove kar do)$",
    r"^(.+? (?:folder|file)) (?:ko )?(?:hata do|hatao|mita do|mitao|uda do|hata dena)$",
]
_MAKE = set("make create new banao bana banana naya nayi add bnao banado".split())
_NAMING = ("(?:called|named|call it|name it|with the name of|with the name|with name|by the name|whose name is|"
           "name is|name|jiska naam|naam)")
_NAME_FILLERS = set("make create a an new the folder file text ek naya nayi banao bana banana do de dena dijiye kar karo "
                    "please mujhe mere liye for me aur and directory hai ho one empty khali with called named name naam "
                    "ka ki jiska se wala wali of in on par pe mein".split())
_NOT_NAMES = set("the my this that mere meri mera is us wala wali wale named called folder file ko".split())
_VAGUE = set("this it that isko ise ye yeh usko is these selected".split())       # "delete this": press the Delete key
_ALL = set("all everything sab saari saare sabhi every sara saara".split())        # "delete everything": never

_KEY_NAMES = {"enter": "enter", "return": "enter", "escape": "escape", "esc": "escape", "tab": "tab", "space": "space",
              "spacebar": "space", "space bar": "space", "backspace": "backspace", "back space": "backspace",
              "delete": "delete", "del": "delete", "up": "up", "down": "down", "left": "left", "right": "right",
              "up arrow": "up", "down arrow": "down", "left arrow": "left", "right arrow": "right",
              "control c": "copy", "ctrl c": "copy", "control v": "paste", "ctrl v": "paste", "control x": "cut",
              "control z": "undo", "ctrl z": "undo", "control y": "redo", "control s": "save", "ctrl s": "save",
              "control a": "select all", "ctrl a": "select all", "control f": "find", "ctrl f": "find",
              "control p": "print", "control t": "new tab", "control w": "close tab", "control n": "new",
              "f5": "refresh", "f11": "full screen", "page down": "scroll down", "page up": "scroll up"}
PRESS_WAYS = [r"^(?:press|hit|push)(?: the)? (.+?)(?: key| button)?$",
              r"^(.+?)(?: key| button)? (?:dabao|daba do|press karo|press kar do)$"]
CLICK_WAYS = [r"^(?:click on|click|tap on|tap|press on)(?: the)? (.+?)(?: button| option| menu| tab| link| icon)?$",
              r"^(.+?)(?: button| option| menu| tab| link| icon)? (?:par|pe|per|ko) (?:click karo|click kar do|click kar|"
              r"click kardo|click karna|dabao|daba do|tap karo)$"]

DRAW_WAYS = [                                             # these name drawing, so they are certain
    r"^(?:draw|sketch|paint)(?: me| us)? (?:a |an |the |one |some )?(?:picture of |drawing of |sketch of )?"
    r"(?:a |an |the )?(.+?)(?: for me)?$",
    r"^(?:make|create|show me)(?: me)? (?:a |an |the )?(?:picture|drawing|sketch|painting) of (?:a |an |the )?(.+?)(?: for me)?$",
    r"^(?:ek |ik )?(.+?) (?:ka |ki |ke )?(?:chitra|drawing|picture|photo|tasveer|sketch|painting) "
    r"(?:banao|bana do|bana|banakar dikhao|draw karo|bana kar dikhao|karo|kar do|kar)$",
    r"^(?:ek |ik )?(.+?) (?:draw karo|draw kar do|draw kar|draw kardo|draw karke dikhao|paint karo)$",
]
MAYBE_DRAW_WAYS = [r"^(?:ek |ik )?(.+?) (?:banao|bana do|bana|banakar dikhao|bana kar dikhao)$",     # only for pictures
                   r"^(?:make|create)(?: me)? (?:a |an |the )?(.+)$",                                # Jarvis knows
                   r"^(?:kya )?(?:tum |aap )?(?:ek |ik )?(.+?) (?:bana|draw kar) (?:sakte ho|sakte hain|sakte hai|doge|"
                   r"denge)(?: .+)?$"]                                                    # kya ek ghar bana sakte ho
_ANY_PICTURE = set("something anything kuch bhi koi cheez picture drawing a".split())
# Words that only say WHERE the picture should go. (Jarvis picks the free place on the page himself.)
_NEAR = "bagal|paas|pass|saath|sath|upar|neeche|niche|beech|bich|beach|side|aage|peeche|piche|saamne|samne"


def _picture(text):
    """ "house ke bagal mein ek tree" -> "tree",  "a tree next to the house" -> "tree": the thing to draw."""
    text = re.sub(rf"^.*\bke (?:{_NEAR})(?: mein| me| par| pe)? ", "", text)
    text = re.sub(r" (?:next to|beside|near|above|below|under|behind|in front of|between|on top of|to the left of|"
                  r"to the right of|left of|right of|close to|along with|with) .+$", "", text)
    return re.sub(r"^(?:ek|ik|a|an|the|one) ", "", text).strip()

TYPE_WAYS = [r"^(?:please\s+)?type(?:\s+karo|\s+kar do|\s+out|\s+in|\s+down)?[\s,:]+(.+)$",
             r"^(.+?)[\s,]+(?:type karo|type kar do|type kar|type kardo|likho|likh do|likh dijiye)$",
             r"^(?:likho|likh do|ye likho|yeh likho|write down|write)[\s,:]+(.+)$"]
_TYPE_ALONE = r"^(?:type|type karo|type something|likho|kuch likho|kuch type karo|start typing|dictation)$"

_WEBSITE = re.compile(r"\b((?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|org|net|edu|io|ai|tv|app|dev|info))\b")
_JOINERS = re.compile(r"\s+(?:and then|and also|and after that|and|then|after that|aur phir|aur uske baad|uske baad|"
                      r"iske baad|phir|fir|aur)\s+", re.I)


def _place(said):
    """Find "on the desktop" or "downloads mein" in a sentence. Returns (place or None, the sentence without those words)."""
    found = (re.search(rf"\b(?:on|in|inside|into|to|from) (?:the |my )?{_PLACE}(?: folder)?\b", said)
             or re.search(rf"\b(?:mere |meri |apne )?{_PLACE}(?: folder)? (?:par|pe|per|mein|me|ke andar|se)\b", said))
    if not found:
        return None, said
    return _PLACES[found.group(1)], " ".join((said[:found.start()] + " " + said[found.end():]).split())


def _new_name(rest):
    """Pick the name out of "make a folder called maths notes" or "maths notes naam ka folder banao"."""
    after = re.search(rf"\b{_NAMING} (.+)$", rest)
    if after and not re.match(r"(?:ka|ki|ke|se|wala|wali)\b", after.group(1)):
        name = re.sub(r" (?:ho|hai|rakho|rakhna|rakh do|rakh dena|hona chahiye|rakhiye|do|dena|banao|bana do)$", "",
                      after.group(1))
        return re.sub(r"^(?:is|hai|ho|rakho|of|as) ", "", name).strip()
    before = re.search(r"^(.*?) (?:naam|name) (?:ka|ki|ke|se|wala|wali)\b", rest)
    if before:                                   # "ek naya homework naam ka folder": tidy only the front
        words = before.group(1).split()
        while words and words[0] in _NAME_FILLERS:
            words.pop(0)
        return " ".join(words)
    return " ".join(word for word in rest.split() if word not in _NAME_FILLERS)


def name_from(answer):
    """You were asked "What should I call it?". Pick the name out of "call it maths notes" or just "maths notes"."""
    return _new_name(_tidy(answer))


def _bare(name):
    """ "the homework folder" -> ("homework", "folder"): the name alone, and whether you said folder or file."""
    words = name.split()
    kind = "folder" if "folder" in words else "file" if "file" in words else None
    while words and words[0] in _NOT_NAMES:
        words.pop(0)
    while words and words[-1] in _NOT_NAMES:
        words.pop()
    return " ".join(words), kind


_IN_IT = ("(?:it|this|that|here|there|this window|that window|this page|that page|the box|the chat|the chat box|"
          "the text box|this box|that box|this app|that app|the same window)")
_THERE = ("(?:yahan|yahin|yahaan|isme|ismein|is mein|usme|usmein|us mein|wahan|wahaan|vahaan|vahan|wahin|idhar|udhar)"
          "(?: par| pe| jaakar| jakar| ja kar)?")
_NOT_NOTEPAD = re.compile(r"[\s,]*(?:na ki|na ke|naki|not in|not on|instead of|and not in|rather than)(?: in)? (?:the )?"
                          r"(?:notepad|note pad)(?: mein| me)?")


def _target(said):
    """WHERE the writing should go: "write a question IN IT", "... in ChatGPT", "wahan jaakar ... likho".

    Returns (the target, the sentence without those words). The target is "here" (the window in front), an app's
    name, or None (then Jarvis writes in Notepad, as always).
    """
    said = _NOT_NOTEPAD.sub("", said).strip()                # "... na ki notepad mein": not in Notepad
    match = re.search(rf" (?:in|into|inside|at) {_IN_IT}$| (?:here|there|over here|over there)$", said)
    if match:
        return "here", said[:match.start()]
    match = re.search(rf"(?:^| ){_THERE}(?= |$)", said)
    if match:
        return "here", " ".join((said[:match.start()] + " " + said[match.end():]).split())
    match = re.search(r" (?:in|into|inside) (?:the |that |this |my )?([a-z0-9]+(?: [a-z0-9]+)?)(?: app| window| page| website| site)?$",
                      said)
    found = apps.find(match.group(1)) if match and match.group(1) not in ("hindi", "english", "hinglish") else None
    if found and found[0] != "Notepad":
        return found[0], said[:match.start()]
    return None, said


def _writing(said, has):
    """Is it a request to WRITE something (an essay, a poem, a letter)? Returns (the request, language, where) or None."""
    if has & {"folder", "file"}:
        return None
    target, said = _target(said)
    said = re.sub(r"^(?:notepad|note pad|word) (?:mein|me|par|pe) ", "", said)
    said = re.sub(r" (?:in|on|into) (?:the )?(?:notepad|note pad)$", "", said)
    said = re.sub(r" (?:notepad|note pad) (?:mein|me|par|pe)(?= |$)", "", said)
    if not any(re.match(way, said) for way in WRITE_WAYS):
        return None
    hindi = (re.search(r"\b(?:in hindi|hindi mein|hindi me)\b", said) or has & _HINDI_WRITINGS) \
        and not re.search(r"\b(?:in english|english mein|english me)\b", said)
    return said, "hi" if hindi else "en", target


def _doing(guess, said, words):
    """Step 2b for one guess. Returns (do, what, extra) or None."""
    has = set(words)

    # ---- notes:  "note likho ki kal maths ka test hai", "remember that ..."
    if re.match(_NOTE_ALONE, said):
        return "note", None, None
    for way in NOTE_WAYS:
        match = re.match(way, said)
        if match:
            return "note", match.group(1), None
    # "make one, uh, make notes on the ...": said in a muddle, but a note is clearly wanted. Jarvis asks what to write.
    match = re.search(r"\b(?:make|take) (?:a |one |the )?notes?\b(?: (?:of|on|that|about|ki))?(.*)$", said)
    if match and len(words) <= 9 and not has & {"where", "kahan", "delete", "remove", "read", "open", "show"}:
        text = match.group(1).strip()
        return "note", text if len(text.split()) >= 3 else None, None

    # ---- writing by the AI brain:  "write an essay on my school", "diwali par ek nibandh likho"
    writing = _writing(said, has)
    if writing:
        return "compose", writing, None

    # ---- files and folders
    for way in LOOK_WAYS:                                 # "what is in my downloads", "desktop par kya hai"
        match = re.match(way, said)
        if match:
            return "look in", _PLACES[match.group(1)], None
    for way in RENAME_WAYS:                               # "rename the folder homework to maths"
        match = re.match(way, said)
        if match:
            (old, kind), (new, _) = _bare(match.group(1)), _bare(match.group(2))
            if old and new:
                return "rename", (old, new, kind), None
    for way in MOVE_WAYS:                                 # "move homework to documents"
        match = re.match(way, said)
        if match:
            name, kind = _bare(match.group(1))
            if name and name not in _VAGUE:
                return "move", (name, kind, _PLACES[match.group(2)]), None
    place, rest = _place(said)
    for way in DELETE_WAYS:                               # "delete the folder homework" (Jarvis asks first)
        match = re.match(way, rest)
        if match:
            name, kind = _bare(match.group(1))
            if _ALL & set(name.split()):
                return "delete all", None, None
            if not name or name in _VAGUE:
                return "keys", "delete", None             # "delete this": the Delete key
            if name not in ("timer", "alarm", "reminder"):
                return "delete", (name, kind, place), None
    thing = "folder" if has & {"folder", "directory"} else "file" if "file" in has else None
    if thing and _MAKE & has and not has & (_OPEN | {"delete", "remove", "rename", "move", "close", "search", "find"}):
        return "make " + thing, (_new_name(rest) or None, place or "desktop"), None

    # ---- a website by its address:  "open cricbuzz.com", "cricbuzz dot com kholo"
    site = _WEBSITE.search(re.sub(r"\s+dot\s+", ".", guess.lower()))
    if site and (has & _OPEN or re.match(r"(?:go to|visit|launch) ", said)
                 or (len(words) <= 4 and not has & {"type", "write", "likho", "likh", "likhna"})):
        return "website", site.group(1), None

    # ---- keys and clicks:  "press enter", "click on File", "Save par click karo"
    for way in PRESS_WAYS:
        match = re.match(way, said)
        if match and match.group(1) in _KEY_NAMES:
            return "keys", _KEY_NAMES[match.group(1)], None
    if re.match(r"^(?:left )?click(?: karo| kar do| here| it)?$|^yahan click karo$", said):
        return "click", None, None
    if re.match(r"^double click(?: karo| kar do)?$", said):
        return "double click", None, None
    for way in CLICK_WAYS + PRESS_WAYS:
        match = re.match(way, said)
        if match and len(match.group(1).split()) <= 5:
            return "click", match.group(1), None

    # ---- drawing:  "draw a house", "paint mein ek ghar banao"   (but "paint ko bada karo" is about Paint's window)
    if not has & (_OPEN | _CLOSE) and not re.match(r"(?:ms )?paint (?:ko|wali|wala|window|app)\b", said):
        about = re.sub(r"^(?:ms )?paint (?:mein|me|par|pe|per) ", "", said)
        about = re.sub(r" (?:in|on|inside|using|with) (?:the )?(?:ms )?paint$", "", about)
        about = re.sub(r" (?:ms )?paint (?:mein|me|par|pe|per)(?= )", "", about)
        if about in ("draw", "draw karo", "kuch draw karo", "kuch banao", "kuch bana do", "kuch bana kar dikhao"):
            return "draw", "anything", None
        for way in DRAW_WAYS:
            match = re.match(way, about)
            if match:
                thing = _picture(match.group(1))
                if all(word in _ANY_PICTURE for word in thing.split()):
                    return "draw", "anything", None
                return ("draw", draw.find(thing), None) if draw.find(thing) else ("cant draw", thing, None)
        for way in MAYBE_DRAW_WAYS:
            match = re.match(way, about)
            if match and len(_picture(match.group(1)).split()) <= 3 and draw.find(_picture(match.group(1))):
                return "draw", draw.find(_picture(match.group(1))), None

    # ---- typing:  "type hello world", "hello world likho"  (the words are kept exactly as you said them)
    if re.match(_TYPE_ALONE, said):
        return "type", None, None
    # "write it in ChatGPT", "write in that ChatGPT", "paste that there": the text Jarvis wrote last, once more, over there
    target, rest = _target(said)
    notepad = None if target else re.search(r" (?:in|into|inside) (?:the |a |my |new )?(?:notepad|note pad)$", said)
    if notepad and not re.search(r"\b(?:it|that|this|same|wahi|usko|isko|again|too|also|bhi)\b", said[:notepad.start()]):
        notepad = None                           # ("write in Notepad" alone: you want to type there yourself)
    if (target or notepad) and re.fullmatch(r"(?:write|type|put|paste|likho|likh do|likh|daal do|daalo)(?: it| that| this| the same|"
                                            r" the same thing| wahi| usko| isko)(?: again| too| also| bhi)?|"
                                            r"(?:write|type|put|paste|likho|likh do|likh|daal do|daalo)(?: again| too| also| bhi)?",
                                            rest if target else said[:notepad.start()]):
        return "write again", target, None       # (target None: in a new Notepad page)
    # "mummy ke liye kuch achha sa likh do" asks Jarvis to think of the words himself: that is writing, not typing
    if re.search(r"\b(?:kuch|koi|ke liye|ke baare|ke bare)\b.* (?:likho|likh do|likh dijiye|likh kar do|likh dena)$", rest):
        return "compose", (rest, "hi" if re.search(r"\bhindi (?:mein|me)\b", rest) else "en", target), None
    raw = re.sub(r"^\W*(?:hey\s+)?jarvis[\s,]+", "", guess.strip(), flags=re.I).rstrip()
    raw = raw[:-1] if raw.endswith((".", "।")) else raw
    raw = re.sub(rf"\s+(?:in|into|inside) (?:it|this|that|this window|that window|this box|that box)$", "", raw,
                 flags=re.I)                             # "type hello in it": "in it" is not part of the words
    for way in TYPE_WAYS:
        match = re.match(way, raw, re.I | re.S)
        if match and match.group(1).strip():
            text = re.sub(r"^(?:yahaan|yahan|yaha|yahin|idhar|wahan|waha|isme|ismein|is mein|usme|usmein|us mein)"
                          r"(?: par| pe| per)?[\s,]+", "", match.group(1).strip(),
                          flags=re.I)                    # "yahan par hello likho", "usme hello likho": not part of the words
            return "type", text or match.group(1).strip(), None
    return None


# ---------------------------------------------------------------- 3. key words
# The sentence must have one word from EVERY group of a rule. The first rule that fits wins.
_SOUND = "volume aavaaz awaaz avaaz aawaz aawaaz awaz sound"
_LIGHT = "brightness roshni bright chamak"
_MORE = "badhao badha badhana increase up tez zyada jyada louder raise high upar brighter more"
_LESS = "kam decrease down dheere dheemi dhire dheema lower reduce low ghatao ghata niche neeche dim less"
_SONG = "gaana gaane gana gane song songs music video"
_PC = "laptop computer pc system"
RULES = [
    ("cancel shutdown", ["shutdown restart", "cancel mat rok roko ruko stop"]),
    ("cancel timer", ["timer alarm", "cancel band bandh hatao rok roko stop delete remove"]),
    ("light mode", ["dark", "mode theme", "off band bandh hatao disable"]),
    ("light mode", ["light", "mode theme"]),
    ("dark mode", ["dark", "mode theme"]),
    ("storage", ["storage space jagah", "kitni kitna how bachi bacha left free khali"]),
    ("unmute", ["unmute"]),
    ("mute", ["mute"]),
    ("mute", [_SOUND, "band bandh off"]),
    ("volume up", [_SOUND, _MORE]),
    ("volume down", [_SOUND, _LESS]),
    ("brightness up", [_LIGHT, _MORE]),
    ("brightness down", [_LIGHT, _LESS]),
    ("pause", [_SONG, "pause roko rok ruk"]),
    ("pause", ["pause"]),
    ("stop music", [_SONG + " youtube", "band bandh stop hatao close"]),
    ("next song", [_SONG, "next agla doosra dusra change badlo badal skip aur another"]),
    ("resume", [_SONG, "resume wapas continue phir"]),
    ("resume", ["resume"]),
    ("now playing", [_SONG, "kaun kaunsa which what naam name"]),
    ("screenshot", ["screenshot"]),
    ("screenshot", ["screen", "shot photo picture capture"]),
    ("restart", ["restart reboot"]),
    ("shutdown", ["shutdown"]),
    ("shutdown", ["shut", "down"]),
    ("shutdown", [_PC, "band bandh off"]),
    ("sleep", [_PC, "sleep sula"]),
    ("lock", ["lock"]),
    ("battery", ["battery charging charger"]),
    ("weather", ["weather mausam baarish", "kaisa kaisi batao bata what how tell hogi will show dikhao check"]),
    ("news", ["news khabar khabrein samachar"]),
    ("day", ["aaj today", "din day date tareekh tarikh"]),
    ("day", ["date tareekh tarikh"]),
    ("time", ["time samay baje baja", "kya kitna kitne batao bata what tell hua ho"]),
]
_MEDIA_RULES = {"pause", "stop music", "next song", "resume", "now playing"}

_OPEN = set("open kholo khol kholna khologe kholdo kholiye khodo start launch shuru".split())
_CLOSE = set("close band bandh exit quit hatao".split())
# Other words people use for closing an app: "cut the Notepad app", "kill Chrome". (Only as the FIRST word,
# and only when an app is named: "cut this" is still the keyboard's cut, and "shut down" is still shut down.)
_CLOSE_TOO = set("cut kill shut terminate end finish stop".split())
_LITTLE = set("karo kar do de dena dijiye kijiye the my mera meri mere ko app application website site folder "
              "program window up ab ek baar wala wali vaala vaali please na to abhi thoda thodi sa si".split())
# Words people say around a command, that are not part of it: "OK, got it. Now close the Chrome."
_FILL = set("if you i we can cant cannot could then so now ok okay got just also well fine alright right and aur phir "
            "achha achchha accha acha thik theek hai chalo are arre matlab toh jarvis again wapas vapas dobara back once "
            "more mean meant actually basically said saying tell me for se quickly jaldi bhi want wanted "
            "completely fully totally properly entirely currently opened khula khuli hua hui which jo".split())
_THIS = set("this it that these isko ise isse usko use ye yeh yah is us one".split())       # "minimize IT"
_AGAIN = set("again wapas vapas dobara back".split())        # "open the file explorer AGAIN": the one that is there already
_NEW = set("new naya nayi naye another fresh".split())       # "open a NEW chrome window": really start one more
_ONE_MORE = re.compile(r"\b(?:ek aur|one more|dusra|doosra|dusri|doosri|second)\b")

# The apps that have a window open right now: [(name from the title, program name), ...]. Jarvis fills this in
# before every command (fingers.open_names). It helps with badly heard names: "close grow" - Chrome is open.
NOW_OPEN = []


def _open_like(said):
    """Which OPEN app sounds like these words? "grow" -> "google chrome". Only a clear winner counts."""
    scores = sorted(((max(apps.sounds_like(said, name) for name in names if name), names) for names in NOW_OPEN),
                    reverse=True)
    if not scores or scores[0][0] < 0.68 or (len(scores) > 1 and scores[0][0] - scores[1][0] < 0.15):
        return None
    return scores[0][1][0] or scores[0][1][1]

# ---------------------------------------------------------------- windows you NAME
# "minimize Chrome", "Notepad ko maximize karo", "switch to Paint". (Without a name, it is the window you were using.)
_MINIMIZE = "minimize minimise minimized minimised minimizing minimising"
_MAXIMIZE = "maximize maximise maximized maximised maximizing maximising"
_KARO = "(?:karo|kar do|kar|kardo|kar dena|kar dijiye|kijiye|do|de do)"
# These ways only count when the name is an app, website or folder that Jarvis knows.
WINDOW_WAYS = [
    ("minimize", r"^hide (?:the |my )?(.+)$"),                                           # hide Chrome
    ("minimize", rf"^(.+?) (?:ko )?(?:neeche|niche|chhota|chota|chhoti|choti|hide|chhupa|side|side mein|side me) "
                 rf"(?:{_KARO}|rakh do|rakho)$"),                                        # Chrome ko neeche karo
    ("maximize", r"^make (?:the |my )?(.+?) (?:big|bigger|large|larger|full size)$"),    # make Chrome bigger
    ("maximize", rf"^(.+?) (?:ko )?(?:bada|badi|poora|poori|pura|puri) {_KARO}$"),       # Chrome ko bada karo
    ("front", r"^(?:switch|go|jump|come|change|get)(?: back| over)? (?:to|on|in|into|inside) (?:the |my )?(.+)$"),    # go to Chrome
    ("front", r"^bring (?:back |up )?(?:the |my )?(.+?)(?: back| up| to the front| to front| in front| on top| here)?$"),
    ("front", r"^(?:show me|show|restore|unminimize)(?: the| my)? (.+)$"),              # show Chrome
    ("front", r"^(.+?) (?:par|pe|per|mein|me) (?:jao|chalo|chale jao|chalte hain|aao|aa jao|le chalo|switch karo|"
               r"switch kar do)$"),                                                      # Chrome par jao
    ("front", r"^(.+?) (?:ko )?(?:wapas lao|wapas laao|wapas le aao|vapas lao|saamne lao|samne lao|saamne karo|"
               r"upar lao|aage lao|dikhao|dikha do|restore karo|restore kar do)$"),      # Chrome wapas lao
]
_ASKING = set("how what why when where kaise kya kyun kyon kyu kab kahan".split())      # a question, not a command
_SELF = set("yourself your yours own apni apna apne khud tumhari tumhara".split())      # Jarvis's own window
_NOT_TO = set("dont mat never not nahi nahin".split())
_CANT = set("cant cannot couldnt wont unable".split())
_WINDOW_WORDS = set("window windows tab tabs screen".split())
_EVERY_WINDOW = set("window windows app apps programs applications cheezein kuch".split())    # "close all the APPS"

_NUMBERS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
            "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
            "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
            "ek": 1, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "aath": 8,
            "nau": 9, "das": 10, "pandrah": 15, "bees": 20, "pachees": 25, "tees": 30, "chalis": 40, "chaalis": 40,
            "pachaas": 50, "pachas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90, "sau": 100,
            "full": 100, "max": 100, "maximum": 100, "half": 50, "aadha": 50, "aadhi": 50}
_UNITS = {"second": 1, "seconds": 1, "sec": 1, "minute": 60, "minutes": 60, "min": 60, "mint": 60,
          "hour": 3600, "hours": 3600, "ghanta": 3600, "ghante": 3600}
_MATHS = {"plus": "+", "+": "+", "jod": "+", "jama": "+", "minus": "-", "-": "-", "ghata": "-",
          "times": "*", "into": "*", "x": "*", "*": "*", "×": "*", "multiplied by": "*", "multiply by": "*", "guna": "*",
          "divided by": "/", "divide by": "/", "by": "/", "/": "/", "÷": "/", "bhag": "/", "percent of": "%"}
_MATH_WAY = re.compile(r"(\d+(?:\.\d+)?)\s*(" + "|".join(re.escape(word) for word in sorted(_MATHS, key=len, reverse=True))
                       + r")\s*(\d+(?:\.\d+)?)")

_YES = set("yes yeah yep ya haan han ha haanji ji ok okay sure theek thik bilkul kardo karo kar do".split())
_NO = set("no nope nahin nahi nai na mat cancel ruko rehne rahne dont not".split())


def _alike(one, two):
    """How similar two pieces of text are: 0 = nothing in common, 1 = exactly the same."""
    return SequenceMatcher(None, one, two).ratio()


def _tidy(text):
    """Make a sentence easy to compare:  "Jarvis, YouTube kholo."  ->  "youtube kholo"."""
    words = re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("'", "")).split()
    words = [word for word in words if word not in ("please", "hey", "zara", "yaar", "plz", "uh", "um", "uhh", "umm", "uhm", "erm")]
    # Drop "Jarvis" from the start and the end, even when it was heard as "Jaarvis" or "Zarvis".
    while words and _alike(words[0], "jarvis") >= 0.7:
        words.pop(0)
    while words and _alike(words[-1], "jarvis") >= 0.7:
        words.pop()
    said = " ".join(words)
    # ("Why don't you open Chrome?" and "Don't forget to remind me ..." are wishes, although they have a "don't".)
    return re.sub(r"^(?:can you|could you|will you|would you|kya tum|kya aap|why dont you|why do you not|why not|cant you|"
                  r"couldnt you|wont you|dont forget to|do not forget to|never forget to) ", "", said)


def _has(words, choices):
    """Is one of the choice words in the sentence? Long words may be spelled a little differently."""
    return any(word == choice or (len(choice) >= 6 and _alike(word, choice) >= 0.88)
               for word in words for choice in choices.split())


def _no_strange_words(said, example):
    """Every word you said must pair up with a similar word of the example ("dil" pairs with "din").

    Little words like "karo" and "the" are skipped, and each example word can be used only once.
    So "play arijit song" is NOT taken for the example "play a song": "arijit" has no partner.
    """
    free = [word for word in example.split() if word not in _LITTLE]
    for word in said.split():
        if word in _LITTLE:
            continue
        partner = max(free, key=lambda other: _alike(word, other), default="")
        if _alike(word, partner) < 0.65:
            return False
        if word != partner and any((word in one and partner in other) or (word in other and partner in one)
                                   for one, other in _FALSE_FRIENDS):
            return False                         # "ise BADA karo" (make it big) is not "ise BAND karo" (close it)
        free.remove(partner)
    return True


# Words that look alike but mean something else. They never count as "the same word, heard a little differently".
_FALSE_FRIENDS = [({"bada", "badi", "bade", "bara", "bari", "badha", "badhao", "badhana", "badho"}, {"band", "bandh", "bund"}),
                  ({"batao", "bata", "bataao"}, {"hatao", "hata", "hataao"})]


def _number_before(words, place):
    """The number written just before words[place]:  "twenty five minutes" -> 25."""
    if place < 1:
        return None
    word = words[place - 1]
    if word.isdigit():
        return int(word)
    if word == "do":                             # "do minute" = two minutes
        return 2
    if word in _NUMBERS:
        tens = _NUMBERS.get(words[place - 2], 0) if place >= 2 else 0
        return tens + _NUMBERS[word] if tens >= 20 and _NUMBERS[word] < 10 else _NUMBERS[word]
    return None


def _first_number(words):
    for place in range(1, len(words) + 1):
        if words[place - 1].isdigit() or words[place - 1] in _NUMBERS:
            if place < len(words) and words[place - 1] in _NUMBERS and _NUMBERS.get(words[place], 99) < 10:
                continue                         # "twenty five": wait for the "five"
            return _number_before(words, place)
    return None


_TIME_WORDS = "seconds?|sec|minutes?|mins?|mint|hours?|ghanta|ghante"
# "in ten minutes", "after half an hour", "das minute baad", "2 ghante mein"
_HOW_LONG = re.compile(rf"\b(?:in|after) (?:\w+ ){{1,3}}?(?:{_TIME_WORDS})(?: time| ke baad| baad)?\b"
                       rf"|\b(?:\w+ ){{1,2}}?(?:{_TIME_WORDS}) (?:ke baad|ke bad|baad|bad|mein|me)\b")
REMIND_WAYS = [
    r"^remind me (?:to |that |about |of |for )?(.+)$",
    r"^(?:set |add |make |put )?(?:a |one )?reminder (?:to |that |about |of |for )(.+)$",
    r"^(?:mujhe |mujhko |mujhe ye |hume )?(.+?) (?:ki |ka |ke liye |ke baare mein )?(?:yaad dila dena|yaad dilana|"
    r"yaad dilao|yaad dila do|yaad kara dena|yaad karana|yaad karwa dena|remind karna|remind kar dena|remind karo)$",
]


def seconds_from(answer, bare_number=True):
    """How long is "ten minutes", "half an hour" or "do ghante"? In seconds. A bare number ("ten") counts as minutes."""
    words = _tidy(answer).split()
    for place, word in enumerate(words):
        if word in _UNITS and {"half", "aadha", "aadhe", "aadhi"} & set(words[max(0, place - 2):place]):
            return _UNITS[word] // 2
        if word in _UNITS and _number_before(words, place):
            return _number_before(words, place) * _UNITS[word]
    number = _first_number(words) if bare_number and words else None
    return number * 60 if number else None


def _rule(words):
    """Step 3: which key-word rule fits this sentence?"""
    if len(words) > 9:
        return None
    musical = _has(words, _SONG) or words[0] in ("play", "put")
    for do, groups in RULES:
        if musical and do not in _MEDIA_RULES:
            continue                             # "play time machine song" is not about the time
        if len(groups) == 1 and len(words) > 7:
            continue
        if all(_has(words, group) for group in groups):
            if do.endswith(" up") and _has(words, _LESS) and not set(words) & (set(_MORE.split()) - {"more", "zyada", "jyada"}):
                return do[:-2] + "down"          # "decrease the volume MORE": more of the decreasing
            return do
    return None


def asks_to_tell(text):
    """ "Ek kahani sunao", "tell me a story": you want to HEAR something from Jarvis himself - never a song."""
    words = set(_tidy(text).split())
    return bool(_TO_TELL & words) and not _MUSIC & words


def _song(query):
    """Is it a request for one special song/video, or for any song?"""
    query = _BY_SEARCHING.sub("", query)
    if all(word in _ANY_SONG for word in query.split()):
        return "random song", None
    query = re.sub(r"^(?:mujhe|mujhko|hume|hamein|mere liye) ", "", query)
    for number, way in enumerate(LATEST_WAYS):   # "the latest song of Carpetman"
        match = re.match(way, query)
        singer = re.sub(r"^(?:the|a|an) | s$", "", match.group(1)).strip() if match else ""
        if number == 2 and len(singer) > 4:      # "arijit singhs latest song" (from "Arijit Singh's"): drop that s
            singer = re.sub(r"s$", "", singer)
        if singer and not all(word in _ANY_SONG | {"hindi", "english", "bollywood", "punjabi"} for word in singer.split()):
            return "play latest", singer
    return "play", query


def _named_window(said, words):
    """ "minimize Chrome", "Notepad ko bada karo", "go to Paint": a window job for an app you NAME.

    Returns (do, what, app) or None. The jobs are "minimize", "maximize" and "front" (bring it to the front).
    """
    if len(words) > 12 or words[0] in _ASKING or _NOT_TO & set(words):
        return None
    job = "minimize" if _has(words, _MINIMIZE) else "maximize" if _has(words, _MAXIMIZE) else None
    sure = job is not None                       # the word "minimize" itself is clear enough
    if not sure:
        if (_OPEN | _CLOSE) & set(words) or _rule(words):
            return None                          # "show me the weather" is not about a window
        for job, way in WINDOW_WAYS:
            match = re.match(way, said)
            if match:
                words = match.group(1).split()
                break
        else:
            return None
    plain = [word for word in words if word not in _OPEN | _CLOSE | _WINDOW_WORDS
             and not _has([word], _MINIMIZE + " " + _MAXIMIZE)]
    names = [word for word in plain if word not in _LITTLE | _FILL | _THIS | _CANT]
    if not names:                                # "ok, now minimize it again": the window you were using
        return ("window", job, None) if sure else None
    if _ALL & set(names) and len(names) <= 3:
        if job == "minimize":
            return "show desktop", None, None    # "minimize all the windows"
        return "restore all", None, None         # "maximize everything again", "bring all the windows back"
    if set(names) <= _SELF:                      # "minimize yourself", "maximize your own window"
        return "app window", (job, "Jarvis", "jarvis"), None
    said = " ".join(names)
    found = apps.find(" ".join(plain)) or apps.find(said)    # first with every word, then without the extra ones
    if not found and sure and 2 <= len(names) <= 4:
        # "maximize the terminal that is for Pender": a badly heard word hangs on the name. Try the name without it.
        for size in range(len(names) - 1, 0, -1):
            for part in (names[:size], names[-size:]):
                if len("".join(part)) >= 4 and apps.find(" ".join(part)):
                    found, said = apps.find(" ".join(part)), " ".join(part)
                    break
            if found:
                break
    if found:                                    # what = (the job, the app's name, the words you said for it)
        return "app window", (job, found[0], said), found[1]
    if sure and len(names) <= 3:
        like = _open_like(said)                  # badly heard? "minimize the crow" - and Chrome is open
        return "app window", (job, like or said, like or said), None     # (or Jarvis looks at the window titles)
    return None


def _slurred(words):
    """ "Minimbi is final explorer", "Opes, Chrome": the app is clear, but the command word got garbled.

    Guess the command word by its letters. Only for the harmless commands (open, minimize, maximize), and
    only when the word is very close to one of them: "kill Chrome" must never become "kholo Chrome".
    """
    if (_OPEN | _CLOSE | _NOT_TO | _CANT | _ASKING) & set(words):
        return None
    names = [word for word in words if word not in _LITTLE | _FILL | _THIS]
    if not 2 <= len(names) <= 4:
        return None
    for verb, rest in ((names[0], names[1:]), (names[-1], names[:-1])):
        found = apps.find(" ".join(rest)) if len(verb) >= 4 else None
        if not found:
            continue
        scores = sorted(((_alike(verb, choice), choice) for choice in ("open", "kholo", "minimize", "maximize")),
                        reverse=True)
        if scores[0][0] < 0.7 or scores[0][0] - scores[1][0] < 0.1:
            continue
        if scores[0][1] in ("open", "kholo"):
            return "open", found[0], found[1]
        return "app window", (scores[0][1], found[0], " ".join(rest)), found[1]
    return None


# ---------------------------------------------------------------- the laptop's hardware (see senses.py)
_PC_WORDS = set("laptop laptops computer pc system machine".split())
_HOW_MUCH = set("kitna kitni kitne much many used usage using free left bachi bacha khali full bhari bhara check status "
                "level percent percentage gb".split())
_MINE = _PC_WORDS | _HOW_MUCH | set("my mera mere meri apna apne apni busy load abhi now current currently health report "
                                    "speed signal working connected chal".split())
# "What is RAM?" asks what a word means: that is a question for the AI brain, not for the senses.
_MEANING = re.compile(r"^(?:what is|what are|whats|what does|what do|explain|define|who|meaning of)\b|"
                      r"\b(?:kya hota hai|kya hoti hai|kya hote hain|kise kehte|kisko kehte|ka matlab|full form|kya hai)\b")
_HOT = set("temperature temp garam garm hot heat heating overheating overheat tapmaan".split())
_SLOW = set("slow slowing hang hanging hanged lag lagging laggy dheema atak atakta".split())
_STATUS_WAYS = [
    r"\b(?:system|systems|laptop|computer|pc|hardware) (?:ka |ki |ke )?(?:status|report|check|checkup|health|diagnostics?|"
    r"scan|haal|halat|haalat)\b",
    r"\b(?:status|report|check|checkup|health|diagnostic|scan) (?:of|on|for) (?:my |the |this )?(?:system|laptop|computer|pc|"
    r"hardware)\b",
    r"^(?:check|scan|test|examine)(?: up)?(?: on)? (?:my |the |this |all the |all )?(?:system|systems|laptop|computer|pc|"
    r"hardware|everything)\b",
    r"\b(?:laptop|computer|system|pc) (?:kaisa|kaisi|theek|thik) (?:hai|chal raha hai|chal rahi hai)\b",
    r"^how is (?:my |the |this )?(?:laptop|computer|system|pc)\b",
    r"\b(?:full|complete|poori|puri) (?:system )?(?:report|checkup|check)\b",
    r"\brun (?:a |the )?(?:diagnostics?|system check|checkup|full check)\b",
    r"^(?:diagnostics?|all systems|hardware|system check)$",
    r"\b(?:laptop|computer|system|pc|hardware|sab kuch) (?:ko )?(?:check|scan) (?:karo|kar do|kar lo|kijiye)\b",
    r"\bhardware\b.*\b(?:batao|bata|tell|show|dikhao|jankari|jaankari|details?|info|information|check|dekho|dekh)\b",
    r"\b(?:tell|show|check)\b.*\bhardware\b",
]
_ONLINE_WAYS = (r"\b(?:am i|are we|is (?:the |my |this )?(?:laptop|computer|pc)|kya (?:main|hum|mera laptop|laptop)) "
                r"(?:still |abhi )?(?:online|offline)\b|\b(?:online|offline) (?:hoon|hain|hai)\b")
_UPTIME_WAYS = (r"\buptime\b|\bhow long .*\b(?:on|running|awake)\b|\b(?:kab se|kitni der se|kitne ghante se) .*"
                r"(?:on|chalu|chal|khula)\b|\bsince when .*\b(?:on|running)\b")
_ABOUT_WAYS = (r"\b(?:specs?|specifications?|configuration|config)\b|\b(?:which|what|kaun sa|kaunsa|konsa) (?:laptop|computer|pc)\b|"
               r"\babout (?:my |this |the )(?:laptop|computer|pc)\b|\b(?:laptop|computer|pc) (?:ka|ki|ke) (?:model|company|naam|"
               r"details?|jankari|jaankari|baare|bare)\b|\bmodel (?:of|number)\b")


def _sense(said, words):
    """Questions about the laptop's hardware: "how much RAM is used", "is the wifi working", "system status".

    Returns (do, what, None) or None. These commands only READ (see senses.py), so they are always safe.
    """
    said = said.replace("wi fi", "wifi")
    has = set(said.split())
    if len(words) > 16 or has & (_OPEN | _CLOSE | {"search", "google", "dhundo", "khojo", "password", "play"}):
        return None
    if _MEANING.search(said) and not has & _MINE:
        return None
    pc = bool(has & _PC_WORDS)
    control = has & {"turn", "switch", "enable", "disable", "connect", "disconnect"} \
        or re.search(r"\b(?:on|off|chalu) (?:karo|kar do|kar)\b", said)
    if (has & _SLOW and pc) or (has & {"memory", "ram", "cpu", "processor"}
                                and has & {"most", "zyada", "jyada", "sabse", "heavy", "eating", "using"}
                                and has & {"app", "apps", "program", "programs", "which", "what", "kaun", "kya", "who"}):
        return "sense", "busy apps", None        # "why is my laptop slow", "which app is using the most memory"
    if "battery" in has and has & {"health", "condition", "sehat", "life", "kharab", "haalat", "halat", "wear", "capacity",
                                   "purani", "old", "kaisi"}:
        return "sense", "battery health", None
    if any(re.search(way, said) for way in _STATUS_WAYS):
        return "sense", "status", None           # "system status", "check my laptop", "laptop kaisa hai"
    if has & {"battery", "charger"} or (has & {"charge", "charging", "charged"} and (pc or has & _HOW_MUCH)):
        return "battery", None, None             # "what is the charge of my laptop right now"
    if has & {"graphics", "graphic", "gpu", "nvidia"} and (has & _MINE or len(words) <= 4):
        return "sense", "temperature" if has & _HOT else "graphics", None
    if has & _HOT and (pc or has & {"processor", "cpu", "check"}):
        return "sense", "temperature", None      # "laptop garam ho raha hai kya"
    if has & {"processor", "cpu"}:
        return "sense", "processor", None
    if has & {"ram", "memory"} and has & (_PC_WORDS | _HOW_MUCH) \
            and not has & {"power", "card", "yaad", "remember", "increase", "badhao", "your", "tumhari", "tumhara"}:
        return "sense", "memory", None           # ("Ram" is also a name: so "ram" alone is not enough)
    if not control:
        if re.search(_ONLINE_WAYS, said):
            return "sense", "wifi", None         # "are we online right now"
        if "wifi" in has or (has & {"internet", "network", "net"} and not has & {"par", "pe", "dekho", "bhejo"}
                             and has & {"working", "work", "chal", "chalu", "connected", "speed", "slow", "check", "status",
                                        "aa", "down", "kaam", "hai", "on", "theek", "thik", "signal"}):
            return "sense", "wifi", None         # "is the internet working", "wifi ka signal kaisa hai"
    if "ip" in has and ("address" in has or len(words) <= 4):
        return "sense", "address", None
    if re.search(_UPTIME_WAYS, said):
        return "sense", "uptime", None           # "how long has the laptop been on"
    if re.search(_ABOUT_WAYS, said):
        return "sense", "about", None            # "which laptop is this", "laptop ke specs batao"
    return None


# ---------------------------------------------------------------- Jarvis himself, his notes and his diary
# Questions about Jarvis ("what are your limits?", "is this conversation stored anywhere?") get a true, ready-made
# answer from talk.py. (The AI brain used to make answers up.) Each way is (the topic, key words to look for).
_MY_WORDS = (r"my words|(?:what|anything|something|everything|whatever) i (?:say|said|tell you|told you)|"
             r"what we (?:say|said|talk\w*|spoke)")
_NOT_A_JOB = r"^(?!(?:please |just |now )*(?:save|store|put|copy|paste|send|print|find|show|read|delete|remove|open|close|search)\b)"
_CLOSE_YOU = (r"(?:(?:close|quit|shut|stop|exit|restart|kill) (?:you|jarvis|yourself|u)(?: down)?|"
              r"(?:turn|switch|shut) (?:you|jarvis) (?:off|down))")
_SELF_WAYS = [
    ("ram", r"\b(?:running|stored|saved|kept|working|chal raha|chal rahi) (?:in|on|only in) (?:the |my |laptop s |laptops )?"
            r"(?:ram|memory|land|lamb|rem|rum|ran|rom)\b|"       # ("RAM" is often heard as "land" or "ran")
            r"\b(?:ram|memory) (?:mein|me|main|par|pe) (?:hi )?(?:chal|reh|rah|save|stor|kaam)\w*\b"),   # "RAM mein chal rahe ho?"
    ("privacy", r"\b(?:conversations?|chats?|baatcheet|baatein|talks?)\b.*\b(?:anywhere|somewhere|some where|kahin|kahan|kaha)\b"),
    ("privacy", r"\b(?:conversations?|chats?|baatcheet|what i (?:say|said|speak|tell you)|my voice|meri (?:aavaaz|awaaz|voice)|"
                r"recordings?|my data|history)\b.*\b(?:stor\w*|sav\w*|record\w*|kept|keep\w*|sent|send\w*|upload\w*|"
                r"rakh\w*|safe|private|leak\w*|internet|online)\b"),
    ("privacy", r"\b(?:where|kahan|kaha)\b.*\b(?:stor\w*|sav\w*|keep\w*|kept|record\w*|rakh\w*)\b.*\b(?:conversations?|"
                r"chats?|recordings?|voice|data|what i (?:say|said)|baatein)\b"),
    ("privacy", r"\b(?:are|do|kya) (?:you|tum|aap) (?:recording|record|listening to|spying on|saving|save|storing|store) "
                r"(?:me|us|this|everything|my voice|what i say|mujhe|meri)\b"),
    ("privacy", r"\b(?:stor\w*|sav\w*|record\w*|send\w*|sent|upload\w*|shar\w*|giv\w*|sell\w*) (?:what i (?:say|said|speak|tell you)|"
                r"my voice|my data|my (?:conversations?|chats?|words)|our (?:conversations?|chats?)|everything i say)\b"),
    # "do you keep a diary?", "kya tum diary likhte ho?", "are you writing down what I say?"
    ("privacy", r"\b(?:do|did|are|kya) (?:you|tum|aap)\b.*\b(?:keep\w*|kept|hav\w*|writ\w*|mak\w*|rakh\w*|likh\w*)\b.*"
                r"\b(?:diary|journal|logs?(?! in| out| on))\b|"
                r"\b(?:diary|journal) (?:bhi )?(?:rakhte|rakhti|rakhta|likhte|likhti|likhta|banate|banati|banata) (?:ho|hain|hai)\b|"
                r"\b(?:meri|hamari|humari|ye|yeh|sab|saari) (?:baatein|baat|baatcheet) (?:kahin |kahi |bhi )?"
                r"(?:likhte|likhti|likhta|likh rahe|likh rahi|save karte|record karte|rakhte)\b|"
                r"\b(?:do|did|are|kya) (?:you|tum|aap)\b.*\b(?:writ\w* down|not\w* down|logg?(?:ing|ed)?) "
                r"(?:what i (?:say|said|speak|tell you)|everything(?: i (?:say|said))?|my words|my voice)\b"),
    # "is there any file where my words end up?", "can my friend read what I told you?", "jo main bolta hoon woh likha jaata hai?"
    # (Not when the sentence begins with a job to do: "save what I said in a file" is a command, not a question.)
    ("privacy", _NOT_A_JOB + r".*\b(?:files?|folders?|place|somewhere|anywhere|jagah)\b.*\b(?:" + _MY_WORDS + r"|meri baatein)\b|"
                + _NOT_A_JOB + r".*\b(?:" + _MY_WORDS + r")\b.*"
                r"\b(?:files?|folders?|written|saved|stored|kept|recorded|end up|ends up|somewhere|anywhere)\b|"
                r"\b(?:can|could|will|does|do) (?:he|she|they|any ?one|any ?body|some ?one|some ?body|others?|other people|people|"
                r"my \w+|koi)\b.*\b(?:read|see|hear|find|know|listen to|look at)\b.*\b(?:" + _MY_WORDS + r"|"
                r"our (?:conversations?|chats?|talks?)|my (?:conversations?|chats?|voice))\b|"
                r"\bjo (?:main|mai|mein|hum) (?:bolta|bolti|bolte|kehta|kehti|kehte) (?:hoon|hun|hu|hain|hai)\b.*"
                r"\b(?:likh\w*|save|record|stor\w*|rakh\w*|kahin|kahan|kaha)\b"),
    # "after I close you, will you still know what we talked about?", "do you forget everything when I close you?"
    ("ram", r"\b(?:after|when|once|if) (?:i|we) " + _CLOSE_YOU + r"\b.*\b(?:remember|know|forget|recall|yaad)\b|"
            r"\b(?:remember|know|forget|recall)\b.*\b(?:after|when|once|if) (?:i|we) " + _CLOSE_YOU + r"\b|"
            r"\b(?:band|bandh) (?:karne|hone) (?:ke|k) baad\b.*\b(?:yaad|bhool|pata)\b"),
    # How he hears, and whether OTHER people can talk to him. (The AI brain once made up an "Advanced Speech API".)
    ("ears", r"^(?!.*\b(?:play|open|search|google|type|write|likh\w*|chalao|kholo)\b)(?:"
             r"(?=.*\b(?:you|your|jarvis|tum|tumhara|tumhare|tumhari|aap|aapka|aapke|aapki)\b)"
             r".*\b(?:speech|voice|awaaz|aavaaz|awaj) (?:apis?|recogni\w*|models?|engines?|system|technology|software|"
             r"to text)\b|"
             r".*\b(?:how|kaise) (?:do |can |does )?(?:you|jarvis|tum|aap) (?:hear|listen|understand|sun\w*|samajh\w*)\b"
             r"(?:.*\b(?:me|my voice|voices?|us|people|humans?|words|mujhe|meri)\b|\W*$)|"
             r".*\b(?:tum|aap|jarvis) (?:kaise|kis tarah|kis tarah se) (?:sun|samajh)\w*\b|"
             r"(?:recogni\w*|understand|hear|samajh\w*|sun\w*) (?:other|different|all|any|every|everyone s|everybody s|"
             r"other people s|kids|children s|indian|foreign)\b.*\b(?:accents?|voices?|tones?|people|awaaz|aavaaz)\b|"
             r"(?:recogni\w*|understand|hear) (?:kids|children|little kids|small children|old people|everyone|everybody)$|"
             r".*\b(?:can|will|could|kya) (?:anyone|anybody|everyone|everybody|others|other people|someone else|koi aur|"
             r"my \w+)(?: else)? (?:give|gives|tell) (?:you|jarvis|tumhe|aapko) (?:commands?|orders?)\b|"
             r".*\b(?:only|sirf|just) (?:(?:listen|hear|understand|recogni[sz]e|sun\w*|samajh\w*) (?:to )?)?(?:my|meri|mere) "
             r"(?:voice|awaaz|aavaaz)\b|"
             r".*\b(?:everyone|everybody|anyone|anybody|others|other people|other peoples|all people|every ?one|sab ?ki|"
             r"sabhi ki|dusron ki|kisi ki bhi|har kisi ki|bach+?h?on ki|bachch?e ki|kids|children s|my (?:friends?|family|mom|mother|dad|father|papa|mummy|sister|"
             r"brother|parents)) ?(?:s )?(?:voices?|awaaz|aavaaz|accents?|tones?)\b|"
             r".*\b(?:can|will|could|kya) (?:my (?:friends?|family|mom|mother|dad|father|papa|mummy|sister|brother|parents)|"
             r"everyone|everybody|anyone|anybody|others|other people|someone else|koi aur|dusre|doosre|sab)\b.*"
             r"\b(?:talk|speak|use|command|order|baat|bol)\w*\b.*\b(?:you|jarvis|tum|aap|tumse|aapse|tumhe|aapko)\b|"
             r".*\b(?:do|can|will|kya) (?:you|jarvis|tum|aap)\b.*\b(?:understand|recogni[sz]e|hear|samajh\w*|sun\w*|pehchan\w*)\b.*"
             r"\b(?:everyone|everybody|anyone|anybody|others|other people|all voices|every voice|any voice|kids?|children|"
             r"accents?|sab|sabki|kisi ki bhi|har aavaaz|har awaaz)\b)"),
    ("offline", r"\b(?:which|what|kaun sa|kaunsa|konsa) (?:ai |a i |language |kind of |type of )?(?:model|models|llm|engine)\b.*"
                r"\b(?:you|your|tum|tumhara|aap|running|run on|use|chal)\b|"
                r"\b(?:do|does|can|will|kya) (?:you|jarvis|tum|aap|tumhe|aapko)\b.*\b(?:need|use|require|without|bina|chahiye|zaroorat)\b.*"
                r"\b(?:internet|wifi|wi fi|net|online)\b|\bare you (?:offline|online)\b|"
                r"\b(?:tumhe|tumko|aapko|tujhe) (?:internet|wifi|net) (?:ki )?(?:chahiye|zaroorat|zarurat|zaroori|lagta|lagega)\b|"
                r"\b(?:tum|aap|tu) (?:offline|bina internet|bina net|bina wifi)(?: ke)? (?:chal|kaam|ho)\w*\b|"
                r"\b(?:work|run|chal\w*) (?:offline|without (?:the |an |any )?(?:internet|wifi|net))\b"),
    ("limits", r"\b(?:your|tumhari|tumhare|aapki|aapke) (?:limits?|limitations?|weakness\w*|kamzori\w*|kami\w*)\b|"
               r"\bwhat (?:can you not|cant you|can not you|cannot you|you cant|you cannot|you can not|all you cant) do\b|"
               r"\b(?:things|kaam) you (?:cant|cannot|can not) do\b|\bkya (?:kya )?nahi(?:n)? kar sakte\b"),
    ("many", r"\b(?:tasks?|commands?|things?|kaam|jobs?|steps?|it)\b.*\b(?:in|at) (?:1|one|a single|single|ek) "
             r"(?:command|prompt|go|time|sentence|shot|baar|line|message)\b"),
    ("many", r"\b(?:two|2|three|3|multiple|many|several|both|do|kai) (?:tasks?|commands?|things?|kaam|jobs?)\b.*\b(?:at once|"
             r"together|at a time|at the same time|one time|1 time|ek saath|ek sath|ek baar)\b"),
    ("mimic", r"\b(?:mimic|copy|clone|imitate|make|do|speak in|talk in|use|sound like) (?:my|meri) (?:voice|aavaaz|awaaz)\b|"
              r"\bsound like me\b|\bmeri (?:aavaaz|awaaz|voice) (?:mein|me|ki)\b.*\b(?:bol|nakal|copy|baat)\w*\b|"
              r"\bmeri (?:aavaaz|awaaz|voice) (?:nikal|bana|copy|nakal)\w*\b|\bmeri tarah (?:bol|baat)\w*\b"),
    ("notes where", r"\b(?:where|kahan|kaha|kidhar|which file|which folder)\b.*\b(?:notes?|noting)\b|"
                    r"\bnotes? (?:kahan|kaha|kidhar)\b"),
]
_NOT_ABOUT_SELF = set("note type write search play open remember google take make likho draw remind set yaad".split())

_LAUGH = re.compile(r"^(?:go ahead and |now |just |please |ab |zara |ek baar |thoda )*(?:laugh|laff|laf|laughing|hanso|haso|"
                    r"hasso|hans do|has do|hans ke dikhao|has ke dikhao|haso na|hanso na)"
                    r"(?: out| loud| loudly| for me| again| once| a little| now| karo| please| like a villain)*$")
_SAY = re.compile(r"^(?:say|speak|repeat after me|bolo|kaho)(?: that| ki)? (.+)$|^(.+?) (?:bolo|kaho|bol do|keh do)$")
_NOT_SAY = set("something anything it that this again what kuch kya more me us about how why who when where which my your "
               "mera meri tumhara apna kaun kab kahan kyun kaise sach jhooth truth lie hindi english loudly slowly".split())
_COUNT_WORDS = re.compile(r"\bhow many (?:words?|wards)\b|\bcount (?:the |all the |all |these |those |my |its )?(?:words?|wards)\b|"
                          r"\bword count\b|\bnumber of words\b|\bkitne (?:shabd|words?)\b|"
                          r"\b(?:words?|shabd) (?:gino|gin lo|gin kar|count karo|count kar)\b")
_REMOVING = (r"\b(?:delete|remove|erase|forget|clear|cancel|wipe|hatao|hata do|mitao|mita do|uda do|bhool jao|bhula do|"
             r"delete karo|delete kar do|remove karo|remove kar do)\b")
_LAST_NOTE = re.compile(r"\b(?:last|latest|previous|recent|newest|aakhri|aakhiri|pichla|that|the|my|this|ye|wo|woh) note\b|"
                        r"\b(?:note|load|mode|node|thing) (?:that |which |jo )?(?:i |you |maine |tumne )(?:have |had )?(?:just |abhi )?"
                        r"(?:kept|gave|told|said|saved|noted|made|added|put|wrote|took|diya|likha|kiya|bola)\b")
_DIARY = re.compile(r"\b(?:diary|log|history|conversations?|chats?|recordings?|everything i (?:said|say)|what i (?:said|say)|"
                    r"what you heard|memory|yaaddasht|baatcheet|baat cheet|baatein|baaton|baat)\b")


def _own(said, words):
    """Jarvis's own things: laughing, counting words, his notes and his diary, and questions about himself."""
    has = set(words)
    if _LAUGH.match(said):
        return "laugh", None, None
    match = _SAY.match(said) if len(words) <= 12 and not has & _NOT_SAY else None
    if match:                                    # "say hello": Jarvis speaks exactly these words
        return "say", match.group(1) or match.group(2), None
    if _COUNT_WORDS.search(said) and len(words) <= 30:
        chosen = re.search(r"\b(?:selected|selection|this text|these words|highlighted|yahan|is text)\b", said)
        return "count words", "selected" if chosen else None, None
    if re.search(_REMOVING, said) and len(words) <= 12 and not has & {"folder", "file", "note", "notes"} and re.search(
            r"\b(?:about me|about myself|mere (?:baare|bare) (?:mein|me|main)|mere baare|my name|mera naam|"
            r"what i told you|jo maine (?:tumhe |aapko )?bataya)\b", said):
        return "forget me", None, None           # "forget everything about me" (Jarvis asks first)
    if re.search(_REMOVING, said) and not has & {"folder", "file", "timer", "alarm", "reminder"} and len(words) <= 14:
        if _LAST_NOTE.search(said):
            return "delete note", None, None     # "remove the note that I just gave you" (Jarvis asks first)
        if _DIARY.search(said) and not has & {"notes", "note", "browser", "chrome", "google", "youtube", "browsing",
                                              "web", "internet", "search", "edge"}:
            return "forget", None, None          # "delete your diary", "forget this conversation" (he asks first)
    if re.search(r"^(?:still |also )?(?:remember|recall) (?:this|it|that|me|everything|all this|all of this|what we \w+(?: about)?|"
                 r"our \w+|this \w+)(?: \w+)? (?:after|when|once|if) (?:i|we) " + _CLOSE_YOU + r"$", said):
        return "talk", "ram", None               # "will you remember everything when I close you?" (a question, not a note)
    if len(words) <= 40:
        for topic, way in _SELF_WAYS:
            if topic == "offline" and has & {"laptop", "computer", "pc", "phone", "processor", "cpu", "graphics", "card"}:
                continue                         # ("which model is my laptop?" is about the laptop, not about Jarvis)
            if (topic == "mimic" or words[0] not in _NOT_ABOUT_SELF) and re.search(way, said):
                return "talk", topic, None
    return None


# "Do the same with the Calculator": the steps of your last sentence, once more, for another app.
_SAME_WITH = re.compile(
    r"^(?:ok |okay |now |and |then |so |please |ab |phir |fir )*(?:do |repeat |try |make )?(?:the same thing|the same|same thing|same|"
    r"that again|that|it again|it|this|what i (?:told|said|asked)(?: you)?(?: to do)?(?: before| earlier| just now| last time)?|"
    r"the (?:last|previous|same) (?:task|command|thing|job))(?: again)?(?: but| now| also)? (?:with|for|on|to) (?:the |my )?"
    r"(.+?)(?: this time| now| too| also| as well| instead| please)*$|"
    r"^(?:ab |phir |fir )*(?:wahi|yahi|wohi|vahi|same)(?: kaam| cheez)? (.+?) (?:ke saath|ke sath|ke liye|par|pe) (?:bhi )?"
    r"(?:karo|kar do|kijiye|kar dijiye|dobara karo|phir se karo)$")


def _same_with(said, words):
    match = _SAME_WITH.match(said) if 3 <= len(words) <= 16 else None
    name = (match.group(1) or match.group(2)) if match else None
    found = apps.find(name) if name and len(name.split()) <= 3 else None
    return ("repeat", found[0], found[1]) if found else None


# ---------------------------------------------------------------- volume and brightness as a NUMBER
# After a volume or brightness command Jarvis remembers the topic for two minutes, so "make it 35" and
# "a little more" make sense. (Jarvis sets this: see jarvis.py.)
TOPIC = None      # ("volume" or "brightness", the moment it was last talked about)
_RELATIVE = re.compile(r"\bby\b|\b(?:\d+|[a-z]+) (?:percent |points? |steps? |notch(?:es)? )?(?:kam|zyada|jyada|badhao|badha|"
                       r"ghatao|ghata|aur|more|less|higher|lower|louder|quieter|up|down)\b|\b(?:up|down) (?:\d+|[a-z]+)(?: percent| points?)?$")
_IT_TO = re.compile(r"^(?:(?:make|set|put|keep|turn|change|bring|take|do|get) )?(?:it |that |this |isko |ise |usko )?"
                    r"(?:up |down )?(?:to |at |on |upto |till )?(?:level )?(?:\d+|[a-z]+(?: [a-z]+)?)(?: percent| per cent)?"
                    r"(?: par| pe| tak)?(?: karo| kar do| kar| kardo| rakho| rakh do)?$")
_A_BIT = r"(?:(?:a )?(?:little|bit|little bit|tiny bit) |thoda |thoda sa |thodi |aur |some |even |much |and |still |ek dum )*"
_IT_MORE = re.compile(rf"^{_A_BIT}(?:more|higher|louder|brighter|up|zyada|jyada|badhao|badha do|upar|tez)(?: karo| kar do)?$|"
                      r"^(?:thoda |thoda sa |thodi |zara |bas |ek baar )*aur(?: thoda| thoda sa)?(?: karo| kar do)?$")
_IT_LESS = re.compile(rf"^{_A_BIT}(?:less|lower|quieter|dimmer|down|kam|ghatao|ghata do|neeche|niche|dheere|dheema)(?: karo| kar do)?$")


def _level(said, words):
    """ "Increase the volume up to 50", "decrease the volume by 10", "volume 40 karo", "make it 35"."""
    for thing, group in (("volume", _SOUND), ("brightness", _LIGHT)):
        number = _first_number(words)
        if not _has(words, group) or number is None:
            continue
        if _RELATIVE.search(said) and not re.search(r"\b(?:up|down) ?to\b|\bupto\b", said):
            return "change " + thing, -number if _has(words, _LESS + " quieter softer") else number, None
        return "set " + thing, min(number, 100), None
    if TOPIC and time.time() - TOPIC[1] < 120 and len(words) <= 7:       # "make it 35", "a little more"
        number = _first_number(words)
        if number is not None and number <= 100 and _IT_TO.match(said):
            return "set " + TOPIC[0], number, None
        if _IT_MORE.match(said):
            return TOPIC[0] + " up", None, None
        if _IT_LESS.match(said):
            return TOPIC[0] + " down", None, None
    return None


# ---------------------------------------------------------------- a file or folder you DESCRIBE
# "Open the file battery tracker that is in my AI folder with Chrome", "go to my AI folder", "open that file in Notepad".
# The brain only picks out the three parts: its NAME, the FOLDER it is in, and the APP to open it with.
# files.py then really looks for it.
_GO_IN = re.compile(r"^(?:go|jao|chalo|get|move|navigate|enter)(?: back| over)?(?: to| in| into| inside| on)? ")
_NAMED_AS = ("named as|named|called as|called|name is|whose name is|with the name of|with the name|with name|"
             "by the name of|by the name|jiska naam|naam ka|naam ki|naam wali|naam wala|naam")
_PATH_FILL = set("open show me view run display launch start go to in into inside on the a an my this that is it its which "
                 "and so then also please ko wali wala wale jo hai ho kholo khol do dikhao dikha chalao karo kar one "
                 "named called as name of with using file folder directory document doc there here present kept stored "
                 "lying saved located i want need you can could would will now just for mera meri mere apna apni "
                 "ek us is wahan yahan mein me se par pe ke andar look at see have take read wanna would like page "
                 "dhoondh dhundh dhoond dhund dhoondo dhundo dhoondhkar dhundkar khoj khojo kar karke nikal nikalo "
                 "dekhna dekhni chahiye chahta chahti hoon hu let".split())
_REFERS = set("that this it same wahi usko isko use ise woh wo us".split())
_CHROME_WORDS = set("chrome crome krom kron crore crow crumb browser".split())


def _profile(said, words):
    """ "Open Chrome with Rahul's profile": Chrome has several users, and you name one."""
    has = set(words)
    if has & {"profile", "profiles", "account", "accounts"} and has & _CHROME_WORDS \
            and not has & (_CLOSE | _NOT_TO | {"delete", "remove", "make", "create", "new", "add", "naya"}):
        return "chrome profile", said, None
    return None


def _path_command(said, words):
    """Opening a file or folder that you describe. Returns (do, what, extra) or None."""
    # "my A I folder": the ears spelled the name out, letter by letter
    said = re.sub(r"\b((?:[a-z] ){1,3}[a-z]) (?=folder\b|directory\b|drive\b)", lambda m: m.group(1).replace(" ", "") + " ", said)
    words = said.split()
    has = set(words)
    going = _GO_IN.match(said)
    opening = has & _OPEN or going or words[0] in ("show", "view", "run", "display") or words[-1] in ("dikhao", "chalao")
    looking = False
    if not opening and has & {"file", "folder", "page", "document", "pdf"}:       # "I want to look at the ... file in ..."
        opening = looking = re.search(r"\b(?:look at|have a look at|take a look at|see|view|read|dekhna|dekhni|dekhna hai)\b", said)
    if not opening or has & (_CLOSE | _NOT_TO | _ASKING | {"delete", "remove", "rename", "move", "make", "create", "search",
                                                           "find", "play", "type", "write", "note", "draw", "profile",
                                                           "list", "count", "tell", "which", "kaun", "kitne", "kitni"}):
        return None
    text = " " + (said[going.end():] if going else said) + " "

    # 1. the app to open it with:  "... in Chrome", "... with Notepad", "... Chrome mein kholo"
    app, app_said = None, None
    for cut in reversed(list(re.finditer(r" (?:in|with|using|through|on|by|inside|via) ", text))[-2:]):
        after = re.sub(r"^(?:the|my) | (?:browser|app|application|program|software)$", "", text[cut.end():].strip())
        if after and len(after.split()) <= 3:
            app = apps.find_program(after)
            if app:
                text = text[:cut.start()] + " "
                break
            if cut.group().strip() in ("with", "using", "through", "via") and len(after.split()) <= 2 \
                    and not re.search(r"\b(?:folder|file|name|naam|directory|it|that|this)\b", after):
                app_said, text = after, text[:cut.start()] + " "         # an app Jarvis can't find: he will say so
                break
    if not app:
        match = re.search(r" ((?:[a-z0-9]+ ){0,2}[a-z0-9]+) (mein|me|se|par|pe|ke saath|ke sath|ke through) "
                          r"(kholo|khol do|khol|open karo|open kar do|open kar|chalao|dikhao|dikha do) $", text)
        names = match.group(1).split() if match else []
        for size in (3, 2, 1):
            app = apps.find_program(" ".join(names[-size:])) if len(names) >= size else None
            if app:
                start = match.start(1) + len(" ".join(names[:-size])) + (1 if len(names) > size else 0)
                text = text[:start] + match.group(3) + " "
                break
        if match and not app and not app_said and match.group(2) in ("se", "ke saath", "ke sath", "ke through") \
                and names[-1] not in _PATH_FILL and not re.fullmatch(
                    _PLACE + "|folder|file|directory|dobara|phir|fir|wapas|jaldi|abhi|dhang|theek|aaram|pyaar|naye|sire", names[-1]):
            app_said = names[-1]                 # "... Photoshop se kholo": an app Jarvis can't find: he will say so
            text = text[:match.end(1) - len(app_said)] + match.group(3) + " "

    # 2. the folder it is in:  "... that is in my AI folder", "... in Downloads", "AI folder mein ..."
    inside = None
    match = None if going else \
        re.search(r" (?:(?:that|which) (?:is|s) |jo )?(?:in|inside|from|of|under|within|into|on) (?:my |the |a |that |this )?"
                  r"((?:[a-z0-9]+ ){1,3}?)(?:folder|directory|drive) ", text) \
        or re.search(rf" (?:(?:that|which) (?:is|s) |jo )?(?:in|inside|from|of|on) (?:my |the )?{_PLACE} ", text)
    bare = _OPEN | set("the a an my that this is which jo mere meri mera apne us ek file ko".split())
    named = [word for word in match.group(1).split() if word not in bare] if match else []
    if named:
        inside = " ".join(named)
        text = text[:match.start()] + " " + text[match.end():]
    elif not going:
        match = re.search(r" ((?:[a-z0-9]+ ){1,3}?)(?:folder|directory) (?:mein se|mein|me|ke andar|ke under|se|wala|wali|wale|"
                          r"ka|ki|ke) ", text)
        named = [word for word in match.group(1).split() if word not in bare] if match else []
        if named:
            inside = " ".join(named)
            text = text[:match.start()] + " " + text[match.end():]
        else:                                    # "report file Downloads se kholo": a place Jarvis knows, without "folder"
            match = re.search(rf" {_PLACE} (?:mein se|mein|me|ke andar|se|wala|wali|wale) ", text)
            if match and len(text.split()) > 3 and has & {"file", "document", "pdf", "photo", "picture", "image", "page"}:
                inside = match.group(1)
                text = text[:match.start()] + " " + text[match.end():]

    # 3. is it a file or a folder?   4. and its name
    kind = "folder" if re.search(r" (?:folder|directory) ", text) else \
        "file" if re.search(r" (?:file|document|doc|pdf|page|script|program|sheet|presentation) ", text) else None
    match = re.search(rf" (?:{_NAMED_AS}) (.+?) (?:so|and|then|aur|phir|ko|hai|ho|kholo|khol|open|file|folder) ", text) \
        or re.search(rf" (?:{_NAMED_AS}) (.+?) $", text)
    if match:
        name = [word for word in match.group(1).split() if word not in ("the", "a", "as", "is")]
    else:
        name = [word for word in text.split() if word not in _PATH_FILL]
    refers = not name and bool(has & _REFERS)
    if not name and not refers:
        return None
    what = {"name": " ".join(name) or None, "kind": kind, "inside": inside,
            "with": app[0] if app else app_said.title() if app_said else None}
    extra = {"program": app[2], "name": app[0]} if app else None
    if looking and not (name and (app or inside)):
        return None                              # ("can you see this page?" is a question, not a file to open)
    if app or inside or (refers and kind) or (app_said and (kind or len(name) <= 4)):
        return "open path", what, extra          # (name None = "that file": the one Jarvis found last)
    if going and kind == "folder":               # "go to my AI folder"
        known = apps.find(what["name"] + " folder") or apps.find(what["name"])
        if known and known[1]["open"].startswith("shell:") and "AppsFolder" not in known[1]["open"]:
            return "open", known[0], known[1]    # a folder Jarvis knows by name: Downloads, Documents ...
        return "open path", what, extra
    return None                                  # just "open X": the usual way, further down


def _one_guess(guess, all_guesses):
    """Steps 2 and 3 for one guess. Returns (do, what, extra) or None."""
    said = _tidy(guess)
    words = said.split()
    if not words:
        return None

    # reminders:  "remind me to drink water in ten minutes", "das minute baad paani peene ka yaad dilana"
    # (They come first: "remind me to make a folder" must not make a folder NOW.)
    for way in REMIND_WAYS:
        match = re.match(way, " ".join(_HOW_LONG.sub(" ", said).split()))
        if match and match.group(1) not in ("me", "mujhe", "karna") and not seconds_from(match.group(1), False):
            return "remind", (seconds_from(said, bare_number=False), match.group(1)), None

    # laughing, counting words, his notes and diary, questions about himself
    found = _own(said, words) or _same_with(said, words)
    if found:
        return found

    # "open Chrome with Rahul's profile";  "open the file report in my school folder with Chrome"
    found = _profile(said, words) or _path_command(said, words)
    if found:
        return found

    # notes, writing, files and folders, typing, drawing, clicking (step 2b)
    if re.search(rf"\b{_YOUTUBE}\b", said):
        site = _WEBSITE.search(re.sub(r"\s+dot\s+", ".", guess.lower()))     # "search YouTube dot com"
        if site and (_OPEN & set(words) or len(words) <= 5
                     or re.match(r"(?:go to|go on|go in|go into|visit|launch|search for|search|show) ", said)):
            return "website", site.group(1), None
        for way in YT_SEARCH_WAYS:               # "search for funny cats on YouTube": show the results (don't play)
            match = re.match(way, said)
            if match:
                return "youtube search", match.group(1), None
    else:
        found = _doing(guess, said, words)
        if found:
            return found

    # a window you name:  "minimize Chrome", "Notepad ko bada karo", "go to Paint"
    found = _named_window(said, words)
    if found:
        return found

    # the laptop's hardware:  "how much RAM is used", "is the wifi working", "system status"
    found = _sense(said, words)
    if found:
        return found

    # sums:  "what is 25 times 4"
    sum_ = _MATH_WAY.search(guess.lower().replace(",", ""))
    if sum_ and len(words) <= 10:
        return "sum", (float(sum_.group(1)), _MATHS[sum_.group(2)], float(sum_.group(3))), None

    # timers:  "5 minute ka timer lagao", "remind me in ten minutes"
    if _has(words, "timer alarm remind reminder yaad baad") and seconds_from(said, bare_number=False):
        return "timer", seconds_from(said, bare_number=False), None

    # "volume 40 karo", "increase the volume up to 50", "decrease the brightness by 10", "make it 35"
    found = _level(said, words)
    if found:
        return found

    # "my name is ..."
    for way in NAME_WAYS:
        match = re.match(way, said)
        if match and 1 <= len(match.group(1).split()) <= 3 and match.group(1).split()[0] not in ("kya", "what", "kaun"):
            return "set name", match.group(1).title(), None

    # "YouTube par ... chalao"
    for way in YOUTUBE_WAYS:
        match = re.match(way, said)
        if match:
            # If another guess has a music word like "gaane" at this place, it is probably the right one.
            choices = [m.group(1) for m in (re.match(way, _tidy(other)) for other in all_guesses) if m]
            musical = [choice for choice in choices if _MUSIC & set(choice.split())]
            return (*_song((musical or choices)[0]), None)

    # "gaana band karo", "laptop band karo": key words first, so that "video band kar do" is not the Videos folder
    if _CLOSE & set(words) and not _OPEN & set(words) and _rule(words):
        return _rule(words), None, None

    # "open ..." / "... band karo"
    unknown = None
    closing = bool(_CLOSE & set(words))
    if not closing and not _OPEN & set(words) and len(words) >= 2 and words[0] in _CLOSE_TOO and not _rule(words):
        closing, words = True, words[1:]               # "cut the notepad app", "kill chrome": other words for closing
    if closing or _OPEN & set(words):
        rest = " ".join(word for word in words if word not in _OPEN | _CLOSE | _LITTLE)
        with_folder = " ".join(word for word in words if word not in _OPEN | _CLOSE | (_LITTLE - {"folder"}))
        found = (apps.find(with_folder) or apps.find(rest)) if rest else None
        sure = not (_NOT_TO | _CANT) & set(words)
        if closing and sure and _ALL & set(rest.split()) and not set(rest.split()) - _ALL - _FILL - _THIS - _EVERY_WINDOW:
            return "close all", None, None             # "close all the windows" (Jarvis asks first)
        if not found and sure:                         # "ok got it, now close the chrome": try without the extra words
            bare = " ".join(word for word in rest.split() if word not in _FILL | _THIS | _NEW)
            found = apps.find(bare) if bare and bare != rest else None
            rest = bare
        if found and closing:
            return "close", found[0], found[1]
        if found and _AGAIN & set(words):              # "open the file explorer again": the one that is there already
            return "app window", ("front", found[0], rest), found[1]
        if found:                                      # ("open new" really starts one more: "open a new chrome window")
            return ("open new" if _NEW & set(words) or _ONE_MORE.search(said) else "open"), found[0], found[1]
        if closing and sure and 1 <= len(rest.split()) <= 2 and _open_like(rest):
            return "close like", _open_like(rest), None      # "close grow": Chrome is open and sounds like it (he asks first)
        if rest and not closing and sure:
            if set(rest.split()) & _CHROME_WORDS and apps.chrome_profile(rest):
                return "chrome profile", rest, None    # "open Rahul's Chrome": a Chrome profile, without the word
            kind = "folder" if {"folder", "directory"} & set(words) else "file" if "file" in words else None
            name = " ".join(word for word in rest.split() if word not in _FILL | _THIS | _PATH_FILL)
            if kind and name:                          # "open the homework folder": one of your own folders or files
                return "open path", {"name": name, "kind": kind, "inside": None, "with": None}, None
        if rest and not closing and len(rest.split()) <= 3:
            unknown = ("unknown app", rest, None)      # keep looking, but remember this
        words = said.split()

    # "search ..."
    if not _OPEN & set(words):
        for way in SEARCH_WAYS:
            match = re.match(way, said)
            if match:
                return "search", match.group(1), None

    # key words
    do = _rule(words)
    if do:
        return do, None, None

    # "mujhe calculator chahiye": open it, if it is something Jarvis can open
    for way in WANT_WAYS:
        match = re.match(way, said)
        found = apps.find(match.group(1)) if match and match.group(1) != "help" else None
        if found:
            return "open", found[0], found[1]

    # "play ...", "... chalao"
    for way in PLAY_WAYS:
        match = re.match(way, said)
        if match and _TELL.search(said) and _TO_TELL & set(words) and not _MUSIC & set(words):
            return unknown                             # "ek kahani sunao": for the AI brain
        if match and not _NOT_SONGS & set(match.group(1).split()):
            found = apps.find(match.group(1))          # "chrome chalao" means: open Chrome
            if found:
                return "open", found[0], found[1]
            return (*_song(match.group(1)), None)
    return unknown or _slurred(words)                  # last try: "Opes, Chrome" - the command word was badly heard


# ---------------------------------------------------------------- extra words around a command
# People wrap a command in extra words: "Ok, now maximize everything again.", "By the way, can you sing a song
# for me?", "I said you play the latest song", "Close Notepad completely." When a sentence is not understood
# as it is, the brain takes these words off and tries once more.
_BEFORE = ("ok|okay|alright|all right|fine|well|so|now|then|and|also|but|achha|accha|acha|theek hai|thik hai|chalo|"
           "arey|arre|suno|listen|dekho|look|ab|toh|haan|yes|yeah|no|by the way|waise|actually|basically|got it|"
           "i said that you|i said you|i said to|i said that|i said|i told you to|i told you|i mean|i meant|"
           "maine kaha tha|maine kaha|maine bola tha|maine bola|just|please|hey|hello|hi|jarvis|"
           "can you|could you|will you|would you|can u|kya tum|kya aap|"
           "i want you to|i need you to|i would like you to|go ahead and|quickly|jaldi se|jaldi")
_LEAD = re.compile(rf"^\W*(?:(?:{_BEFORE})\b[\s,.!?:;-]*)+", re.I)
_AFTER = ("please|plz|for me|mere liye|right now|now|quickly|fast|jaldi se|jaldi|abhi|completely|fully|totally|properly|"
          "entirely|that is opened|that is open|which is opened|which is open|that i opened|jo khula hai|"
          "jo khuli hai|jo khula hua hai|jo abhi khula hai|na|yaar|ok|okay|thank you|thanks|if you can|if possible|"
          "can you|will you|jarvis")
_TRAIL = re.compile(rf"(?:[\s,.!?;:-]+(?:{_AFTER}))+[\s.!?]*$", re.I)
# A second half that only complains or asks: "..., why are you waiting?", "... but you played the old one".
_ASIDE = re.compile(r"[\s,.;!?]+(?:but (?:you|u)\b|lekin (?:tum|tumne|aap|aapne)\b|par (?:tumne|aapne)\b|"
                    r"why (?:are|did|do|dont|arent)\b|kyun\b|kyon\b|what are you waiting\b|kya kar rahe\b).*$", re.I)


def _core(guess):
    """Take the extra words off a sentence: "Ok, now close Notepad completely." -> "close Notepad"."""
    text = _ASIDE.sub("", guess.strip())
    for _ in range(4):
        shorter = _TRAIL.sub("", _LEAD.sub("", text)).strip()
        if shorter == text:
            break
        text = shorter
    return text if _tidy(text) else guess


def plain(text):
    """The bare command in small letters: "Ok, now close Notepad completely." -> "close notepad"."""
    return _tidy(_core(text)) or _tidy(text)


_I_MEAN = re.compile(r"^(.+?) (?:i mean|i meant|mera matlab hai|mera matlab|matlab)(?: only| just| sirf)?(?: the)? (.+)$")


# Answers the brain is not sure about: a name it does not know, or one it only guessed by its sound.
def _unsure(found):
    return found is None or found["do"] in ("unknown app", "close like") \
        or (found["do"] == "app window" and found["app"] is None and found["what"][1] != "Jarvis")


# ---------------------------------------------------------------- "don't ..."
# "Don't close Chrome."  "Mute mat karo."  "Turn the sound down, but do not mute it."  A sentence can also say what
# Jarvis must NOT do. Without this part the key words alone ("close", "mute") would make him do exactly that.
_NOT_LEAD = re.compile(r"^(?:(?:ok|okay|hey|so|and also|and|also|but|par|lekin|magar|now|please|just|no|nahi|nahin|arey|are|"
                       r"abhi|listen|suno|stop|wait|ruko) )*"
                       r"(?:dont you dare|dont ever|dont|do not ever|do not|never ever|never|no need to|you should not|"
                       r"you shouldnt|you must not|you mustnt|you need not|you neednt|you dont have to|you do not have to|"
                       r"i dont want you to|i do not want you to|i didnt say|i did not say|i never said|"
                       r"i didnt ask you to|i did not ask you to|i didnt tell you to|i did not tell you to|not) (?=\S)")
_NOT_HINDI = re.compile(r"\b(?:na|nahi|nahin) (?=(?:karna|karo|kar|kariye|kijiye|karein|karen|kholna|kholo|chalana|chalao|"
                        r"bajana|bajao|lagana|lagao|hatana|hatao|banana|banao|likhna|likho|dena|do)\b)")
# Commands with words of your own in them: there a "not" can simply be one of those words ("type do not disturb").
_OWN_WORDS = {"play", "play latest", "search", "youtube search", "type", "note", "compose", "remind", "say", "make folder",
              "make file", "rename", "set name", "website"}
_NOT_COMMANDS = ("repeat", "sum", "unknown app", "cant draw", "cancel shutdown")


def _without_not(said):
    """ "dont close chrome" -> "close chrome",  "mute mat karo" -> "mute karo".  None when there is no "not" in it."""
    lead = _NOT_LEAD.match(said)
    if lead:
        return said[lead.end():]
    words = said.split()
    if "mat" in words and len(words) > 2:        # Hindi "mat" = "don't": "Chrome band MAT karo"
        return " ".join(word for word in words if word != "mat")
    return _NOT_HINDI.sub("", said) if _NOT_HINDI.search(said) else None


def _refused(guess):
    """Does this sentence tell Jarvis what NOT to do?  Returns the command he must not do, or None."""
    said = _tidy(guess)
    positive = _without_not(said)
    if not positive or positive == said:
        return None
    as_it_is = _think([guess])
    if as_it_is and not _unsure(as_it_is):
        if as_it_is["do"] == "cancel shutdown":
            return None                          # "shutdown mat karo" has its own meaning: stop the shutdown
        if as_it_is["do"] in _OWN_WORDS:         # is the "not" one of the words you want played or written?
            words = _tidy(str(as_it_is["what"])).split()
            if _NOT_LEAD.match(said):            # "Don't Stop Believing chalao": the song's name starts with it
                if words[:1] and words[0] in ("dont", "do", "never", "not", "no"):
                    return None
            elif said.split()[0] in ("play", "type", "write", "search", "google", "note", "say", "remind") \
                    and len([word for word in words if word not in ("mat", "na", "nahi", "nahin", "karo", "karna", "kar")]) >= 2:
                return None                      # "play the song Mat Karo", "type usko mat batana"
    found = think([positive])
    if _unsure(found) or found["do"] in _NOT_COMMANDS or (found["do"] == "talk" and found["what"] not in ("joke", "fact")):
        return None                              # ("don't worry", "never mind": only talk, nothing to leave alone)
    return found


# ---------------------------------------------------------------- step 3: tabs, switches, settings, alarms, keys
# These patterns are checked BEFORE the example sentences: "go to the third tab" must not become "go to the next tab".

_NOT_A_TAB_NAME = {"new", "next", "previous", "last", "other", "others", "this", "that", "the", "closed", "current",
                   "incognito", "another", "all", "all the", "all other", "all the other", "every", "a", "a new", "one",
                   "same", "old", "first", "my"}
_TAB_NUMBER = r"(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|\d+(?:st|nd|rd|th)?|pehle|pahle|" \
              r"pehla|doosre|dusre|doosra|teesre|tisre|teesra|chauthe|chautha|paanchve|panchve|paanchva|aakhri|akhri)"
_GO_WORDS = r"(?:go to|go on|switch to|jump to|move to|open|show|show me|take me to|bring up)"
_WALA = r"(?:wala|wale|wali|vala|vale|waala|waale|ka|ki|ke)"
_KIND = {"wifi": "WiFi", "wi fi": "WiFi", "internet": "WiFi", "net": "WiFi", "wireless": "WiFi", "bluetooth": "Bluetooth",
         "blue tooth": "Bluetooth"}
_RADIO = r"(wifi|wi fi|internet|net|wireless|bluetooth|blue tooth)"
_ON_WORDS = {"on", "enable", "start", "connect", "chalu", "chaalu", "shuru", "jalao"}
_OFF_WORDS = {"off", "disable", "stop", "disconnect", "band", "bandh", "bund"}
_CANT_FLIP = r"(night light|night mode|battery saver|energy saver|airplane mode|aeroplane mode|flight mode|hotspot|" \
             r"mobile hotspot|do not disturb|focus assist)"
_KEY_WORD = {"control": "ctrl", "ctrl": "ctrl", "shift": "shift", "alt": "alt", "windows": "win", "window": "win",
             "win": "win", "enter": "enter", "escape": "esc", "esc": "esc", "tab": "tab", "space": "space",
             "spacebar": "space", "backspace": "backspace", "delete": "delete", "del": "delete", "home": "home",
             "end": "end", "page up": "pageup", "page down": "pagedown", "up": "up", "down": "down", "left": "left",
             "right": "right", "plus": "plus", "minus": "minus", "print screen": "printscreen", "insert": "insert",
             "caps lock": "capslock", **{f"f{n}": f"f{n}" for n in range(1, 13)}}


def _keys_of(words):
    """ "control shift t" -> ("ctrl", "shift", "t"). None when one of the words is not a key."""
    words = re.sub(r"\b(?:plus|and|aur|\+)\b(?= \w)", " ", words)
    words = " ".join(words.replace("+", " ").split())
    found, rest = [], words
    while rest:
        for name in sorted(_KEY_WORD, key=len, reverse=True):          # ("page up" before "up")
            if rest == name or rest.startswith(name + " "):
                found.append(_KEY_WORD[name])
                rest = rest[len(name):].strip()
                break
        else:
            first, _, rest = rest.partition(" ")
            if len(first) == 1 and first.isalnum():
                found.append(first)
            else:
                return None
    return tuple(found) or None


def _clock(text, now=None):
    """ "6 am" -> (6, 0); "7:30 pm" -> (19, 30); "shaam 5 baje" -> (17, 0); "6" -> the next 6 o'clock. None if no time."""
    now = now or datetime.now()
    text = text.replace(".", ":")
    match = re.search(r"\b(\d{1,2})(?:[: ](\d{2}))?\s*(am|pm|a m|p m|o clock|oclock|baje|bje)?\b", text)
    if not match:
        return None
    hour, minute, part = int(match.group(1)), int(match.group(2) or 0), (match.group(3) or "").replace(" ", "")
    if hour > 23 or minute > 59:
        return None
    morning = part == "am" or re.search(r"\b(?:subah|savere|sawere|morning|in the morning)\b", text)
    later = part == "pm" or re.search(r"\b(?:shaam|sham|dopahar|dopehar|raat|evening|night|afternoon|in the evening|"
                                      r"at night|tonight)\b", text)
    if hour <= 12 and (morning or later):
        hour = hour % 12 + (12 if later and not (re.search(r"\braat\b|\bnight\b", text) and hour in (12, 1, 2, 3)) else 0)
    elif hour < 12:                              # no am or pm: the next time the clock shows it
        today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if today <= now:
            hour += 12
            if now.replace(hour=hour % 24, minute=minute, second=0, microsecond=0) <= now:
                hour -= 12                       # (both have passed today: tomorrow morning)
    return hour % 24, minute


def seconds_until(hour, minute, now=None):
    now = now or datetime.now()
    then = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if then <= now:
        then += timedelta(days=1)
    return int((then - now).total_seconds())


def _early(said):
    """Step 3's commands. Returns (do, what) or None."""
    if not said:
        return None
    # ---- "close yourself", "turn yourself off", "khud ko band karo": Jarvis closes (not the laptop!)
    if re.match(r"^(?:(?:you can |please |now |just )?(?:close|exit|quit|stop|end|turn off|switch off|shut down|shut|"
                r"shutdown|power off|band karo|band kar do)(?: yourself| jarvis| your ?self| your window| your program| "
                r"the jarvis| jarvis app| jarvis window)(?: down| off| now| completely| please)*|"
                r"you can (?:close|exit|quit|turn off|shut down|go)(?: now)?(?: please)?|"
                r"(?:turn|switch|shut) (?:yourself|jarvis) (?:off|down)(?: now| please)?|"
                r"(?:khud ko|apne aap ko|apne ko|jarvis ko|jarvis app ko|apni window ko|apni window) "
                r"(?:band|close|bandh) (?:karo|kar do|kar lo|ho jao)|(?:ab |abhi )?(?:tum |aap )?band ho jao(?: ab)?)$", said):
        return "bye", None
    if re.match(r"^(?:open|show)(?: the| windows)? settings(?: app)?$|^settings (?:kholo|khol do|open karo)$", said):
        return "open", "Settings"                # (not "quick settings")
    # ---- find a word on the page you are reading: "find science on this page"
    match = (re.match(r"^(?:find|search|look for|search for|dhundho|dhoondho)(?: the word)? (.+?) (?:on|in) (?:this|the|that) "
                      r"(?:page|website|site|web page|document|file)$", said)
             or re.match(r"^(?:find|search|look) (?:on|in) (?:this|the) (?:page|document) for (?:the word )?(.+)$", said)
             or re.match(r"^(?:is|ye|iss) page (?:par|pe|mein|me) (.+?) (?:dhundho|dhoondho|search karo|find karo)$", said))
    if match:
        return "find on page", match.group(1)
    # ---- the newest file in Downloads
    if re.match(r"^(?:open|show|show me)(?: the| my)? (?:latest|last|newest|recent|most recent) (?:download|downloaded file|"
                r"file i downloaded|downloaded thing)$|^(?:open|show)(?: the)? file (?:that )?i (?:just )?downloaded$|"
                r"^(?:latest|last|nayi|abhi wali) download (?:kholo|dikhao)$", said):
        return "open path", {"name": "newest", "kind": "file", "inside": "downloads", "with": None}
    # ---- temporary files: he does not delete them himself
    if re.match(r"^(?:clean|clear|delete|remove)(?: up)?(?: the| my| all)? (?:temp|temporary|junk) files$|"
                r"^(?:junk|temp|temporary) files? (?:saaf|clean|delete|clear) (?:karo|kar do)$", said):
        return "settings page", ("storagesense", "clean")
    # ---- jump in a video: "skip 30 seconds", "go back 20 seconds", "10 second aage karo"
    match = (re.match(r"^(?:skip|forward|go forward|jump|jump ahead|go ahead|move forward|fast forward)(?: ahead| forward| by)? "
                      r"(\d+) (?:seconds?|secs?)(?: (?:in|of) (?:the|this) video| ahead| forward)?$", said)
             or re.match(r"^(\d+) (?:seconds?|second|sec) (?:aage|age) (?:karo|kar do|jao|badhao)$", said))
    if match:
        return "video jump", int(match.group(1))
    match = (re.match(r"^(?:go back|rewind|back|jump back|move back|skip back)(?: by)? (\d+) (?:seconds?|secs?)"
                      r"(?: (?:in|of) (?:the|this) video)?$", said)
             or re.match(r"^(\d+) (?:seconds?|second|sec) (?:peeche|piche|pichhe) (?:karo|kar do|jao)$", said))
    if match:
        return "video jump", -int(match.group(1))
    # ---- Chrome tabs by number: "go to the third tab", "tab 3", "teesre tab par jao", "close the second tab"
    match = re.match(r"^(?:open|add|make|create|give me)?(?: me)? ?(\d+|two|three|four|five|do|teen|char|chaar|paanch) "
                     r"(?:new |more |naye |nae |aur )?tabs?(?: kholo| khol do| bana do)?$", said)
    if match:
        return "keys", "new tab", min(browser_number(match.group(1)) or 1, 10)
    match = re.match(r"^(?:close|remove|shut)(?: the)? (?:last )?(\d+|two|three|four|five) tabs$", said)
    if match:
        return "keys", "close tab", min(browser_number(match.group(1)) or 1, 10)
    match = (re.match(rf"^(?:{_GO_WORDS} )?(?:the )?{_TAB_NUMBER} tab$", said)
             or re.match(rf"^(?:{_GO_WORDS} )?(?:the )?tab (?:number |no )?(\d+|one|two|three|four|five|six|seven|eight|nine|"
                         rf"ten)(?: (?:par|pe) jao| kholo| dikhao)?$", said)
             or re.match(rf"^{_TAB_NUMBER} tab (?:par|pe|me|mein) (?:jao|chalo|le chalo)$", said)
             or re.match(rf"^{_TAB_NUMBER} tab (?:kholo|dikhao)$", said))
    if match:
        return "tab", ("go number", browser_number(match.group(1)))
    match = (re.match(rf"^(?:close|remove|shut)(?: the)? {_TAB_NUMBER} tab$", said)
             or re.match(r"^(?:close|remove|shut)(?: the)? tab (?:number |no )?(\d+|one|two|three|four|five|six|seven|eight|"
                         r"nine|ten)$", said)
             or re.match(rf"^{_TAB_NUMBER} tab (?:band karo|band kar do|hatao|hata do|close karo)$", said))
    if match:
        return "tab", ("close number", browser_number(match.group(1)))
    # ---- all tabs, the other tabs, which tabs
    if re.match(r"^close (?:all )?(?:the )?other tabs$|^close all (?:the )?other tabs$|^(?:baaki|baki|dusre|doosre|"
                r"baaki ke|baki ke) (?:saare |sare |sab |sabhi )?tabs? band (?:karo|kar do)$", said):
        return "tab", ("close others", None)
    if re.match(r"^close (?:all|all the|every|all my) tabs?$|^(?:saare|sare|sab|sabhi) tabs? band (?:karo|kar do)$", said):
        return "tab", ("close all", None)
    if re.match(r"^(?:which|what) tabs (?:are|r) (?:open|opened)(?: in (?:chrome|the browser))?$|^how many tabs (?:are )?"
                r"(?:open|opened)?$|^(?:kaun se|kaunse|konse|kitne) tabs? (?:khule|open) (?:hain|hai)$", said):
        return "tab", ("list", None)
    # ---- Chrome tabs by name: "go to the YouTube tab", "close the Gmail tab", "YouTube wala tab band karo"
    match = (re.match(rf"^{_GO_WORDS}(?: the| my)? (.+?) tab$", said)
             or re.match(rf"^(.+?) {_WALA} tab (?:par|pe) (?:jao|chalo)$|^(.+?) {_WALA} tab (?:kholo|dikhao)$", said))
    if match:
        name = next(group for group in match.groups() if group)
        if re.fullmatch(_AIM_APPS, name):
            return None                          # ("go to the chrome tab": that is Chrome itself)
        if name not in _NOT_A_TAB_NAME and browser_number(name) is None and len(name.split()) <= 4:
            return "tab", ("go", name)
    match = (re.match(r"^(?:close|remove|shut)(?: the| my| that)? (.+?) tab$", said)
             or re.match(rf"^(.+?) {_WALA} tab (?:band karo|band kar do|hatao|hata do|close karo|close kar do)$", said))
    if match:
        name = re.sub(rf" {_WALA}$", "", match.group(1))       # ("close YouTube wala tab")
        if re.fullmatch(_AIM_APPS, name):
            return "keys", "close tab"           # ("close this tab in Chrome" becomes "close chrome tab")
        if name not in _NOT_A_TAB_NAME and browser_number(name) is None and len(name.split()) <= 4:
            return "tab", ("close", name)
    # ---- Wi-Fi and Bluetooth: "turn off bluetooth", "wifi on karo", "is bluetooth on?"
    match = (re.match(rf"^(?:turn|switch|put) (on|off) (?:the |my )?{_RADIO}$", said)
             or re.match(rf"^(?:turn|switch|put) (?:the |my )?{_RADIO} (on|off)$", said)
             or re.match(rf"^(enable|disable|start|stop|connect|disconnect) (?:the |my )?{_RADIO}$", said)
             or re.match(rf"^{_RADIO} (on|off|chalu|chaalu|shuru|band|bandh|start|stop)(?: karo| kar do| kardo| karna| kar dijiye"
                         r"| kar)?$", said))
    if match:
        state, kind = match.groups() if match.group(1) in _ON_WORDS | _OFF_WORDS else match.groups()[::-1]
        return "radio", (_KIND[kind], state in _ON_WORDS)
    match = re.match(r"^is (?:the |my )?(wifi|wi fi|bluetooth|blue tooth) (?:on|off|working|enabled|chalu)$|"
                     r"^(wifi|wi fi|bluetooth|blue tooth) (?:on|chalu|band) hai(?: kya)?$", said)
    if match:
        return "radio state", _KIND[next(group for group in match.groups() if group)]
    # ---- switches only Windows may flip: open their page instead
    match = (re.match(rf"^(?:turn|switch|put) (?:on|off) (?:the |my )?{_CANT_FLIP}$", said)
             or re.match(rf"^(?:turn|switch|put) (?:the |my )?{_CANT_FLIP} (?:on|off)$", said)
             or re.match(rf"^(?:enable|disable|start|stop) (?:the |my )?{_CANT_FLIP}$", said)
             or re.match(rf"^{_CANT_FLIP} (?:on|off|chalu|band) (?:karo|kar do)$", said))
    if match:
        return "settings page", (switches.page_for(match.group(1)), "switch")
    # ---- Jarvis's own settings, and pages of Windows' Settings app
    if re.match(r"^(?:open |show )?(?:your|jarvis|jarvis s|jarvis ki|apni|tumhari|aapki|teri) settings?(?: page)?"
                r"(?: kholo| dikhao)?$|^(?:open|show) (?:the )?settings of jarvis$", said):
        return "jarvis settings", None
    match = (re.match(r"^(?:open|show|show me|go to)? ?(?:the |my )?(?:windows )?(.+?) settings?(?: page)?"
                      r"(?: kholo| khol do| dikhao| open karo| open kar do)?$", said)
             or re.match(r"^(?:open |show )?(?:the )?settings? (?:for|of) (?:the |my )?(.+)$", said))
    if match and switches.page_for(match.group(1)):
        return "settings page", (switches.page_for(match.group(1)), "open")
    if re.match(r"^(?:change|set|update) (?:the |my )?(?:desktop |laptop |computer )?(?:wallpaper|background)$|"
                r"^(?:wallpaper|background) (?:badlo|change karo|badal do)$", said):
        return "settings page", ("personalization-background", "open")
    if re.match(r"^(?:change|set) (?:the |my )?(?:theme|colou?rs?|accent colou?r)$|^theme (?:badlo|change karo)$", said):
        return "settings page", ("personalization", "open")
    # ---- keys you name: "press control shift t", "alt f4 dabao", "press windows key"
    match = (re.match(r"^(?:press|hit|push)(?: the)? (.+?)(?: keys?| buttons?| together)?$", said)
             or re.match(r"^(.+?)(?: keys?| buttons?)? (?:dabao|daba do|press karo|press kar do)$", said))
    if match:
        keys = _keys_of(match.group(1))
        if keys and (len(keys) > 1 or keys[0] in ("win", "home", "end", "pageup", "pagedown", "printscreen", "insert",
                                                  "capslock") or re.fullmatch(r"f\d+|[a-z0-9]", keys[0])):
            return "press", keys
    # ---- alarms and reminders at a time: "set an alarm for 6 am", "subah 6 baje ka alarm lagao", "wake me up at 7"
    match = (re.match(r"^(?:set |put |keep |make |start )?(?:an |a |the |my |one )?alarm (?:for|at|on) (.+)$", said)
             or re.match(r"^(?:wake me up|wake me|uthana|utha dena) (?:at|by) (.+)$", said)
             or re.match(rf"^(.+?) (?:ka|ki|ke|baje ka|bje ka) alarm (?:lagao|laga do|set karo|set kar do|rakho|rakh do|"
                         r"laga dena|lagana)$", said)
             or re.match(r"^(?:mujhe )?(.+?) (?:baje|bje) (?:utha dena|uthana|jaga dena|jagana)$", said))
    if match:
        time_ = _clock(match.group(1) + (" baje" if re.search(r"baje|bje|utha|jaga", said) and "baje" not in
                                         match.group(1) else ""))
        if time_:
            return "alarm", (seconds_until(*time_), None, time_)
    match = re.match(r"^remind me (?:at|by) (.+?) (?:to|that|about|of) (.+)$", said)
    if match and _clock(match.group(1)):
        time_ = _clock(match.group(1))
        return "alarm", (seconds_until(*time_), match.group(2), time_)
    # ---- the stopwatch
    if re.match(r"^(?:start|begin|switch on|turn on)(?: a| the| my)? stop ?watch$|^stop ?watch (?:chalu|start|shuru|on) "
                r"(?:karo|kar do)$|^stop ?watch$", said):
        return "stopwatch", "start"
    if re.match(r"^(?:stop|end|pause|finish)(?: the| my)? stop ?watch$|^stop ?watch (?:band|stop|roko|ruko|rok do|off) "
                r"(?:karo|kar do)?$|^stop ?watch roko$", said):
        return "stopwatch", "stop"
    if re.match(r"^(?:how much|how long|what) (?:time )?(?:is |on |has |does )*(?:the )?stop ?watch(?: at| shown?| showing|"
                r" say| show)?$|"
                r"^stop ?watch (?:par|pe|mein|me) kitna (?:time|samay) (?:hua|hai)$|^stop ?watch kitna hua$", said):
        return "stopwatch", "check"
    # ---- tomorrow and yesterday: "what day is it tomorrow", "kal kaun sa din hoga", "what was yesterday's date"
    match = (re.match(r"^(?:what|which) (?:day|date) (?:is it|will it be|is|was it|was|will be) (?P<w>tomorrow|yesterday|"
                      r"the day after tomorrow|day after tomorrow|the day before yesterday|day before yesterday)$", said)
             or re.match(r"^(?:what is|what was|whats|tell me) (?P<w>tomorrow|yesterday)s? (?:date|day)$", said)
             or re.match(r"^(?P<w>tomorrow|yesterday) (?:is|was|will be) (?:which|what) (?:day|date)$", said)
             or re.match(r"^(?:what|which) (?:was|is|will be|is it) (?:the )?(?:day|date) (?:of )?(?P<w>tomorrow|yesterday)$",
                         said))
    if match:
        word = match.group("w")
        return "day offset", (2 if "after" in word else -2 if "before" in word else 1 if "tomorrow" in word else -1)
    match = re.match(r"^(kal|parso|parson) (?:kaun sa|kaunsa|konsa|kya|kaun si|konsi) (?:din|date|tarikh|taarikh|tareekh) "
                     r"(hoga|hogi|tha|thi|hai)$", said)
    if match:
        far = 2 if match.group(1) != "kal" else 1
        return "day offset", (-far if match.group(2) in ("tha", "thi") else far)
    # ---- the camera, screen recording, signing out, the microphone, YouTube Shorts
    if re.match(r"^(?:take|click|capture|shoot)(?: me)? (?:a |my |one )?(?:photo|picture|pic|selfie|photograph)(?: of me)?$|"
                r"^(?:meri |ek )?(?:photo|selfie|tasveer|pic) (?:lo|le lo|khicho|kheencho|khinch do|khich do|click karo)$", said):
        return "photo", None
    if re.match(r"^(?:record|start recording)(?: the| my)? screen$|^screen record(?:ing)?(?: karo| kar do| start karo)?$|"
                r"^start (?:a )?screen recording$", said):
        return "record screen", None
    if re.match(r"^(?:sign|log)(?: me)? (?:out|off)$|^(?:sign out|log out|logout|log off) (?:karo|kar do)$", said):
        return "sign out", None
    match = re.match(r"^(mute|unmute|turn off|turn on|switch off|switch on|disable|enable)(?: the| my)? (?:microphone|mic)$|"
                     r"^(?:mic|microphone) (band|off|on|chalu|mute|unmute) (?:karo|kar do)$", said)
    if match:
        return "mic", "on" if (match.group(1) or match.group(2)) in ("unmute", "turn on", "switch on", "enable", "on",
                                                                     "chalu") else "off"
    if re.match(r"^(?:open|show|show me|play)(?: me)?(?: the| some)? (?:youtube )?shorts$|^(?:youtube )?shorts (?:kholo|dikhao|"
                r"chalao)$", said):
        return "website", "youtube.com/shorts"
    return None


def browser_number(word):
    import browser
    return browser.number_of(word)


# "Open YouTube in a new tab": a new tab is how a website opens anyway. "Refresh Chrome", "Chrome mein naya tab kholo":
# go to Chrome first, then press the keys.
_AIM_APPS = r"(google chrome|chrome|microsoft edge|edge|brave|the browser|browser|notepad|file explorer|explorer|terminal)"
_IN_NEW_TAB = re.compile(r"\s+(?:in|on|into) (?:a )?(?:new|another|separate|different) tab$|\s+(?:naye|nae|naya|ek naye|"
                         r"alag) tab (?:mein|me|main)$")


def _aimed(guess):
    said = _tidy(_core(guess))
    if _IN_NEW_TAB.search(said) and re.match(r"^(?:open|search|search for|google|go to|show|play)\b", said):
        return re.sub(r"\s+(?:in|on|into) (?:a )?(?:new|another|separate|different) tab\W*$|\s+(?:naye|nae|naya|ek naye|"
                      r"alag) tab (?:mein|me|main)\W*$", "", guess.strip(), flags=re.I)     # (keeps "google.com" whole)
    match = re.match(r"^(?:restart|relaunch|reopen|reload|band karke kholo|band karke dobara kholo) (?:the )?(.+)$", said)
    if match and match.group(1) not in ("laptop", "computer", "pc", "system", "windows", "the laptop", "my laptop", "device") \
            and apps.find(match.group(1)):
        return f"close {match.group(1)} and then open {match.group(1)}"     # "restart Chrome" (not the laptop!)
    match = (re.match(rf"^(.+?) (?:in|on|of|inside|for|from) (?:the |my )?{_AIM_APPS}(?: app| window| browser)?$", said)
             or re.match(rf"^{_AIM_APPS} (?:mein|me|main|ka|ki|ke|par|pe|wala|wali) (.+)$", said)
             or re.match(rf"^(.+?) {_AIM_APPS}$", said))
    if match:
        key, app = match.groups() if not re.match(_AIM_APPS + "$", match.group(1)) else match.groups()[::-1]
        if key in _KEY_PHRASES:
            app = "chrome" if app in ("browser", "the browser") else app
            return f"go to {app} and {key}"
    return guess


_KEY_PHRASES = {sentence for sentences in KEYS.values() for sentence in sentences}


def think(guesses):
    """Decide what you want from the ears' guesses.

    Returns a small dictionary, for example
        {"do": "open", "what": "YouTube", "heard": "YouTube kholo.", ...}
    or None when the quick brain does not know (then the AI brain is asked).
    """
    guesses = [guess for guess in guesses if guess.strip()]
    if guesses and _refused(guesses[0]):         # "Don't close Chrome": he says okay, and leaves it alone
        return {"do": "talk", "what": "wont", "app": None, "heard": guesses[0]}
    found = _think(guesses)
    if _unsure(found):                           # not understood as it is: try without the extra words
        shorter = [_core(guess) for guess in guesses]
        again = _think(shorter) if shorter != guesses else None
        if again and (found is None or not _unsure(again)):
            again["heard"] = guesses[shorter.index(again["heard"])] if again["heard"] in shorter else guesses[0]
            return again
        match = _I_MEAN.match(_tidy(guesses[0])) if guesses else None
        if match:                                # "Cut everything, I mean only Chrome": you corrected yourself
            verb = next((word for word in match.group(1).split() if word not in _FILL | {"na", "no", "nahi", "nahin"}), "")
            for fixed in (f"{verb} {match.group(2)}", match.group(2)):
                again = _think([fixed])
                if not _unsure(again):
                    return dict(again, heard=guesses[0])
    return found


def _think(guesses):
    """think() for the sentences exactly as they are."""
    if not guesses:
        return None
    if not _tidy(guesses[0]):                    # you only said "Jarvis"
        return {"do": "talk", "what": "there", "app": None, "heard": guesses[0]}
    early = _early(_tidy(guesses[0]))            # (step 3: tabs, switches, settings pages, alarms, key combos ...)
    if early:
        command = {"do": early[0], "what": early[1], "app": None, "heard": guesses[0]}
        if len(early) > 2:                       # "open 3 new tabs"
            command["times"] = early[2]
        return command

    # 1. Compare every guess with every example sentence. Remember the best score of each command.
    best = {}
    compare = SequenceMatcher(autojunk=False)
    seen = set()
    first = _tidy(guesses[0]).split()
    for place, guess in enumerate(guesses):
        said = _tidy(guess)
        if said in seen:                         # two guesses that differ only in commas and dots
            continue
        seen.add(said)
        words = said.split()
        if place and len(words) < len(first) and first[:len(words)] == words:
            continue                             # only the START of the first guess ("minimize" for "minimize Chrome")
        compare.set_seq2(said)
        for example, do, what in _EXAMPLES:
            compare.set_seq1(example)
            if compare.real_quick_ratio() < 0.7 or compare.quick_ratio() < 0.7:
                continue                         # clearly different: don't waste time on it
            score = compare.ratio() - 0.02 * place           # later guesses count a little less
            if score > best.get((do, what), (0, ""))[0] and _no_strange_words(said, example):
                best[(do, what)] = (score, guess)
    ranked = sorted(best.items(), key=lambda item: item[1][0], reverse=True)
    if ranked:
        (do, what), (score, heard) = ranked[0]
        second = ranked[1][1][0] if len(ranked) > 1 else 0
        if score >= SURE_ENOUGH and score - second >= CLEAR_WINNER:
            return {"do": do, "what": what, "app": None, "heard": heard}

    # 2 and 3. Patterns and key words, for the best guesses.
    unknown = None
    for guess in guesses[:4]:
        found = _one_guess(guess, guesses)
        if found and found[0] == "unknown app":
            unknown = unknown or (found, guess)
        elif found:
            return {"do": found[0], "what": found[1], "app": found[2], "heard": guess}
    if unknown:
        return {"do": "unknown app", "what": unknown[0][1], "app": None, "heard": unknown[1]}
    return None


_NOT_STEPS = ("unknown app", "talk", "repeat", "cant draw")
_WHOLE = ("type", "note", "compose")      # in these, "and" belongs to the words you want written down


# ---------------------------------------------------------------- one sentence, several steps
# "Open Chrome for ten seconds and then close it."  "Open Notepad, type hello and press Enter."  "Laugh five times."
# The sentence is cut into parts (at "and", "then", "aur", "phir", at commas, between sentences). Each part is
# understood by itself, but it knows what came BEFORE it - so "it" in "close it" is the Chrome of the first part.
# A part can also carry little extras:  "5 times",  "for 10 seconds" (do it, wait, undo it),  "after 2 minutes".
_CUTS = re.compile(r"\s*[,.;?!]+\s+(?:(?:and then|and also|and after that|and|then|after that|aur phir|aur uske baad|"
                   r"uske baad|iske baad|phir|fir|aur|so)\s+)?|" + _JOINERS.pattern
                   # "minimize Chrome BUT don't close it", "volume kam karo PAR mute mat karna": cut before the "don't"
                   + r"|\s+(?:but|par|lekin|magar)\s+(?=(?:please\s+)?(?:don.?t|do not|never)\b|[^,.;?!]*\bmat\b)", re.I)
# Commands whose words must stay as you said them: there "5 times" or "in 10 minutes" belongs to the words.
_AS_SAID = {"sum", "remind", "type", "note", "compose", "search", "set name", "rename", "make folder", "make file",
            "delete", "move", "delete note", "forget", "count words", "website", "chrome profile", "write again"}
_TIMES_WORDS = {"times", "time", "baar", "bar", "dafa", "martaba"}
_WAIT_WORDS = set("wait ruko ruk jao rukna hold thehro intezaar pause sleep stay".split())
_WAIT_FILL = set("for karo kar please just about around till tak ke liye baad bad later after then uske on".split())
_CHAT = _FILL | _LITTLE | _THIS | set("go ahead do only saying say am im was is are sure yes thanks thank understood "
                                      "understand samjhe samjha what like thats its fine great good nice hmm oh hey "
                                      "listen suno dekho you your me my i a an the of in on and but with these things "
                                      "instead doing".split())
_WRITE_IN = {"ChatGPT", "Gemini", "Claude", "Google Docs", "Word", "WordPad"}     # opened to write in them
_DO_TO_IT = re.compile(r"^(close|shut|exit|quit|kill|cut|end|stop|minimi[sz]e|maximi[sz]e|hide|show|open|reopen|restore|"
                       r"bring back|switch to|go to|go back to)( down| up)? (?:it|that|this|them|that one|this one|the same)\b(.*)$")
_DO_TO_IT_HINDI = re.compile(r"^(?:isko|ise|isse|isey|usko|usse|usey|use|ye|yeh|woh|wo) (.*\b(?:band|bandh|minimize|maximize|"
                             r"bada|badi|chhota|chota|wapas|kholo|khol|hatao|hata|neeche|niche)\b.*)$")
_THEM = re.compile(r"^(close|shut|kill|minimi[sz]e|maximi[sz]e|hide) (?:down )?(?:all of them|them all|all of those|all of these|"
                   r"all three|all 3|all four|all 4|both of them|both|them|those|these|all that|all the apps you opened)$")
# Commands with a free part ("play ...", "type ..."): they would fit ANY words, so a verb is never lent to them.
_FREE = {"play", "play latest", "random song", "search", "youtube search", "type", "note", "compose", "remind", "talk", "say",
         "make folder", "make file", "rename", "move", "delete", "delete all", "set name", "sum", "website", "timer",
         "open path", "click", "double click", "draw", "chrome profile", "shutdown", "restart", "close all"}
_FIRST_ONE = {"the first video", "first video", "the first one", "first one", "the first result", "first result",
              "the first song", "first song", "it", "that", "the video", "that video", "pehla video", "pehli video"}
_BARE_DO = re.compile(r"^(?:(close|shut|exit|quit|kill|minimi[sz]e|maximi[sz]e|hide|reopen|restore)|(?:band|bandh|minimize|maximize|"
                      r"bada|chhota|chota) (?:karo|kar do|kar|kardo|kar dena|kar dijiye|kijiye))$")
# "... and it is named as battery tracker": this part only NAMES the file, it is not a command of its own.
_NAMING_PART = re.compile(rf"(?:(?:it|that|this|which|its|file|folder|the file|the folder|iska|uska|jiska)\b.*?)?\b(?:{_NAMED_AS})\b")
_memo = {}        # what think() said about a part, so that no part is worked out twice


def _thought(text):
    if text not in _memo:
        _memo[text] = think([text])
    found = _memo[text]
    return dict(found) if found else None


def _step(do, what, heard, app=None):
    return {"do": do, "what": what, "app": app, "heard": heard}


def _number_ending(words):
    """The number these words END with, and how many words it takes: ["wait", "twenty", "five"] -> (25, 2)."""
    if not words:
        return None, 0
    last, before = words[-1], words[-2] if len(words) > 1 else ""
    if last.isdigit():
        return int(last), 1
    value = _NUMBERS.get(last)
    if value is None:
        return None, 0
    if value == 100 and (before.isdigit() or before in ("a", "an") or _NUMBERS.get(before, 100) < 100):
        many = int(before) if before.isdigit() else _NUMBERS.get(before, 1)
        return many * 100, 2                     # "two hundred", "a hundred"
    if value < 10 and _NUMBERS.get(before, 0) in range(20, 100, 10):
        return _NUMBERS[before] + value, 2       # "twenty five"
    return value, 1


def _how_many(words):
    """Like _number_ending, but "a minute" and "do baar" count too."""
    number, size = _number_ending(words)
    if number is None and words and words[-1] in ("a", "an", "do"):
        return (2 if words[-1] == "do" else 1), 1
    return number, size


def _just_wait(said):
    """ "wait 5 seconds", "das second ruko", "after two minutes": how many seconds? None if it is something else."""
    words = said.split()
    rest = [word for word in words if word not in _WAIT_WORDS | _WAIT_FILL]
    waiting = _WAIT_WORDS & set(words) or words[0] in ("after", "uske") or words[-1] in ("baad", "bad", "later")
    if not waiting or not rest or rest[-1] not in _UNITS:
        return None
    number, size = _how_many(rest[:-1])
    return number * _UNITS[rest[-1]] if number and size == len(rest) - 1 else None


def _extras(said, only_hold=False):
    """Take "5 times", "for 10 seconds" and "after 2 minutes" out of a command.

    Returns (the rest of the sentence, how many times, seconds to keep it, seconds to wait first).
    """
    words, times, hold, delay = said.split(), None, None, None
    for place, word in enumerate(words):         # "for ten seconds", "das second ke liye";  "after 5 minutes", "5 minute baad"
        number, size = _how_many(words[:place]) if word in _UNITS else (None, 0)
        if not number:
            continue
        start, end = place - size, place + 1
        before, after = (words[start - 1] if start else ""), words[end:end + 2]
        kind = "hold" if before == "for" else "delay" if before in ("after", "in") else None
        start -= 1 if kind else 0
        if after[:2] == ["ke", "liye"] or after[:1] == ["tak"]:
            kind, end = "hold", end + len(after[:2] if after[0] == "ke" else after[:1])
        elif after[:2] in (["ke", "baad"], ["ke", "bad"]) or after[:1] in (["baad"], ["bad"], ["later"]):
            kind, end = "delay", end + (2 if after[0] == "ke" else 1)
        if kind == "delay" and end < len(words) and words[end] in ("mein", "me"):
            end += 1
        if kind == "hold" or (kind == "delay" and not only_hold):
            hold, delay = (number * _UNITS[word], None) if kind == "hold" else (None, number * _UNITS[word])
            words = words[:start] + words[end:]
            break
    for place, word in enumerate(words):         # "5 times", "do baar", "twice"
        if only_hold:
            break
        if word in ("twice", "thrice"):
            times, words = (2 if word == "twice" else 3), words[:place] + words[place + 1:]
            break
        number, size = _how_many(words[:place]) if word in _TIMES_WORDS else (None, 0)
        following = words[place + 1] if place + 1 < len(words) else ""
        if number and not (following.isdigit() or following in _NUMBERS):        # (not the sum "5 times 3")
            times, words = number, words[:place - size] + words[place + 1:]
            break
    return " ".join(words), times, hold, delay


def _named_by(command):
    """The app a command was about. It is what "it" means in the next part of the sentence."""
    do, what = command.get("was") or command["do"], command["what"]      # ("was": a command he was told NOT to do)
    if do in ("open", "open new", "close"):
        return what
    if do == "app window" and what[1] != "Jarvis":
        return what[1]
    return "Chrome" if do == "chrome profile" else None


def _it_means(said, previous):
    """ "close it", just after "open Chrome": put the name in the place of "it"."""
    name = _named_by(previous) if previous else None
    if not name:
        return said
    match = _DO_TO_IT.match(said)
    if match:
        return f"{match.group(1)}{match.group(2) or ''} {name.lower()}{match.group(3)}"
    match = _DO_TO_IT_HINDI.match(said)
    if match:
        return f"{name.lower()} ko {match.group(1)}"
    match = _BARE_DO.match(said)                 # "... aur 5 second baad BAND KAR DO": the same app is meant
    if match:
        return f"{said} {name.lower()}" if match.group(1) else f"{name.lower()} ko {said}"
    return said


def _in_context(command, previous):
    """A command that means something else after the command before it."""
    if previous is None:
        return command
    opened = _named_by(previous) if previous["do"] in ("open", "open new", "app window", "chrome profile") else None
    if command["do"] == "search" and opened == "YouTube":
        return dict(command, do="youtube search")            # "open YouTube and search for cats": search ON YouTube
    if command["do"] == "play" and command["what"] in _FIRST_ONE and previous["do"] == "youtube search":
        return dict(command, what=previous["what"])          # "... and play the first video": of that search
    if command["do"] == "compose" and command["what"][2] is None and opened in _WRITE_IN:
        return dict(command, what=(*command["what"][:2], "here"))    # "open ChatGPT and write a question": in ChatGPT
    if command["do"] == "open path" and command["what"]["name"] and not command["what"]["inside"]:
        if previous["do"] == "open path" and previous["what"]["kind"] != "file":
            return dict(command, what=dict(command["what"], inside="<that>"))    # "... and open report": in THAT folder
        place = str((previous["app"] or {}).get("open", "")).lower() if previous["do"] in ("open", "open new") else ""
        if place.startswith("shell:") and "appsfolder" not in place:             # "open Downloads and open the report"
            return dict(command, what=dict(command["what"], inside=previous["what"].lower()))
    return command


def _undo(command, heard):
    """ "Open Chrome FOR ten seconds": what has to happen when the time is over."""
    do, what, app = command["do"], command["what"], command["app"]
    if do in ("open", "open new") and app:
        return [_step("close", what, heard, app)]
    if do == "chrome profile" and apps.find("chrome"):
        chrome = apps.find("chrome")
        return [_step("close", chrome[0], heard, chrome[1])]
    if do == "app window" and what[0] == "minimize" and app:
        return [_step("app window", ("front", what[1], what[2]), heard, app)]
    if do in ("play", "play latest", "random song"):
        return [_step("stop music", None, heard)]
    if do == "mute":
        return [_step("unmute", None, heard)]
    if do == "show desktop":
        return [_step("restore all", None, heard)]
    if do == "website":
        return [_step("keys", "close tab", heard)]
    return []


def _part(text, before, alone=False):
    """Understand ONE part of a sentence. before = the commands of the parts before it.

    Returns its commands (mostly one; none at all for empty talk like "ok, go ahead"), or None if not understood.
    """
    text = text.strip(" \t,.;:!?")
    said = plain(text)
    if not said:
        return None if alone else []
    previous = next((command for command in reversed(before) if command["do"] != "wait"), None)
    not_this = None if alone else _refused(text)
    if not_this:                                 # "..., but DO NOT mute it": this part is not done. (It stays in the
        return [dict(not_this, do="not", was=not_this["do"], heard=text)]        # list, so a later "it" knows the app.)
    if previous and previous["do"] == "not" and len(said.split()) <= 3 and _unsure(_thought(text)):
        return []                                # "don't close Chrome AND NOTEPAD": the "don't" goes on
    seconds = _just_wait(said)
    if seconds:
        return [_step("wait", seconds, text)]
    them = _THEM.match(said)                     # "open Chrome, Notepad and Paint, then close ALL OF THEM"
    opened = [command["what"] for command in before if command["do"] in ("open", "open new") and command["app"]]
    if them and opened:
        each = [_thought(f"{them.group(1)} {name.lower()}") for name in dict.fromkeys(opened)]
        if not any(_unsure(command) for command in each):
            return [dict(command, heard=text) for command in each]
    whole = _thought(text)
    sure = not _unsure(whole)
    as_said = sure and (whole["do"] in _AS_SAID or (whole["do"] == "timer" and _has(said.split(), "timer alarm")))
    if as_said and whole["do"] == "type":        # "type hello 5 times": the words "5 times" are not typed
        shorter, times = _extras(said)[:2]
        again = _thought(shorter) if times and times > 1 and shorter != said else None
        if again and again["do"] == "type" and again["what"] and len(again["what"].split()) <= 4:
            return [_in_context(dict(again, heard=text, times=times), previous)]
    if as_said:
        one_word = whole["do"] == "note" and not alone and whole["what"] and len(whole["what"].split()) < 2
        return None if whole["do"] in _NOT_STEPS or one_word else [_in_context(whole, previous)]     # ("note band": a mishearing)
    rest, times, hold, delay = _extras(said, only_hold=sure and whole["do"] in ("play", "play latest"))
    meant = _it_means(rest, previous)
    if meant == rest and previous and previous["do"] in ("type", "keys") and _DO_TO_IT_HINDI.match(rest):
        # "Notepad kholo, usme hello likho aur phir USE bada kar do": "use" is the Notepad, two parts back
        meant = _it_means(rest, next((step for step in reversed(before) if step["do"] not in ("type", "keys", "wait")), None))
    command = whole if meant == said else _thought(meant)
    if _unsure(command) and sure:
        command, times, hold, delay = whole, None, None, None        # without the extras it made less sense
    if _unsure(command) and command and command["do"] == "unknown app" and apps.find_like(command["what"]):
        like = apps.find_like(command["what"])               # "open noted": it SOUNDS like Notepad
        command = _step("open", like[0], text, like[1])
    empty = all(word in _CHAT for word in said.split()) or re.match(r"(?:dont|do not|not|never|mat|no need)\b", said)
    if _unsure(command) and previous and not empty:
        if previous["do"] in ("open", "open new") and previous["what"] == "Paint" and draw.find(_tidy(meant)):
            command = _step("draw", draw.find(_tidy(meant)), text)           # "open Paint and a rocket": a picture
        lead = plain(previous["heard"]).split()              # "close Chrome and Notepad": the same verb is meant
        leads = [previous["lead"]] if previous.get("lead") else [lead[:size] for size in (1, 2, 3) if len(lead) > size]
        for verb in leads if _unsure(command) and len(meant.split()) <= 4 else []:
            carried = _thought(" ".join(verb) + " " + meant)
            if not _unsure(carried) and carried["do"] not in _FREE and carried["do"] not in _NOT_STEPS:
                command = dict(carried, lead=verb)
                break
    if _unsure(command) or command["do"] in _NOT_STEPS[:1] + _NOT_STEPS[3:] \
            or (command["do"] == "repeat" and not alone) or (command["do"] == "talk" and len(said.split()) < 3):
        return [] if empty and not alone and len(said.split()) <= 14 else None
    if command["do"] == "bye" and previous and previous["do"] in _WHOLE:
        return None                              # "type hello and goodbye": the goodbye is for the page, not for Jarvis
    command = _in_context(dict(command, heard=text), previous)
    if times and times > 1:
        command["times"] = times
    found = ([_step("wait", delay, text)] if delay else []) + [command]
    if hold:
        found += [_step("wait", hold, text)] + [dict(step, auto=True) for step in _undo(command, text)]
    return found


def website_in(text):
    """The web address in a sentence ("open cricbuzz dot com in Chrome" -> "cricbuzz.com"), or None."""
    site = _WEBSITE.search(re.sub(r"\s+dot\s+", ".", text.lower()))
    return site.group(1) if site else None


def _borrowed(head, rest):
    """ "Chrome aur Notepad band karo": the first name has no verb of its own. It borrows the one at the end."""
    name, tail = plain(head), plain(_CUTS.split(rest)[0]).split()
    if not name or len(name.split()) > 3:
        return None
    for size in (1, 2, 3):
        found = _thought(f"{name} {' '.join(tail[-size:])}") if len(tail) > size else None
        if not _unsure(found) and found["do"] in ("open", "open new", "close", "app window"):
            return [dict(found, heard=head.strip())]
    return None


def _split(text, before, depth=0):
    """Cut a sentence into parts and understand each one. Returns all the commands, or None."""
    cuts = list(_CUTS.finditer(text))[:8] if depth < 7 else []
    second_best = None
    for cut in cuts:
        first = _part(text[:cut.start()], before)
        if first is None:
            first = _borrowed(text[:cut.start()], text[cut.end():])
        if first is None:
            continue                             # this "and" is inside a name ("rock and roll"): try the next one
        rest = _split(text[cut.end():], before + first, depth + 1)
        if rest is not None:
            return first + rest
        if second_best is None and first and re.search(r"[.?!]", cut.group()) and before + first:
            # A whole SENTENCE at the end that is not a command of the quick brain: do the first part,
            # and hand that last sentence to the AI brain afterwards.
            second_best = first[:-1] + [dict(first[-1], then=text[cut.end():].strip())]
    return second_best if second_best is not None else _part(text, before, alone=not before and depth == 0)


def _tidy_up(commands):
    """The last look at a list of steps."""
    commands = [command for command in commands if command["do"] != "not"]       # (what he was told NOT to do)
    kept = []
    for place, command in enumerate(commands):
        following = commands[place + 1] if place + 1 < len(commands) else None
        closing = following is not None and not following.get("auto") and (
            following["do"] in ("close", "close like", "close all", "stop music", "stop")
            or following["do"] in ("window", "keys") and following["what"] in ("close", "close tab"))
        again = kept and kept[-1]["do"] == "chrome profile" and command["do"] in ("open", "open new") \
            and command["what"] == "Chrome"                  # "open Chrome with Papa's profile, open THAT Chrome"
        played = command["do"] == "youtube search" and following is not None and following["do"] == "play" \
            and following["what"] == command["what"]         # "search YouTube for X and play the first video": just play X
        place_of = str((following["app"] or {}).get("open", "")).lower() if following is not None \
            and following["do"] in ("open", "open new", "app window") else ""
        folder = command["do"] in ("open", "open new") and command["what"] == "File Explorer" and following is not None and (
            (following["do"] == "open path" and following["what"]["kind"] == "folder" and not following["what"]["with"])
            or (place_of.startswith("shell:") and "appsfolder" not in place_of
                                               and (following["do"] != "app window" or following["what"][0] == "front")))
        # ("open File Explorer and go to Downloads": the Downloads window IS the File Explorer, so one window is enough)
        if not (command.get("auto") and closing) and not again and not played and not folder:   # "open it for 5 seconds AND CLOSE IT": once
            kept.append(command)
    return _for_typing(kept[:8])


def steps(guesses):
    """Split "open notepad and type hello" into two commands.

    Returns the list of commands, or None when the sentence is ONE plain command (or
    not understood). It only splits when EVERY part is a command the quick brain
    knows, so "play rock and roll" stays one song.
    """
    _memo.clear()
    text = _core(guesses[0]) if guesses else ""
    cuts = list(_CUTS.finditer(text))
    whole = _thought(text) if cuts else None
    if whole and whole["do"] in _WHOLE:
        # The "and" is probably part of what you want written. Only two clear cases are split:
        first, rest = _part(text[:cuts[0].start()], []), text[cuts[0].end():]
        if first and len(first) == 1 and first[0]["do"] in ("open", "open new"):     # "notepad kholo aur hello world likho"
            others = steps([rest]) or [think([rest])]
            if others[0] and others[0]["do"] not in _NOT_STEPS:
                return _tidy_up([first[0], _in_context(others[0], first[0])] + others[1:])
        start, end = think([text[:cuts[-1].start()]]), think([text[cuts[-1].end():]])
        if whole["do"] == "type" and start and start["do"] == "type" and end and end["do"] == "keys" \
                and (end["what"] in ("enter", "save") or any(re.match(way, _tidy(end["heard"])) for way in PRESS_WAYS)):
            return [start, end]                              # "type hello and press enter"
        return None
    if whole and whole["do"] == "open path" and any(_NAMING_PART.match(_tidy(piece)) for piece in _CUTS.split(text)):
        return None                              # "open the file in my AI folder, AND IT IS NAMED report": one command
    found = _split(text, [])
    if found and all(command["do"] == "not" for command in found):
        return [_step("talk", "wont", guesses[0])]           # "don't close Chrome and Notepad": he leaves them alone
    if found and any(command["do"] == "not" for command in found):
        found = [command for command in found if command["do"] != "not"]
        if len(found) == 1 and not found[0].get("times"):
            return _tidy_up(found)                           # "turn it down, but do not mute it": only the first part
    if not found or all(command["do"] == "talk" for command in found):
        return None                              # (only chatting: think() or the AI brain answers the whole sentence)
    if len(found) == 1 and not found[0].get("times") and not found[0].get("then"):
        # One plain command: think() looks at it, with all the ears' guesses. (But if the whole sentence makes
        # no sense and one part of it does - "open Chrome, ok, go ahead" - that part is the command.)
        return found if (cuts and _unsure(whole)) or found[0]["do"] == "wait" else None
    return _tidy_up(found)


def _for_typing(commands):
    """ "Open Notepad and type hello": typing needs an empty page, so Jarvis really opens a NEW Notepad."""
    if commands[0]["do"] == "open" and any(command["do"] == "type" for command in commands[1:]):
        commands[0] = dict(commands[0], do="open new")
    # "Open Notepad and write a paragraph": the writing opens its own empty Notepad page, so one opening is enough.
    if len(commands) > 1 and commands[0]["do"] in ("open", "open new") and commands[0]["what"] == "Notepad" \
            and commands[1]["do"] == "compose" and commands[1]["what"][2] is None:
        commands = commands[1:]
    return commands


# "Type hello in Notepad", "Notepad mein hello likho": the words go INTO that app (it is brought up, or opened first).
_EDITORS = r"(notepad|note pad|wordpad|word pad|microsoft word|ms word|word|sticky notes?)"
_TYPE_INTO = [re.compile(r"^(?:type|type out|type down|write|write down|likho)[\s,:]+(.+?) (?:in|into|on|inside) (?:the |a |my )?"
                         + _EDITORS + r"(?: app| window| file)?$"),
              re.compile(r"^(?:the )?" + _EDITORS + r"(?: app| window| file)? (?:mein|me|main|par|pe|ke andar) (.+?) "
                         r"(?:type karo|type kar do|type kar|type kardo|likho|likh do|likh dijiye|likhna|likh dena)$")]


def _type_into(guess):
    said = _tidy(_core(guess))
    for place, way in enumerate(_TYPE_INTO):
        match = way.match(said)
        if match:
            words, app = match.groups() if place == 0 else match.groups()[::-1]
            if re.fullmatch(r"(?:it|that|this|the same|the same thing|wahi|usko|isko|ise|use)(?: again| too| also| bhi)?",
                            words):
                return guess                     # ("write it in Notepad": the text he wrote last, see "write again")
            if re.search(rf"\b(?:{_WRITINGS})\b", words) or not apps.find(app):
                return guess                     # ("write an essay in Notepad": the AI brain writes it; no Word here)
            return f"go to {app} and type {words}"
    return guess


def _play_it(guess):
    """ "Search the newest Carpetman video and put it on" is read as "play the newest Carpetman video"."""
    said = _tidy(_core(guess))
    match = _FIND_AND_PLAY.match(said) or _FIND_AND_PLAY_2.match(said)
    if match:
        return "play " + match.group(1)
    match = _FIND_AND_OPEN.match(said)           # "find my homework folder and open it" -> "open homework folder"
    return "open " + match.group(1) + match.group(2) if match else guess


# ---------------------------------------------------------------- "look at my screen"
# Sentences that ask Jarvis to LOOK: he takes one picture of the screen and shows it to the AI brain together with
# your whole sentence (see eyes.py and chat.see). They are found here, before anything else, so that
# "look at my screen and tell me the answer" stays ONE question and is not cut in two at the "and".
_SEE_THING = (r"(?:question|sawal|sawaal|prashn|problem|sum|equation|error|picture|photo|image|diagram|graph|chart|page|website|"
          r"video|paragraph|passage|sentence|word|line|message|code|map|table|puzzle|quiz)")
_SEE_ASKING = (r"(?:what|which|why|how|explain|solve|answer|meaning|mean|means|describe|translate|summar\w+|tell me|help me|"
           r"understand|about|matlab|samjha\w*|bata\w*|jawab|hal|kya|kyun|kaise)")
_SEE_WAYS = [re.compile(way) for way in (
    # "look at my screen", "can you see my screen", "read the screen", "check what is on my display"
    r"\b(?:look|looking|see|seeing|watch|check|read|view|observe|study|scan)\b.*\b(?:screen|display|monitor)\b",
    # "what is on my screen?", "explain the question on my screen"
    r"\b(?:what|whats|which|who|why|how|where|explain|tell|solve|answer|describe|translate|summar\w+|meaning|help)\b.*"
    r"\b(?:on|in) (?:my|the|this) (?:screen|display|monitor)\b",
    r"\b(?:on|in) (?:my|the|this) (?:screen|display|monitor)\b.*"
    r"\b(?:what|which|who|why|how|explain|tell|solve|answer|describe|translate|summar\w+|meaning|help)\b",
    # Hindi: "screen par kya hai", "meri screen dekho", "screen dekh kar batao"
    r"\b(?:screen|display) (?:par|pe|mein|me|ko|ki taraf)\b.*\b(?:kya|kaun|kaise|kyun|dekh\w*|padh\w*|bata\w*|samjha\w*|likha|"
    r"jawab|hal)\b",
    r"\bscreen (?:dekh\w*|padh\w*)\b",
    # pointing at something: "look at this", "see this and tell me", "ye dekho", "isko dekh kar batao"
    r"^(?:just |now |ab |ek baar )*(?:look|have a look|take a look)(?: at)? (?:this|that|here|it)\b",
    r"^(?:just |now )*see (?:this|that|here)\b",
    r"^(?:ab |ek baar )*(?:ye|yeh|ise|isko|isse|idhar|yahan) (?:to )?dekh\w*\b",
    r"^(?:dekho|dekhiye|dekhna|dekh) (?:ye|yeh|isko|ise|idhar|yahan|to)\b",
    # "what is this?", "what does this say?", "what am I looking at?", "ye kya hai?", "yahan kya likha hai?"
    # (also "what's that?" and "tell me what's this": you point at it with the mouse)
    r"^(?:so |and |ok |okay |now |please |jarvis |can you |could you |tell me |batao )*(?:what is|whats|what s) (?:this|that)"
    r"(?: here| there| thing| called)?$",
    r"^what (?:does|do) this (?:say|mean|show)\b",
    # only a pointing word: "explain this", "solve this for me", "isko samjhao", "iska matlab kya hai", "wo kya hai"
    r"^(?:so |and |ok |okay |now |please |jarvis |can you |could you )*(?:explain|solve|translate|summari[sz]e|describe) this"
    r"(?: to me| for me| please| in simple words| in hindi| in english)*$",
    r"^(?:ab |zara )*(?:isko|ise|isse|ye|yeh) (?:samjha\w*|hal kar\w*|solve kar\w*|explain kar\w*)\b",
    r"^(?:ab |zara )*(?:iska|iski|iske) (?:matlab|meaning|jawab|answer|arth)\b",
    r"^(?:wo|woh) kya hai$",
    r"^(?:so |and |ok |okay |now |tell me |batao )*(?:who is|whos|who s) (?:this|that)(?: person| man| woman| boy| girl)?$",
    r"^(?:ye|yeh|wo|woh) kaun hai$",
    # (not "what is OPEN right now": that asks for the list of open apps, which he knows without looking)
    r"^(?:what is|whats|what s) (?:written|shown|showing|happening|going on) (?:here|on|in|right now)\b",
    r"^what am i (?:looking at|seeing|watching|reading)\b",
    r"^(?:ye|yeh|yahan|idhar|ismein|isme|is mein) kya (?:hai|likha hai|likha hua hai|ho raha hai|dikh raha hai|chal raha hai)\b",
    # "explain this question", "what is the answer of this question", "what does this error mean", "ye error kya hai"
    r"\b" + _SEE_ASKING + r"\b.*\b(?:this|ye|yeh) " + _SEE_THING + r"\b",
    r"\b(?:this|ye|yeh) " + _SEE_THING + r"\b.*\b" + _SEE_ASKING + r"\b",
    # "some message just popped up in front of me, what does it want?": something appeared, and you ask about it
    r"^(?=.*\b(?:popped up|pops up|pop up|popup|came up|showed up|appeared|aa gaya|aa gayi|khul gaya|khul gayi)\b)"
    r"(?=.*\b(?:what|whats|why|how|explain|tell|mean|means|kya|kyun|kyon|batao|matlab)\b)"
    r"(?=.*\b(?:in front of me|screen|display|here|saamne|samne|yahan|yaha)\b)",
    # Hindi "is sawal ka jawab batao" (only with ka/ki/ko... behind it: "what IS ERROR 404" is not pointing at anything)
    r"\b(?:is|iss) " + _SEE_THING + r" (?:ka|ki|ke|ko|mein|me|par|pe|se)\b",
)]
# ...but not these: they are other commands that happen to have the word "screen" or "this page" in them.
_SEE_NOT = re.compile(r"\b(?:screenshot|screen ?shots?|brightness|bright\w*|dim\w*|dark\w*|lock\w*|record\w*|saver|wallpaper|"
                      r"resolution|full ?screen|split ?screen|touch ?screen|screen ?time|rotate|share|sharing)\b|"
                      # "I can't see anything on the screen" is a complaint (too dark?), not a wish to look
                      r"\b(?:cant|cannot|can not|couldnt|could not|unable to|not able to|nahi|nahin) "
                      r"(?:even )?(?:see|read|dekh\w*|dikh\w*|padh\w*)\b|\b(?:dikh|dikhai) nahin? \w+\b")
_SEE_JOBS = set("open close play pause stop draw make create delete remove type write likho search google save copy paste "
                "send minimize maximize rename move print scroll click press take set remind note remember kholo band "
                "chalao bajao banao hatao".split())


def sees(guess):
    """Is this sentence a wish to LOOK at the screen ("what is on my screen?", "explain this question")?"""
    whole = _tidy(guess)
    said = _tidy(_core(guess)) or whole          # (without extra words like "ok, now ...")
    words = said.split()
    if not words or len(words) > 45 or words[0] in _SEE_JOBS or _SEE_NOT.search(whole):
        return False
    # (Both forms are tried: taking the extra words off also takes a "look" off the front of "look at my screen".)
    return any(way.search(said) or way.search(whole) for way in _SEE_WAYS)


def plan(guesses):
    """From the ears' guesses to the list of commands to do (mostly one). None if the quick brain does not know.

    The ears' first guess counts most. But when it makes no sense and a later guess does
    ("open notepad and LETTER paragraph" / "open notepad and WRITE A paragraph"), the later guess is taken.
    """
    guesses = [guess for guess in guesses if guess.strip()]
    if not guesses:
        return None
    if sees(guesses[0]):                         # "look at my screen and tell me ...": the whole sentence is the question
        return [{"do": "see", "what": guesses[0].strip(), "app": None, "heard": guesses[0]}]
    yours = {}                                   # (the sentences as you said them, for the diary)
    for place, guess in enumerate(guesses):
        guesses[place] = _aimed(_type_into(_play_it(guess)))
        yours[guesses[place]] = guess
    commands = _plan(guesses)
    for command in commands or []:
        command["heard"] = yours.get(command["heard"], command["heard"])
    return commands


def _plan(guesses):
    several = steps(guesses[:1])                 # "open notepad and type hello" is two commands
    if several:
        return several
    command = think(guesses)
    if not _unsure(command):
        return [command]
    for guess in guesses[1:4]:                   # the first guess made no sense: does another one, as two commands?
        several = steps([guess])
        if several:
            return several
    return [command] if command else None


# Words a finished sentence does not end with. ("Open Notepad and ..." - you are surely still thinking.)
_JOINING = set("and aur then phir fir also or ya but lekin".split())
_HANGING = set("to the a an ko ka ki ke par pe mein me for of called named with about my mera meri from se is".split())
# Commands with a free part at the end ("play ...", "type ..."): you may still be adding to them after a pause.
_OPEN_ENDED = {"play", "play latest", "type", "note", "compose", "search", "remind", "make folder", "make file", "rename",
               "move", "delete", "click", "double click", "set name", "website", "talk", "sum", "timer", "open path",
               "chrome profile", "youtube search"}


def judge(guesses):
    """Helps the ears decide when you have finished talking. They ask this while you are silent for a moment.

    "more" = the sentence is clearly not finished (wait longer),  "done" = a complete command (no need to wait long),
    None = can't tell.
    """
    words = _tidy(guesses[0]).split() if guesses else []
    if not words:
        return None
    if words[-1] in _JOINING:
        return "more"
    if sees(guesses[0]):                         # "look at my screen ..." - and maybe a question is still coming
        return None
    command = think(guesses[:2])
    if not _unsure(command) and command["do"] not in _OPEN_ENDED:
        return "done"
    if words[-1] in _HANGING and (command is None or command["do"] in _OPEN_ENDED):
        return "more"
    return None


def yes_or_no(guesses):
    """Did you say yes or no? Returns True, False, or None if it was neither."""
    for guess in guesses[:3]:
        words = set(_tidy(guess).split())
        if words & _NO:        # "no" wins: when in doubt, Jarvis does NOT do the risky thing
            return False
        if words & _YES:
            return True
    return None
