"""Jarvis's MUSIC PLAYER: finds a video on YouTube and plays it.

How it works, step by step:
  1. Jarvis asks YouTube's search page for your words (this part needs internet)
     and reads the list of videos out of the page: their names and lengths.
  2. He opens the chosen video in a small Chrome window of its own, WITHOUT
     tabs and address bar. That window is Jarvis's player. Because it is his
     own window, he can close it or swap the video when you ask for another.
  3. Windows has "media controls" (the same thing the play/pause key on a
     keyboard uses). Through them Jarvis can pause and resume, and he can check
     whether something is playing - so he can hush the music while you talk.
"""
import asyncio
import collections
import json
import os
import random
import re
import subprocess
import time
import urllib.request
import winreg
from urllib.parse import quote_plus

import adskip
import hands

# Searches for "play a random song". Change these to the music YOU like!
RANDOM_SEARCHES = ["latest bollywood songs", "arijit singh hit songs", "top hindi songs this week",
                   "trending songs india", "bollywood party songs", "new punjabi songs",
                   "shreya ghoshal hit songs", "ar rahman hit songs", "90s bollywood hit songs",
                   "english pop hits", "hindi lofi songs"]

try:    # the bridge to Windows' media controls (a small extra package)
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as _Manager
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as _Status
except ImportError:
    _Manager = None

_current = None                              # the video in Jarvis's player right now
_queue = []                                  # videos waiting for "next song"
_played = collections.deque(maxlen=40)       # videos played lately, so random songs don't repeat soon
_hushed = False                              # did Jarvis pause the music to listen to you?
_pressed_play = 0.0                          # when Jarvis last pressed "play" (the time in seconds)


def _chrome():
    """Where is Chrome installed? Windows keeps a list of programs in its 'registry'."""
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            return winreg.QueryValue(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe")
        except OSError:
            pass
    return None


# ---------------------------------------------------------------- finding videos

def _seconds(length):
    """ "4:22" -> 262 seconds,  "1:00:52" -> 3652 seconds."""
    total = 0
    for part in length.split(":"):
        total = total * 60 + int(part) if part.isdigit() else total
    return total


_DAYS = {"second": 0, "sec": 0, "s": 0, "minute": 0, "min": 0, "m": 0, "hour": 0, "hr": 0, "h": 0, "day": 1, "d": 1,
         "week": 7, "wk": 7, "w": 7, "month": 30, "mo": 30, "year": 365, "yr": 365, "y": 365}


def _age(text):
    """ "2 years ago" -> 730 days,  "1mo ago" -> 30 days,  "Streamed 3w ago" -> 21 days. None if YouTube did not say."""
    found = re.search(r"(\d+)\s*(second|sec|minute|min|hour|hr|day|week|wk|month|mo|year|yr|s|m|h|d|w|y)s?\s+ago",
                      text or "")
    return int(found.group(1)) * _DAYS[found.group(2)] if found else None


def how_old(video):
    """How old a video is, in words for both languages: ("two years ago", "two साल पहले"). None if not known."""
    days = video.get("days")
    if days is None:
        return None
    for size, one, many, hindi in ((365, "year", "years", "साल"), (30, "month", "months", "महीने"),
                                   (7, "week", "weeks", "हफ़्ते"), (1, "day", "days", "दिन")):
        if days >= size:
            count = days // size
            return (f"{hands.in_words(count)} {one if count == 1 else many} ago",
                    f"{hands.in_words(count)} {hindi} पहले")
    return "today", "आज ही"


def find_videos(query):
    """Search YouTube. Returns a list of videos: {"id", "title", "seconds", "days", "channel"}.

    "days" is how old the video is (None if YouTube did not say). Empty list if there is no internet.
    """
    address = "https://www.youtube.com/results?search_query=" + quote_plus(query)
    request = urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.9"})
    try:
        page = urllib.request.urlopen(request, timeout=10).read().decode("utf-8", "replace")
    except OSError:
        return []
    # Inside the page is one big block of data about the results.
    block = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not block:
        return []
    videos = []

    def look(thing):                             # walk through the whole block and collect the videos
        if isinstance(thing, dict):
            video = thing.get("videoRenderer")
            if video and "videoId" in video and "lengthText" in video:      # no length = a live stream
                title = "".join(piece.get("text", "") for piece in video.get("title", {}).get("runs", []))
                channel = "".join(piece.get("text", "") for piece in video.get("ownerText", {}).get("runs", []))
                videos.append({"id": video["videoId"], "title": title, "channel": channel,
                               "seconds": _seconds(video["lengthText"].get("simpleText", "")),
                               "days": _age(video.get("publishedTimeText", {}).get("simpleText", ""))})
            for value in thing.values():
                look(value)
        elif isinstance(thing, list):
            for value in thing:
                look(value)

    try:
        look(json.loads(block.group(1)))
    except ValueError:
        return []
    return videos


def short_title(video):
    """ "Kesariya - Brahmastra | Ranbir Kapoor | Pritam (Lyrics)"  ->  "Kesariya - Brahmastra"."""
    title = re.sub(r"[\(\[].*?[\)\]]", "", video["title"])       # drop things in brackets
    title = re.split(r"[|｜•]| - YouTube", title)[0]
    words = title.split()
    return " ".join(words[:7]).strip(" -:,") or "this video"


# ---------------------------------------------------------------- choosing what to play

def pick(query):
    """Find the video for "play <query>". Returns the video, or None if nothing was found."""
    global _queue
    videos = find_videos(query)
    if not videos:
        return None
    _queue = videos[1:]                          # "next song" continues with the other results
    return videos[0]


def _letters(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _about(video, words):
    """Does this video belong to the singer you named? (The name is in its title or in its channel's name.)"""
    text = _letters(video["title"] + video["channel"])
    longest = max(words, key=len)
    return "".join(words) in text or all(word in text for word in words) or (len(longest) >= 5 and longest in text)


# Words in a title that mean: this is not a new song, but old songs put together or sung again.
_NOT_NEW = re.compile(r"lyric|lofi|lo-fi|slowed|reverb|jukebox|best of|top \d+|hits|playlist|mashup|cover|status|remix|"
                      r"unplugged|non ?stop|collection|karaoke|reaction|full album|\bstyle\b|\blive\b|\b[48]k\b", re.I)


def pick_latest(artist):
    """Find the NEWEST song of a singer or channel: "play the latest song of Arijit Singh".

    YouTube's search gives the most liked videos first, and those are often years old. So Jarvis looks at the
    first results that really belong to that singer (best of all: from the singer's own channel), leaves out
    collections and lyric videos, and takes the youngest one.
    """
    global _queue
    words = re.sub(r"[^a-z0-9 ]", "", artist.lower()).split()
    if not words:
        return None
    found, seen = [], set()
    for query in (artist + " new song", artist):
        for video in find_videos(query)[:14]:
            if video["id"] not in seen and video["days"] is not None and 60 <= video["seconds"] <= 900 \
                    and _about(video, words):
                seen.add(video["id"])
                found.append(video)
        if len(found) >= 5:
            break
    if not found:
        return pick(artist + " latest song")     # nothing with a date: the normal search is the best we have
    own = [video for video in found if _letters(video["channel"]) == "".join(words)]      # the singer's own channel
    found = own or found
    found = ([video for video in found if not _NOT_NEW.search(video["title"])] or found)[:6]
    newest = min(found, key=lambda video: video["days"])      # (of two equally young ones, YouTube's first)
    _queue = [video for video in found if video is not newest]
    return newest


def pick_random():
    """Find a random song: a random search, then a random normal-length video from it."""
    global _queue
    videos = find_videos(random.choice(RANDOM_SEARCHES))
    songs = [video for video in videos if 100 <= video["seconds"] <= 480 and video["id"] not in _played]
    if not songs:
        return None
    random.shuffle(songs)
    _queue = songs[1:]
    return songs[0]


def pick_next():
    """The next video for "next song": from the waiting list, or a new random song."""
    while _queue:
        video = _queue.pop(0)
        if video["id"] not in _played:
            return video
    return pick_random()


# ---------------------------------------------------------------- the player window

def close_player():
    """Close Jarvis's player window. (A normal Chrome window ends with "- Google Chrome", so it is never touched.)"""
    return hands.close_windows("YouTube")


def show(video):
    """Open the video in Jarvis's own player window and make sure it starts playing."""
    global _current
    close_player()
    _media("pause")                              # nothing else should keep playing underneath
    _played.append(video["id"])
    _current = video
    address = "https://www.youtube.com/watch?v=" + video["id"]
    chrome = _chrome()
    if chrome:
        subprocess.Popen([chrome, "--app=" + address])
        adskip.watch()                           # an ad with a "Skip" button? He presses it (see adskip.py)
    else:
        os.startfile(address)                    # no Chrome: a normal tab in your usual browser
    for _ in range(24):                          # wait up to 12 seconds for the sound to start
        time.sleep(0.5)
        if is_playing():
            return True
    return resume()                              # the page is open but silent: press play for you


def search_page(query):
    """When Jarvis can't read the results himself, he just opens YouTube's search page."""
    os.startfile("https://www.youtube.com/results?search_query=" + quote_plus(query))


# ---------------------------------------------------------------- pause, resume, what is playing

def _media(job):
    """Use Windows' media controls. job is "playing?", "pause", "play" or "title"."""
    if _Manager is None:
        return None

    async def work():
        manager = await _Manager.request_async()
        sessions = list(manager.get_sessions())
        playing = [s for s in sessions if s.get_playback_info().playback_status == _Status.PLAYING]
        if job == "playing?":
            return bool(playing)
        if job == "pause":
            for session in playing:
                await session.try_pause_async()
            return bool(playing)
        if job == "play":
            waiting = [s for s in sessions if s.get_playback_info().playback_status == _Status.PAUSED]
            for session in waiting[:1]:
                await session.try_play_async()
            return bool(waiting) or bool(playing)
        if job == "title":
            for session in playing or sessions:
                return (await session.try_get_media_properties_async()).title
        return None

    try:
        return asyncio.run(work())
    except Exception:                            # the media controls are not there: act as if nothing plays
        return None


def is_playing():
    return bool(_media("playing?"))


def _pause_now():
    """Pause what is playing. Right after Jarvis pressed play, Windows may not know yet: then look twice."""
    paused = _media("pause")
    if not paused and time.time() - _pressed_play < 2:
        time.sleep(0.6)
        paused = _media("pause")
    return bool(paused)


def _play_now():
    global _pressed_play
    _pressed_play = time.time()
    return bool(_media("play"))


def pause():
    """Pause whatever is playing. Returns True if something was playing."""
    if _Manager is None:
        hands.press(hands.MEDIA_PLAY_PAUSE)      # plan B: the keyboard's play/pause key
        return True
    return _pause_now()


def resume():
    if _Manager is None:
        hands.press(hands.MEDIA_PLAY_PAUSE)
        return True
    return _play_now()


def player_is_open():
    return bool(hands.windows_titled("YouTube"))


def title():
    """The name of what is playing now, or "" if nothing is."""
    if _current and player_is_open():            # Jarvis started it himself, so he knows
        return short_title(_current)
    return _media("title") or ""


def hush():
    """Pause the music while you talk to Jarvis (he un-hushes afterwards)."""
    global _hushed
    _hushed = bool(_Manager) and _pause_now()


def unhush():
    global _hushed
    if _hushed:
        _play_now()
    _hushed = False


def forget_hush():
    """After "pause" or a new song, the old music must NOT start again by itself."""
    global _hushed
    _hushed = False
