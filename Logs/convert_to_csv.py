import csv
import glob
import os

# Alle bereinigten .log-Dateien im aktuellen Ordner (und Unterordnern) finden
log_files = glob.glob("**/*.log", recursive=True)

for file_path in log_files:
    csv_path = os.path.splitext(file_path)[0] + ".csv"
    
    with open(file_path, mode="r", encoding="utf-8") as infile, \
         open(csv_path, mode="w", encoding="utf-8-sig", newline="") as outfile:
        
        writer = csv.writer(outfile, delimiter=";", quoting=csv.QUOTE_ALL)
        
        for line_num, line in enumerate(infile, start=1):
            line = line.rstrip("\r\n")
            if not line:
                continue
            
            # Header direkt übernehmen
            if line_num == 1:
                writer.writerow(line.split(";"))
                continue
            
            # Von links 3x trennen (Zeit, Datum, Titel) und von rechts 2x (Status, Link)
            # So bleiben Semikolons im Post-Inhalt oder Kommentar intakt
            left_parts = line.split(";", 3)
            zeit, datum, titel, rest = left_parts
            inhalt, verfasster_text, status, link = rest.rsplit(";", 3)
            
            writer.writerow([zeit, datum, titel, inhalt, verfasster_text, status, link])

    print(f"Konvertiert: {csv_path}")