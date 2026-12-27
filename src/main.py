# main.py
# verwaltet dateiversionen in gesondertem verzeichnis
# stellt sicher, dass archivverzeichnis nicht überläuft

import os
import time
import shutil
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import notify2
import re
import logging

logging.basicConfig(
    filename=f'/mnt/intern2/fileVersionsBackUp/protocol_{time.strftime("%Y%m%d")}.log',
    level=logging.INFO,
    format='%(asctime)s;%(levelname)s;%(message)s',
    datefmt='%Y%m%d-%H%M%S',
    force=True
)
logging.info("Script gestartet")

notify2.init("AutoArchiver")

def notify(msg):
    try:
        n = notify2.Notification("AutoArchiver", msg)
        n.set_timeout(2000)
        n.show()
    except Exception as e:
        logging.warning(f"Benachrichtigung fehlgeschlagen: {e}")
    
def should_exclude(file_name):
    """Gibt True zurück, wenn die Datei ausgeschlossen werden soll."""
    # Endungen prüfen
    if file_name.endswith(('.tmp', '.bak', '.sik', '.pyc')):
        return True
    # Beginnt mit .~lock
    if os.path.basename(file_name).startswith('.~lock'):
        return True
    return False

def write_heartbeat():
    with open("/mnt/intern2/fileVersionsBackUp/.heartbeat", "w") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S"))

class AutoArchiver(FileSystemEventHandler):
    def __init__(self, target_dir, archive_dir, keep_last_n, max_age_days):
        self.target_dir = os.path.abspath(target_dir)
        self.archive_dir = os.path.abspath(archive_dir)
        self.keep_last_n = keep_last_n
        self.max_age_days = max_age_days
        os.makedirs(self.archive_dir, exist_ok=True)
        self.ensure_initial_archive()

    def ensure_initial_archive(self):
        """Stellt sicher, dass alle Dateien aus target_dir im archive_dir vorhanden sind."""
        for root, _, files in os.walk(self.target_dir):
            for file in files:
                src_path = os.path.join(root, file)
                rel_path = os.path.relpath(src_path, self.target_dir)
                dest_path = os.path.join(self.archive_dir, rel_path)
                if not os.path.exists(dest_path) and not os.path.islink(src_path):
                    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                    shutil.copy2(src_path, dest_path)
                    logging.info(f"Initial archiviert: {src_path} --> {dest_path}")
                    notify(f"Initial archiviert:\n\n{src_path}")

    def on_modified(self, event):
        if event.is_directory:
            return
        file_path = os.path.abspath(event.src_path)
        if not file_path.startswith(self.target_dir):
            return
        if should_exclude(os.path.basename(file_path)):
            return
        
        # Erstelle Archivpfad mit Zeitstempel
        rel_path = os.path.relpath(file_path, self.target_dir)
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        base, ext = os.path.splitext(rel_path)
        rel_path_with_timestamp = f"{base}_{timestamp}{ext}"
        archive_path = os.path.join(self.archive_dir, rel_path_with_timestamp)
        
        # Kopiere die vorherige Version
        os.makedirs(os.path.dirname(archive_path), exist_ok=True)
        shutil.copy2(file_path, archive_path)
        logging.info(f"Archiviert: {file_path} --> {archive_path}")
        notify(f"Archiviert:\n\n{file_path}")

        # sicherstellen, dass archivverzeichnis nicht überläuft
        self.clean_old_versions()

    def clean_old_versions(self):
        """
        Löscht alte Archivstände, behält aber mindestens die letzten N Versionen pro Datei.
        Gruppiert nach Basis-Dateiname (mit und ohne Zeitstempel).
        """
        max_age = time.time() - self.max_age_days * 24 * 3600
        version_groups = {}

        # 1. Alle Archivdateien gruppieren
        for root, _, files in os.walk(self.archive_dir):
            for file in files:
                full_path = os.path.join(root, file)
                rel_dir = os.path.relpath(root, self.archive_dir)
                # Gruppenschlüssel extrahieren: Dateiname ohne Zeitstempel
                m = re.match(r"(.+?)(?:_\d{8}-\d{6})?(\..+)$", file)
                if m:
                    base_name = m.group(1) + m.group(2)
                    group_key = os.path.join(rel_dir, base_name)
                    version_groups.setdefault(group_key, []).append(full_path)

        # 2. Pro Gruppe entscheiden, was gelöscht wird
        for _, file_paths in version_groups.items():
            # Nach Änderungsdatum sortieren (neueste zuerst)
            file_paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
            # Nur zur dokumentation: dateien, die nicht gelöscht werden
            to_keep = file_paths[:self.keep_last_n]
            to_delete = [p for p in file_paths[self.keep_last_n:] if os.path.getmtime(p) < max_age]
            for path in to_delete:
                try:
                    os.remove(path)
                    logging.info(f"Gelöscht: {path}")
                    notify(f"Gelöscht: {path}")
                except FileNotFoundError:
                    pass

def start_monitoring(pairs):
    """
    pairs: Liste von (source_dir, archive_dir)
    """
    notify(f"Starten: File Versions Backup für {len(pairs)} Verzeichnisse")
    observers = []
    try:
        for source_dir, archive_dir, keep_last_n, max_age_day in pairs:
            event_handler = AutoArchiver(source_dir, archive_dir, keep_last_n, max_age_day)
            observer = Observer()
            observer.schedule(event_handler, source_dir, recursive=True)
            observer.start()
            observers.append(observer)
            logging.info(f"Überwache: {source_dir} - Archiv: {archive_dir}, behalten für {max_age_day} Tage, alte behalten: {keep_last_n}")
            notify(f"Überwache: {source_dir} - Archiv: {archive_dir}\nbehalten für {max_age_day} Tage, mind.: {keep_last_n} Stück")
        last_heartbeat = time.time()        
        while True:
            time.sleep(1)
            currentTime = time.time()
            if currentTime - last_heartbeat > 60:
                write_heartbeat()
                last_heartbeat = time.time()
    except KeyboardInterrupt:
        logging.info("Beende Überwachung...")
        for observer in observers:
            observer.stop()
    for observer in observers:
        observer.join()

# Verwendung:
#PAIRS = [
#    ("/home/ralfkuns/mnt/daten/code", "/mnt/intern2/fileVersionsBackUp/code", 3, 2),
#    ("/home/ralfkuns/mnt/daten/Allgemein/Finanzplanung", "/mnt/intern2/fileVersionsBackUp/Allgemein/Finanzplanung", 3, 60),
#    ("/home/ralfkuns/mnt/daten/RALF/Wissensdatenbank/WissensDBK", "/mnt/intern2/fileVersionsBackUp/WissensDBK", 3, 60)
#    # beliebig viele weitere Paare...
#]

PAIRS = [
    ("/home/ralfkuns/mnt/daten", "/mnt/intern2/fileVersionsBackUp/Daten", 3, 60),
    ("/home/ralfkuns/.config/autokey", "/mnt/intern2/fileVersionsBackUp/config_autokey", 3, 2),
    # beliebig viele weitere Paare...
]

start_monitoring(PAIRS)
