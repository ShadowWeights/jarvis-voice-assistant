"""Jarvis's SWITCHES: Wi-Fi and Bluetooth on and off, and the pages of Windows' Settings app.

"Turn off Bluetooth", "Wifi on karo", "Open display settings", "Change the wallpaper".

Wi-Fi and Bluetooth: Windows lets apps flip these two switches (the same ones as in Quick Settings), through its
"Radios" system. Jarvis asks a small PowerShell helper to do it, because Python can't reach that system directly.
Other switches (night light, battery saver, airplane mode) can't be flipped by an app: then Jarvis opens the right
page of Settings, and you click the switch yourself.
"""
import os
import subprocess

# Settings pages: (words you may say, the page's address in Windows). The first fitting one wins.
PAGES = [
    (("bluetooth", "bluetooth devices", "devices"), "bluetooth"),
    (("wifi", "wi fi", "wi-fi", "network", "internet", "net"), "network-wifi"),
    (("airplane mode", "aeroplane mode", "flight mode", "airplane"), "network-airplanemode"),
    (("hotspot", "mobile hotspot"), "network-mobilehotspot"),
    (("display", "screen", "brightness", "resolution"), "display"),
    (("sound", "audio", "speaker", "speakers", "microphone", "mic", "volume"), "sound"),
    (("night light", "night mode", "eye protection"), "nightlight"),
    (("battery", "battery saver", "power", "energy saver", "power and battery"), "batterysaver"),
    (("wallpaper", "background", "desktop background"), "personalization-background"),
    (("theme", "themes", "colors", "colours", "color", "colour", "personalization", "personalisation"), "personalization"),
    (("lock screen",), "lockscreen"),
    (("taskbar",), "taskbar"),
    (("notification", "notifications"), "notifications"),
    (("apps", "installed apps", "programs", "uninstall", "app"), "appsfeatures"),
    (("default apps",), "defaultapps"),
    (("startup", "startup apps"), "startupapps"),
    (("storage", "disk", "storage sense"), "storagesense"),
    (("update", "updates", "windows update"), "windowsupdate"),
    (("mouse", "touchpad", "mouse pad"), "mousetouchpad"),
    (("keyboard", "typing"), "typing"),
    (("language", "languages", "region"), "regionlanguage"),
    (("date", "time", "date and time", "clock", "time zone"), "dateandtime"),
    (("privacy", "security", "windows security"), "privacy"),
    (("camera", "webcam"), "privacy-webcam"),
    (("location",), "privacy-location"),
    (("about", "system info", "pc info", "device specifications", "specs", "system"), "about"),
    (("account", "accounts", "my account"), "yourinfo"),
    (("printer", "printers"), "printers"),
    (("vpn",), "network-vpn"),
    (("accessibility", "ease of access"), "easeofaccess"),
    (("game mode", "gaming"), "gaming-gamemode"),
    (("clipboard",), "clipboard"),
    (("focus", "do not disturb", "focus assist"), "quiethours"),
    (("multitasking", "snap"), "multitasking"),
    (("troubleshoot", "troubleshooter"), "troubleshoot"),
    (("recovery", "reset this pc"), "recovery"),
]
_WORDS = {word: page for words, page in PAGES for word in words}


def page_for(words):
    """ "bluetooth" -> "bluetooth"; "display" -> "display". None when there is no such page."""
    return _WORDS.get(" ".join(words.lower().replace("-", " ").split()))


def open_page(page):
    """Open one page of Windows' Settings app ("" = its start page)."""
    os.startfile(f"ms-settings:{page}")


_RADIOS = r'''
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, [Type]$type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(-1); $t.Result }
$null = Wait-Op ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus])
$radios = Wait-Op ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
foreach ($radio in $radios) {
    if ('KIND' -ne '' -and $radio.Kind -ne 'KIND') { continue }
    if ('STATE' -ne '') { $answer = Wait-Op ($radio.SetStateAsync('STATE')) ([Windows.Devices.Radios.RadioAccessStatus]); "set|$($radio.Kind)|$answer" }
    else { "state|$($radio.Kind)|$($radio.State)" }
}
'''


def _radios(kind="", state=""):
    script = _RADIOS.replace("KIND", kind).replace("STATE", state)
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                              timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [line.strip().split("|") for line in done.stdout.splitlines() if line.count("|") == 2]


def states():
    """{"WiFi": "On", "Bluetooth": "Off", ...} (only reads, changes nothing)."""
    return {kind: state for _, kind, state in _radios()}


def switch(kind, on):
    """Wi-Fi ("WiFi") or Bluetooth ("Bluetooth") on or off. Returns "done", "missing" (no such radio) or "refused"."""
    answers = _radios(kind, "On" if on else "Off")
    if not answers:
        return "missing"
    return "done" if all(answer == "Allowed" for _, _, answer in answers) else "refused"
