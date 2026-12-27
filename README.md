## Allgemeiner Hinweis
Führend ist `~/mnt/daten/code/Tools/fileVersionsBackUp/README.md` während die Datei im Obsidian nur eine Kopie darstellt.
## Ziel

- Automatischer Start der Dateiüberwachung bei Benutzer‑Login  
- Neustart bei Absturz (`Restart=on-failure`)  
- **Heartbeat‑Datei** als Lebenszeichen; vermeidet Fehlalarme bei Inaktivität  
- Optionaler Watchdog überwacht Heartbeat regelmäßig  

Suchebegriffe: file version backup; file_version_backup
---

## 1 · systemd‑Dienst einrichten

### 1.1 Verzeichnisse anlegen

```bash
mkdir -p ~/.config/systemd/user
mkdir -p ~/scripts
```

### 1.2 Service‑Unit erstellen  
**`~/.config/systemd/user/filebackup.service`**

```ini
[Unit]
Description=AutoArchiver: Dateiänderungen versionieren
After=default.target

[Service]
Type=simple
ExecStart=/home/ralfkuns/venvs/fileVersionBackup/bin/python3 /home/ralfkuns/mnt/daten/code/fileVersionsBackUp/src/main.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
```

> **Pfad anpassen**: Interpreter & Script

### 1.3 Dienst laden & aktivieren

```bash
systemctl --user daemon-reload          # neue Units einlesen
systemctl --user enable --now filebackup.service
```

- `enable` → Autostart bei Login  
- `--now` → sofort starten  

### 1.4 Status & Logs prüfen

```bash
systemctl --user status filebackup.service
journalctl --user -u filebackup.service -f   # Live‑Log
```

---

## 2 · (Option) Watchdog für Heartbeat

### 2.1 Watchdog‑Script  
**`~/scripts/check_filebackup.py`**

```python
#!/usr/bin/env python3
import os, time, subprocess

HEARTBEAT = "/mnt/intern2/fileVersionsBackUp/.heartbeat"
MAX_AGE_MIN = 10

try:
    mtime = os.path.getmtime(HEARTBEAT)
    age = (time.time() - mtime) / 60
    if age > MAX_AGE_MIN:
        subprocess.run(["notify-send", "AutoArchiver Problem",
                        f"Heartbeat älter als {int(age)} Min"])
except FileNotFoundError:
    subprocess.run(["notify-send", "AutoArchiver Problem",
                    "Heartbeat-Datei fehlt"])
```

```bash
chmod +x ~/scripts/check_filebackup.py
```

### 2.2 Watchdog‑Service  
**`~/.config/systemd/user/filebackup-watchdog.service`**

```ini
[Unit]
Description=Watchdog-Check für AutoArchiver

[Service]
Type=simple
ExecStart=/usr/bin/python3 /home/ralfkuns/scripts/check_filebackup.py
```

### 2.3 Watchdog‑Timer (alle 15 Minuten)  
**`~/.config/systemd/user/filebackup-watchdog.timer`**

```ini
[Unit]
Description=Watchdog für AutoArchiver (Heartbeat-Prüfung)

[Timer]
OnBootSec=5m
OnUnitActiveSec=15m
Unit=filebackup-watchdog.service

[Install]
WantedBy=timers.target
```

### 2.4 Timer aktivieren

```bash
systemctl --user daemon-reload
systemctl --user enable --now filebackup-watchdog.timer
```

### 2.5 Timer-Status prüfen

```bash
systemctl --user list-timers filebackup-*    # Übersicht
```

---

## 3 · Ausführung des Service steuern
### 3.1 · Service neu starten

```bash
systemctl --user restart filebackup.service
```

### 3.2 Nur Stoppen:
```bash
systemctl --user stop filebackup.service

```

### 3.3 Nur starten (nach Stopp):
```bash
systemctl --user start filebackup.service

```

### 3.4 Status anzeigen:
```bash
systemctl --user status filebackup.service

```

---

## 4 · Ergebnisübersicht

| Komponente                         | Aufgabe                            | Autostart |
|-----------------------------------|------------------------------------|-----------|
| **filebackup.service**            | Beobachtet & archiviert Dateien    | ✔︎ |
| **write_heartbeat()**             | Schreibt Lebenszeichen alle 5 Min  | – |
| **filebackup-watchdog.timer**     | Prüft Heartbeat alle 15 Min        | optional |
| **filebackup-watchdog.service**   | Führt den Check aus                | optional trigger found: trigger found: ---


---

## 5 Verzeichnisstruktur im des Projekts
```text
~/mnt/daten/code/Tools/fileVersionsBackUp/
│
└── src/
  ├── main.py # Hauptskript (AutoArchiver)
  ├── check_filebackup.py # Watchdog-/Kontrollskript
  └── res/
  ├── .config/systemd/user/
  │ ├── filebackup.service
  │ ├── filebackup-watchdog.service
  │ └── filebackup-watchdog.timer
  └── autostart/
    └── fileversionbackup.desktop (nicht aktiv genutzt)
```

[[IT-Umgebung-Kunsmann]]
