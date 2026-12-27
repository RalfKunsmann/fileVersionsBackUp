#/home/ralfkuns/mnt/daten/code/fileVersionsBackUp/src/check_filebackup.py

#!/usr/bin/env python3
import os, time, subprocess

HEARTBEAT = "/mnt/intern2/fileVersionsBackUp/.heartbeat"
MAX_AGE_MIN = 10

try:
    mtime = os.path.getmtime(HEARTBEAT)
    age = (time.time() - mtime) / 60
    if age > MAX_AGE_MIN:
        subprocess.run(["notify-send", "AutoArchiver Problem", f"Heartbeat älter als {int(age)} Min"])
except FileNotFoundError:
    subprocess.run(["notify-send", "AutoArchiver Problem", "Heartbeat-Datei fehlt"])
