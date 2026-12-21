# Jarvis: an offline voice assistant for Windows

Jarvis is a voice assistant that lives on your laptop. Say **"Hey Jarvis"** and give him a command in **English, Hindi or Hinglish**: he opens apps, manages Chrome tabs, plays songs, writes in Notepad, draws in Paint, sets alarms, reads what is on your screen and chats with you.

Everything runs **on your own computer**. Your voice is never recorded, saved or sent to the internet.

<p align="center">
  <img src="docs/window-small.png" alt="Jarvis's small window: a glowing orb, quick buttons and the last command" height="430">
  &nbsp;
  <img src="docs/window-big.png" alt="Jarvis's big window with the orb, the conversation, system status and recent commands" height="430">
</p>

> This is an independent hobby project. It is not connected to Marvel or the Iron Man films.

## What he can do

| | Try saying |
|---|---|
| **Apps and websites** | "Open Notepad", "Calculator kholo", "Open YouTube", "Close Chrome" |
| **Chrome tabs** | "New tab", "Open 3 new tabs", "Close the YouTube tab", "Go to tab 2", "Which tabs are open?" |
| **Music** | "Play Kesariya", "YouTube par Arijit Singh ke gaane chalao", "Next song", "Pause" |
| **Videos** | "Skip 30 seconds", "10 second peeche karo", "Turn on captions" (in videos he plays, he also presses *Skip ad*) |
| **Windows** | "Minimize Chrome", "Notepad ko maximize karo", "Minimize everything", "Bring everything back" |
| **Files and folders** | "Make a folder called Homework", "What is in my Downloads?", "Open the latest download" |
| **Writing and drawing** | "Type hello world", "Diwali par ek nibandh likho", "Draw a house", "Paint mein ek ped banao" |
| **Laptop** | "Battery kitni bachi hai?", "Volume up", "Set brightness to 60", "Turn off Bluetooth", "Dark mode" |
| **Time** | "Wake me up at 7", "Remind me at 5 pm to call grandma", "Start the stopwatch", "Kal kaun sa din hoga?" |
| **Your screen** | Point the mouse at something, press Ctrl + Alt + J and ask: "What is this?", "Ye kya hai?" |
| **Talking** | "Tell me a joke", "Ek fact batao", "How are you?", or any question for the AI brain |
| **Two at once** | "Open Notepad and type hello", "Chrome kholo, das second ruko, phir band kar do" |

Say **"What can you do?"** for the full list.

## What you need

- **Windows 11** (made and tested on it; Windows 10 may work).
- **Python 3.13** (the version Jarvis was made with) from [python.org](https://www.python.org/downloads/). When you install it, tick **"Add python.exe to PATH"**.
- **A microphone and speakers** (the laptop's own are fine).
- **About 8 GB of free disk space** and **16 GB of memory** (he was made on a laptop with 16 GB; with less, the AI brain may be too slow).
- **[Ollama](https://ollama.com/download)** (free) for the AI brain. Without it, all commands still work, but he cannot chat or answer questions.
- **Internet**, only during setup and for things that really need it (YouTube, websites, web search).

## Install

1. Download this project: the green **Code** button, then **Download ZIP**, and unzip it. Or use `git clone`.
2. Install [Ollama](https://ollama.com/download) (if you want the AI brain).
3. Double-click **`Setup.bat`**. It:
   - makes Jarvis's own Python folder (`.venv`) and installs his packages,
   - downloads his AI models (about 1.1 GB) with `get_models.py`,
   - downloads the AI brain `gemma4:e2b` through Ollama (4.6 GB),
   - puts a **Jarvis** shortcut on your desktop.

If a download breaks, just run `Setup.bat` again: finished parts are not downloaded twice.

## Start and talk

Double-click the **Jarvis** shortcut (or `Jarvis.bat`). The first start takes about half a minute while the models load.

- **Wake him up:** say **"Hey Jarvis"** or **"Okay Jarvis"**, wait for the *ta-ding*, then speak. Or say it all at once: *"Hey Jarvis, open Notepad"*.
- **Hotkey:** press **Ctrl + Alt + J** in any window, or the mic button in his window, or type into his window's box.
- **One more thing:** for 5 seconds after his answer you can speak again without his name.
- **Quiet time:** *"Go to sleep"* makes him stop listening for his name. Press Ctrl + Alt + J and say *"Wake up"* to bring him back.
- **Goodbye:** *"Goodbye"* or *"Close yourself"* closes Jarvis and his windows.

The coloured orb shows what he is doing: **blue** waiting, **green** listening, **orange** thinking, **cyan** talking, **grey** asleep.

## Settings

Click the **gear** in his window. No coding is needed:

<p align="center"><img src="docs/window-settings.png" alt="The Settings page" width="720"></p>

- **Always listen for "Hey Jarvis"**: when this is off, the microphone is off until you press the mic button or the hotkey.
- **Personality:** Witty, Buddy or Calm.
- **Remember what you tell him:** for example "My favourite game is chess".
- **Other switches:** the ta-ding, the screen look, the ad skipper, the voice speed, keeping the window on top, and more.

## Privacy

- **Your voice stays on the laptop.** While he waits, he only listens for his name, and he records nothing.
- **No diary:** he does not write down what you say.
- **What he keeps, only on this laptop:** your name and the facts you tell him (`memory.json`), and your settings (`settings.json`). Say *"Forget everything about me"* to wipe them.
- **The screen look:** he looks at your screen only when you wake him (you can switch that off in Settings) or ask him to. The picture is never saved or sent anywhere.
- **Asking first:** he asks **yes or no** before deleting anything (it goes to the Recycle Bin), shutting down, restarting, signing out or closing many things at once.

## Honest limits

- **He can mishear** a word, especially in a noisy room or when you speak very fast. A headset microphone helps.
- **The AI brain is small,** so it can get unusual questions wrong. Clear commands do not need it.
- **He is not "everything":** he cannot click inside web pages, send WhatsApp messages or flip airplane mode. For airplane mode he opens its page in Settings.
- **Timers only while running:** reminders and alarms ring only while Jarvis is running and the laptop is awake.
- **Windows only.**

## Better ears with an NVIDIA graphics card (optional)

By default he uses the small Hinglish ear, which runs on any laptop. With an NVIDIA graphics card you can use the big ear, which hears much better. You have to make it once yourself:

```bat
.venv\Scripts\python.exe -m pip install -r requirements-nvidia.txt transformers torch
.venv\Scripts\ct2-transformers-converter --model Oriserve/Whisper-Hindi2Hinglish-Apex --output_dir models\hinglish-big --quantization int8 --copy_files tokenizer.json preprocessor_config.json
```

This downloads about 3 GB. Jarvis finds `models\hinglish-big` by himself the next time he starts.

## How it works

| File | What it does |
|---|---|
| `jarvis.py` | The main program: wakes up, listens, decides and acts |
| `wake.py` | The wake ear: hears "Hey Jarvis", and ignores videos that say his name |
| `ears.py` | Turns your speech into text (two models check each other) |
| `brain.py` | Understands the sentence and turns it into commands |
| `chat.py` | The AI brain (Gemma through Ollama) for questions and talk |
| `mouth.py` | His voice (Supertonic) |
| `face.py` | His window |
| `hands.py`, `fingers.py` | Opening apps, windows, keys and typing |
| `browser.py`, `switches.py` | Chrome tabs; Wi-Fi, Bluetooth and Settings pages |
| `eyes.py`, `senses.py` | Reading the screen; battery, memory and processor |
| `music.py`, `adskip.py`, `draw.py`, `files.py`, `talk.py`, `apps.py` | Music, the ad skipper, drawing, files, ready-made answers, the list of apps |

## Credits

Jarvis stands on the shoulders of these free projects. The models are downloaded from their makers and keep their own licences:

- **Wake word:** [openWakeWord](https://github.com/dscripka/openWakeWord) by David Scripka. The "hey jarvis" model is **CC BY-NC-SA 4.0: not for commercial use**.
- **Ears:** [Whisper-Hindi2Hinglish](https://huggingface.co/Oriserve) (Swift and Apex) by Oriserve, Apache 2.0, with the CTranslate2 copy by [MSpider3](https://huggingface.co/MSpider3/whisper-hindi2hinglish-swift-ct2). They run through [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT).
- **Second ear:** [NVIDIA Parakeet TDT 0.6b v2](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2) (CC BY 4.0), in the ONNX version used by [onnx-asr](https://github.com/istupakov/onnx-asr).
- **Voice:** [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) by Supertone (OpenRAIL-M).
- **AI brain:** [Gemma](https://ai.google.dev/gemma) by Google (Gemma terms of use), run by [Ollama](https://ollama.com).

## Licence

The code is under the [MIT licence](LICENSE). The downloaded models are not part of it (see Credits).
