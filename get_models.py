"""Download the AI models Jarvis needs into the folder "models" (about 1.1 GB, only once).

Run it with:   .venv\\Scripts\\python.exe get_models.py
(Setup.bat does this for you.) Files that are already there are skipped, so you can run it again at any time.

The models are not stored on GitHub because they are big. They come from their makers:
  models\\wake              "Hey Jarvis" wake word        openWakeWord (CC BY-NC-SA 4.0: not for selling)
  models\\hinglish-small    Hindi / Hinglish / English ears  Oriserve Whisper-Hindi2Hinglish-Swift (Apache 2.0)
  models\\english-parakeet  second, English-only ear      NVIDIA Parakeet TDT 0.6b v2 (CC BY 4.0)
  models\\supertonic3       Jarvis's voice                Supertone Supertonic 3 (OpenRAIL-M)
The AI brain (gemma4:e2b) is downloaded by Ollama, not by this file: see README.md.
"""
import sys
import time
import urllib.request
from pathlib import Path

MODELS = Path(__file__).parent / "models"
HF = "https://huggingface.co/{repo}/resolve/{revision}/{file}"
# The exact versions Jarvis was tested with. (The makers sometimes change their files; newer ones may not fit.)
SMALL_VERSION = "484362f23d657c07c2762ce1c52d7b4a7ab49d25"
ENGLISH_VERSION = "adf8a747f5575a5305f17542fba5c695b2adea18"

# (folder, where the files come from, the files)
DOWNLOADS = [
    ("wake", "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/{file}",
     ["melspectrogram.onnx", "embedding_model.onnx", "hey_jarvis_v0.1.onnx"]),
    ("hinglish-small", HF.replace("{repo}", "MSpider3/whisper-hindi2hinglish-swift-ct2").replace("{revision}", SMALL_VERSION),
     ["config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json"]),
    ("english-parakeet", HF.replace("{repo}", "istupakov/parakeet-tdt-0.6b-v2-onnx").replace("{revision}", ENGLISH_VERSION),
     ["config.json", "vocab.txt", "nemo128.onnx", "decoder_joint-model.int8.onnx", "encoder-model.int8.onnx"]),
]


def fetch(url, goal):
    """Download one file, showing how far it is. It is saved under a temporary name first, so a broken download
    never looks like a finished file."""
    part = goal.with_name(goal.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "jarvis-voice-assistant-setup"})
    with urllib.request.urlopen(request, timeout=60) as answer, open(part, "wb") as out:
        size = int(answer.headers.get("Content-Length") or 0)
        done, shown = 0, 0.0
        while True:
            piece = answer.read(1 << 20)
            if not piece:
                break
            out.write(piece)
            done += len(piece)
            if time.time() - shown > 0.5 or done == size:
                shown = time.time()
                total = f" of {size / 1e6:.0f} MB" if size else ""
                print(f"\r      {goal.name}: {done / 1e6:.0f} MB{total}   ", end="", flush=True)
    print()
    if size and done != size:
        raise OSError(f"the download of {goal.name} stopped early ({done} of {size} bytes)")
    part.replace(goal)


def get_files():
    problems = 0
    for folder, address, files in DOWNLOADS:
        place = MODELS / folder
        place.mkdir(parents=True, exist_ok=True)
        missing = [name for name in files if not (place / name).exists()]
        if not missing:
            print(f"   {folder}: already here")
            continue
        print(f"   {folder}: downloading {len(missing)} file(s)")
        for name in missing:
            for attempt in range(3):             # (a short break in the internet should not end the setup)
                try:
                    fetch(address.replace("{file}", name), place / name)
                    break
                except OSError as problem:
                    print(f"\n      Problem: {problem}" + ("  - trying again" if attempt < 2 else ""))
                    time.sleep(3)
            else:
                problems += 1
    return problems


def get_voice():
    """Jarvis's voice. The voice package downloads it itself (into models\\supertonic3)."""
    place = MODELS / "supertonic3"
    if (place / "onnx").exists():
        print("   supertonic3: already here")
        return 0
    print("   supertonic3: downloading Jarvis's voice (about 400 MB)")
    try:
        from supertonic import TTS
        TTS(model_dir=str(place), auto_download=True)
        return 0
    except Exception as problem:
        print(f"      Problem: {problem}")
        return 1


if __name__ == "__main__":
    print("Downloading Jarvis's models (about 1.1 GB the first time).")
    problems = get_files() + get_voice()
    if problems:
        print(f"\n{problems} download(s) did not work. Check the internet, then run this again: "
              f"finished files are kept.")
        sys.exit(1)
    print("\nAll models are here.")
