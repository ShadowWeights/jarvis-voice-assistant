"""Jarvis's SENSES: he can feel the laptop's hardware.

Battery, processor, memory, graphics card, Wi-Fi, which apps are the heaviest,
how long the laptop has been on, and a full "system report" of everything.

THE SAFETY RULE OF THIS FILE: senses only READ. Nothing in here changes a
setting, stops a program or touches one of your files. So whatever Jarvis
hears wrong, a "sense" can never break anything.
(The things that CHANGE the laptop - volume, brightness, shutting down - live
in hands.py, and the risky ones ask "yes or no" first.)

Every function gives back two sentences for Jarvis to say (English, Hindi),
and prints the exact numbers on the screen.
"""
import os
import platform
import re
import socket
import subprocess
import tempfile
import time
import winreg
from pathlib import Path

import psutil      # a small package that asks Windows about the battery, the processor and the memory

from hands import in_words

GB = 2 ** 30       # one gigabyte, counted in bytes


def _run(command, seconds=8):
    """Run a small Windows command and give back what it printed ("" if it did not work)."""
    try:
        return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=seconds,
                              creationflags=subprocess.CREATE_NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _written(folder, name):
    """Read one thing that Windows wrote down about this laptop in its "registry" (its big book of settings)."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, folder) as key:
            return str(winreg.QueryValueEx(key, name)[0]).strip()
    except OSError:
        return ""


def _duration(seconds):
    """7500 -> ("two hours five minutes", the same for a Hindi sentence). Long times are counted in days."""
    minutes = int(seconds) // 60
    days, hours, minutes = minutes // 1440, minutes % 1440 // 60, minutes % 60
    parts = [(days, "day"), (hours, "hour")] if days else [(hours, "hour"), (minutes, "minute")]
    parts = [(count, name) for count, name in parts if count] or [(max(minutes, 1), "minute")]
    return (" ".join(f"{in_words(count)} {name}{'s' if count > 1 else ''}" for count, name in parts),
            " ".join(f"{in_words(count)} {name}" for count, name in parts))


def _no_digits(sentence):
    """Jarvis's voice misreads digits inside a Hindi sentence, so they become words: "MX250" -> "MX two hundred fifty"."""
    sentence = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", sentence)
    return re.sub(r"\d+", lambda number: in_words(int(number.group())), sentence)


# ---------------------------------------------------------------- battery

def on_battery():
    """Is the laptop running on its battery right now (no charger)? Then Windows makes the processor slower."""
    power = psutil.sensors_battery()
    return power is not None and not power.power_plugged


def battery():
    power = psutil.sensors_battery()
    if power is None:
        return "I can't find a battery in this computer.", "मुझे इस computer में battery नहीं मिली।"
    percent = in_words(round(power.percent))
    print(f"   Battery: {round(power.percent)}%, charger {'connected' if power.power_plugged else 'not connected'}")
    if power.power_plugged:
        return (f"The battery is at {percent} percent, and the charger is connected.",
                f"Battery {percent} percent है, और charger लगा हुआ है।")
    if power.secsleft and 300 < power.secsleft < 86400:      # Windows' own guess of the time that is left
        left, left_hindi = _duration(power.secsleft)
        print(f"   Windows thinks it lasts about {power.secsleft // 60} more minutes.")
        return (f"The battery is at {percent} percent. That is enough for about {left}.",
                f"Battery {percent} percent बची है। यह लगभग {left_hindi} और चलेगी।")
    return f"The battery is at {percent} percent.", f"Battery {percent} percent बची है।"


def battery_health():
    """How tired is the battery? Compares what it can hold today with what it could hold when it was new."""
    report = Path(tempfile.gettempdir()) / f"jarvis-battery-{os.getpid()}.xml"
    _run(["powercfg", "/batteryreport", "/xml", "/output", str(report)], seconds=30)     # Windows writes a report...
    try:
        text = report.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    finally:
        report.unlink(missing_ok=True)           # ...we read two numbers from it, and throw it away again
    new = re.search(r"<DesignCapacity>(\d+)</DesignCapacity>", text)
    now = re.search(r"<FullChargeCapacity>(\d+)</FullChargeCapacity>", text)
    if not new or not now or int(new.group(1)) == 0:
        return "Sorry, Windows did not tell me the battery's health.", "माफ़ कीजिए, Windows ने battery की health नहीं बताई।"
    health = min(100, round(100 * int(now.group(1)) / int(new.group(1))))
    print(f"   Battery health: {health}%  (when new: {int(new.group(1)) / 1000:.1f} Wh, now: {int(now.group(1)) / 1000:.1f} Wh)")
    if now.group(1) == new.group(1):
        # Some batteries don't measure how tired they are: they just repeat the "new" number. Be honest about it.
        print("   (This battery gives exactly the same number for \"new\" and for \"now\". So it is not really measuring"
              "\n    itself, and the 100% proves nothing.)")
        return ("Windows says one hundred percent. But this battery gives the same number for new and for today, "
                "so I can't really be sure.",
                "Windows के हिसाब से battery one hundred percent ठीक है। पर यह battery नई और आज की capacity एक ही "
                "बताती है, इसलिए यह बात पक्की नहीं है।")
    words = in_words(health)
    if health >= 80:
        verdict, verdict_hindi = "That is healthy.", "यह अच्छी हालत में है।"
    elif health >= 60:
        verdict, verdict_hindi = "It is a little tired, but still okay.", "यह थोड़ी पुरानी हो गई है, पर अभी ठीक है।"
    else:
        verdict, verdict_hindi = "It is quite worn out.", "यह काफ़ी कमज़ोर हो चुकी है।"
    return (f"The battery can hold {words} percent of what it could when it was new. {verdict}",
            f"Battery अब नई के मुक़ाबले {words} percent charge रख पाती है। {verdict_hindi}")


# ---------------------------------------------------------------- processor and memory

def _processor_name():
    """("Intel(R) Core(TM) i5-8265U CPU @ 1.60GHz" as Windows writes it,  "Intel Core i5" for saying aloud)"""
    full = _written(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
    short = re.sub(r"\((?:R|TM)\)", "", full, flags=re.I)
    short = re.split(r"-| CPU| @| \d+-Core| with ", short)[0]
    return full, " ".join(short.split())


def processor():
    busy = round(psutil.cpu_percent(interval=0.5))           # watch the processor for half a second
    full, short = _processor_name()
    cores = psutil.cpu_count(logical=False) or psutil.cpu_count() or 1
    print(f"   Processor: {full or 'unknown'}, {cores} cores, {busy}% busy right now")
    name = f"It is an {short} with {in_words(cores)} cores." if short else ""
    name_hindi = f"यह {in_words(cores)} cores वाला {short} है।" if short else ""
    return (f"The processor is {in_words(busy)} percent busy right now. {name}".strip(),
            f"Processor अभी {in_words(busy)} percent busy है। {name_hindi}".strip())


def memory():
    ram = psutil.virtual_memory()
    used, total = (ram.total - ram.available) / GB, ram.total / GB
    print(f"   Memory (RAM): {used:.1f} GB used of {total:.1f} GB  ({round(ram.percent)}%)")
    percent, total_words, used_words = in_words(round(ram.percent)), in_words(round(total)), in_words(round(used, 1))
    return (f"The memory is {percent} percent full. {used_words.capitalize()} of {total_words} gigabytes are in use.",
            f"Memory {percent} percent भरी हुई है। {total_words} में से {used_words} gigabyte इस्तेमाल हो रही है।")


_FRIENDLY = {"chrome": "Chrome", "msedge": "Edge", "code": "VS Code", "python": "Python, that is me",
             "ollama": "Ollama, my thinking brain", "explorer": "File Explorer", "msmpeng": "Windows Security",
             "mspaint": "Paint", "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint", "dwm": "the Windows desktop",
             "svchost": "Windows services", "chatgpt": "ChatGPT", "claude": "Claude", "whatsapp": "WhatsApp"}
_NOT_APPS = {"system idle process", "system", "registry", "memcompression", "memory compression", ""}
_SAME_APP = {"llama-server": "ollama", "ollama app": "ollama"}      # Ollama is made of several programs: count them as one


def busy_apps():
    """Which programs use the most memory, and which one keeps the processor the busiest right now?"""
    programs = {}                                # name -> [memory, the processes with this name]
    for program in psutil.process_iter(["name", "memory_info"]):
        name = (program.info["name"] or "").lower().removesuffix(".exe")
        name = _SAME_APP.get(name, name)
        if name in _NOT_APPS or program.info["memory_info"] is None:
            continue
        entry = programs.setdefault(name, [0, []])           # Chrome is many small programs: add them up
        entry[0] += program.info["memory_info"].rss
        entry[1].append(program)
    work = {}
    for entry in programs.values():                          # start a stopwatch on every program...
        for program in entry[1]:
            try:
                program.cpu_percent(None)
            except psutil.Error:
                pass
    time.sleep(0.7)
    for name, entry in programs.items():                     # ...and look how much each one worked meanwhile
        total = 0.0
        for program in entry[1]:
            try:
                total += program.cpu_percent(None)
            except psutil.Error:
                pass
        work[name] = total / (psutil.cpu_count() or 1)
    if not programs:
        return "Sorry, I could not look at the running programs.", "माफ़ कीजिए, चल रहे programs नहीं देख पाया।"
    nice = lambda name: _FRIENDLY.get(name, name.replace("_", " ").title())
    heavy = sorted(programs, key=lambda name: programs[name][0], reverse=True)[:3]
    busiest = max(work, key=work.get)
    print("   Most memory:  " + ",  ".join(f"{nice(name)} {programs[name][0] / GB:.1f} GB" for name in heavy))
    print(f"   Busiest now:  {nice(busiest)}  ({work[busiest]:.0f}% of the processor)")
    names = ", ".join(nice(name) for name in heavy[:-1]) + " and " + nice(heavy[-1]) if len(heavy) > 1 else nice(heavy[0])
    names_hindi = names.replace(" and ", " और ")
    if work[busiest] >= 10:
        return (f"The most memory goes to {names}. The busiest one right now is {nice(busiest)}.",
                f"सबसे ज़्यादा memory {names_hindi} ले रहे हैं। अभी सबसे ज़्यादा काम {nice(busiest)} कर रहा है।")
    return (f"The most memory goes to {names}. Nothing is working hard right now.",
            f"सबसे ज़्यादा memory {names_hindi} ले रहे हैं। अभी कोई भी ज़्यादा काम नहीं कर रहा।")


# ---------------------------------------------------------------- graphics card and temperature

def _graphics():
    """Ask the NVIDIA graphics card about itself. Returns (name, degrees, percent busy, GB used, GB in all) or None."""
    answer = _run(["nvidia-smi", "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total",
                   "--format=csv,noheader,nounits"])
    parts = [part.strip() for part in answer.strip().splitlines()[0].split(",")] if answer.strip() else []
    if len(parts) != 5 or not all(part.isdigit() for part in parts[1:]):
        return None
    return parts[0], int(parts[1]), int(parts[2]), int(parts[3]) / 1024, int(parts[4]) / 1024


def _heat(degrees):
    if degrees >= 85:
        return "That is hot: give the laptop some air.", "यह बहुत गरम है: laptop को थोड़ी हवा लगने दीजिए।"
    if degrees >= 70:
        return "That is warm, but still okay.", "यह थोड़ा गरम है, पर अभी ठीक है।"
    return "That is a healthy temperature.", "यह temperature बिल्कुल ठीक है।"


def graphics():
    card = _graphics()
    if card is None:
        return ("I can't measure the graphics chip of this laptop.", "मैं इस laptop की graphics chip को नाप नहीं पा रहा।")
    name, degrees, busy, used, total = card
    print(f"   Graphics card: {name}, {degrees} degrees C, {busy}% busy, {used:.1f} of {total:.1f} GB of its memory in use")
    return (f"The graphics card is an {name}. It is at {in_words(degrees)} degrees, and {in_words(busy)} percent busy.",
            _no_digits(f"Graphics card {name} है। इसका temperature {in_words(degrees)} degree है, "
                       f"और यह {in_words(busy)} percent busy है।"))


def temperature():
    card = _graphics()
    if card is None:
        return ("Sorry, Windows does not let me feel the temperature of this laptop.",
                "माफ़ कीजिए, Windows मुझे इस laptop का temperature नहीं बताता।")
    print(f"   Graphics card: {card[1]} degrees C.  (Windows keeps the processor's own temperature secret.)")
    verdict, verdict_hindi = _heat(card[1])
    return (f"The graphics card is at {in_words(card[1])} degrees. {verdict}",
            f"Graphics card का temperature {in_words(card[1])} degree है। {verdict_hindi}")


# ---------------------------------------------------------------- Wi-Fi and the internet

def _wifi():
    """Returns (connected?, the Wi-Fi's name, signal in percent)."""
    answer = _run(["netsh", "wlan", "show", "interfaces"])
    state = re.search(r"^\s*State\s*:\s*(\S+)", answer, re.M)
    name = re.search(r"^\s*SSID\s*:\s*(.+?)\s*$", answer, re.M)
    signal = re.search(r"^\s*Signal\s*:\s*(\d+)%", answer, re.M)
    connected = bool(state and state.group(1).lower() == "connected")
    return connected, name.group(1) if name else "", int(signal.group(1)) if signal else None


def _internet():
    """Is the internet reachable? Jarvis only knocks on the door of two big, public servers: nothing is sent."""
    for address in ("1.1.1.1", "8.8.8.8"):
        try:
            socket.create_connection((address, 53), timeout=1.5).close()
            return True
        except OSError:
            continue
    return False


def wifi():
    connected, name, signal = _wifi()
    online = _internet()
    print(f"   Wi-Fi: {'connected to ' + (name or 'a network') if connected else 'not connected'}"
          + (f", signal {signal}%" if connected and signal is not None else "")
          + f".  Internet: {'working' if online else 'NOT working'}")
    net = "and the internet is working" if online else "but the internet is not working"
    net_hindi = "और internet चल रहा है" if online else "पर internet नहीं चल रहा"
    if not connected:
        if online:
            return ("The Wi-Fi is not connected, but the internet is working over a cable or a hotspot.",
                    "Wi-Fi जुड़ा नहीं है, पर internet किसी और रास्ते से चल रहा है।")
        return "The Wi-Fi is not connected, and there is no internet.", "Wi-Fi जुड़ा नहीं है, और internet भी नहीं चल रहा।"
    if signal is None:
        return f"The Wi-Fi is connected, {net}.", f"Wi-Fi जुड़ा हुआ है, {net_hindi}।"
    strength, strength_hindi = (("strong", "बढ़िया") if signal >= 75 else ("okay", "ठीक-ठाक") if signal >= 50
                                else ("weak", "कमज़ोर"))
    return (f"The Wi-Fi is connected, {net}. The signal is {strength}: {in_words(signal)} percent.",
            f"Wi-Fi जुड़ा हुआ है, {net_hindi}। Signal {strength_hindi} है: {in_words(signal)} percent।")


def address():
    """The laptop's address on your home network (its "IP address")."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))             # nothing is sent: this only picks the network card
            numbers = probe.getsockname()[0]
    except OSError:
        return "This laptop is not on any network right now.", "यह laptop अभी किसी network से जुड़ा नहीं है।"
    print(f"   Address on this network (IP address): {numbers}")
    spoken = " dot ".join(in_words(int(number)) for number in numbers.split("."))
    return (f"The laptop's address on this network is {spoken}.",
            f"इस network पर laptop का address है: {spoken}.")


# ---------------------------------------------------------------- about the laptop

def uptime():
    how_long, how_long_hindi = _duration(time.time() - psutil.boot_time())
    print(f"   Switched on since: {time.strftime('%d %B, %I:%M %p', time.localtime(psutil.boot_time()))}")
    return (f"The laptop has been running for {how_long}.", f"Laptop {how_long_hindi} से चालू है।")


def about():
    """What kind of laptop is this? Everything comes from Windows' registry, so it is instant."""
    maker = _written(r"HARDWARE\DESCRIPTION\System\BIOS", "SystemManufacturer")
    model = _written(r"HARDWARE\DESCRIPTION\System\BIOS", "SystemProductName")
    laptop = model if model.lower().startswith(maker.lower()) else f"{maker} {model}".strip()
    full, short = _processor_name()
    ram = round(psutil.virtual_memory().total / GB)
    card = _graphics()
    card = card[0] if card else _written(
        r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0000", "DriverDesc")
    windows = f"Windows {platform.release()}"
    disk = round(psutil.disk_usage(Path.home().anchor).total / GB)
    print(f"   Laptop: {laptop or 'unknown'}\n   Processor: {full or 'unknown'}\n   Memory (RAM): {ram} GB\n"
          f"   Graphics: {card or 'unknown'}\n   Disk: {disk} GB\n   System: {windows}")
    spoken = re.sub(r"-\S+$", "", laptop).strip() or "laptop"       # "HP Pavilion Laptop 15-cs2xxx" -> "... 15"
    parts = [f"an {short} processor" if short else "", f"{in_words(ram)} gigabytes of memory",
             f"an {card} graphics card" if card else "", windows]
    parts = [part for part in parts if part]
    parts_hindi = [part.replace("an ", "").replace(" gigabytes of memory", " gigabyte memory") for part in parts]
    return (f"This is an {spoken}, with " + ", ".join(parts[:-1]) + f", and {parts[-1]}.",
            _no_digits(f"यह {spoken} है। इसमें " + ", ".join(parts_hindi[:-1]) + f", और {parts_hindi[-1]} है।"))


# ---------------------------------------------------------------- the full report

def status():
    """A check of everything at once. Jarvis also says what needs your attention."""
    power = psutil.sensors_battery()
    busy = round(psutil.cpu_percent(interval=0.5))
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage(Path.home().anchor)
    connected, name, signal = _wifi()
    online = _internet()
    card = _graphics()
    say, say_hindi, worries, worries_hindi = ["Here is my report."], ["ये रही मेरी report।"], [], []

    if power is not None:
        percent, charger = in_words(round(power.percent)), power.power_plugged
        print(f"   Battery:    {round(power.percent)}%, charger {'connected' if charger else 'not connected'}")
        say.append(f"The battery is at {percent} percent" + (", and charging." if charger else "."))
        say_hindi.append(f"Battery {percent} percent है" + (", और charger लगा हुआ है।" if charger else "।"))
        if power.percent <= 20 and not charger:
            worries.append("Please connect the charger soon.")
            worries_hindi.append("जल्दी charger लगा लीजिए।")
    print(f"   Processor:  {busy}% busy")
    print(f"   Memory:     {round(ram.percent)}% full  ({(ram.total - ram.available) / GB:.1f} of {ram.total / GB:.1f} GB)")
    free = round(disk.free / GB)
    print(f"   Disk:       {free} GB free of {disk.total / GB:.0f} GB")
    say.append(f"The processor is {in_words(busy)} percent busy, and the memory is {in_words(round(ram.percent))} percent full.")
    say_hindi.append(f"Processor {in_words(busy)} percent busy है, और memory {in_words(round(ram.percent))} percent भरी है।")
    say.append(f"The disk has {in_words(free)} gigabytes free.")
    say_hindi.append(f"Disk में {in_words(free)} gigabyte खाली है।")
    if ram.percent >= 90:
        worries.append("The memory is almost full: closing some apps will help.")
        worries_hindi.append("Memory लगभग भर चुकी है: कुछ apps बंद करने से मदद मिलेगी।")
    if disk.free < 10 * GB:
        worries.append("The disk is almost full.")
        worries_hindi.append("Disk लगभग भर चुकी है।")
    print(f"   Wi-Fi:      {'connected to ' + (name or 'a network') if connected else 'not connected'}"
          + (f", signal {signal}%" if connected and signal is not None else "")
          + f"   Internet: {'working' if online else 'NOT working'}")
    if online:
        say.append("The internet is working.")
        say_hindi.append("Internet ठीक चल रहा है।")
    else:
        worries.append("There is no internet right now.")
        worries_hindi.append("अभी internet नहीं चल रहा।")
    if card is not None:
        print(f"   Graphics:   {card[0]}, {card[1]} degrees C, {card[2]}% busy")
        say.append(f"The graphics card is at {in_words(card[1])} degrees.")
        say_hindi.append(f"Graphics card का temperature {in_words(card[1])} degree है।")
        if card[1] >= 85:
            worries.append("It is running hot: give the laptop some air.")
            worries_hindi.append("Laptop गरम हो रहा है: उसे थोड़ी हवा लगने दीजिए।")
    if worries:
        return " ".join(say + worries), " ".join(say_hindi + worries_hindi)
    return " ".join(say + ["All systems look fine."]), " ".join(say_hindi + ["सब कुछ ठीक चल रहा है।"])


# What you can ask for -> the function that answers.
TELL = {"battery": battery, "battery health": battery_health, "processor": processor, "memory": memory,
        "busy apps": busy_apps, "graphics": graphics, "temperature": temperature, "wifi": wifi, "address": address,
        "uptime": uptime, "about": about, "status": status}


if __name__ == "__main__":
    # Run "python senses.py" to see everything Jarvis can feel.
    for what, tell in TELL.items():
        print(f"\n--- {what}")
        english, hindi = tell()
        print("   EN:", english)
        print("   HI:", hindi)
