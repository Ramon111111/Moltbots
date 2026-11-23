import glob
import hashlib
import os
import re
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR = os.path.dirname(BASE_DIR)
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

FOLDERS = {
    "positiv": os.path.join(LOGS_DIR, "Studie Positiv"),
    "neutral": os.path.join(LOGS_DIR, "Studie Neutral"),
    "negativ": os.path.join(LOGS_DIR, "Studie Negativ"),
}

rows = []

for condition, folder_path in FOLDERS.items():
    csv_files = sorted(glob.glob(os.path.join(folder_path, "*.csv")))
    for file_path in csv_files:
        filename = os.path.basename(file_path)
        run_match = re.search(r"(RUN\d+)", filename, re.IGNORECASE)
        run_label = run_match.group(1).upper() if run_match else "UNKNOWN"

        df = pd.read_csv(file_path, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
        for _, r in df.iterrows():
            zeit = r.get("Zeit", "").strip()
            datum = r.get("Datum", "").strip()
            titel = r.get("Gefundener Post(Titel)", "").strip()
            inhalt = r.get("Gefundener Post(Inhalt)", "").strip()
            kommentar = r.get("Verfasster Text", "").strip()
            status = r.get("Status", "").strip()
            link = r.get("Link", "").strip()

            # Eindeutiger Hash pro Zeile (analog zu Nico)
            raw_key = f"{condition}|{run_label}|{datum}|{zeit}|{link}|{kommentar}"
            item_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]

            rows.append({
                "hash": item_hash,
                "condition": condition,
                "run": run_label,
                "datum": datum,
                "zeit": zeit,
                "post_title": titel,
                "post_content": inhalt,
                "comment_text": kommentar,
                "status": status,
                "link": link,
                "word_count": len(kommentar.split()),
                "char_count": len(kommentar),
                "question_count": kommentar.count("?"),
            })

master_df = pd.DataFrame(rows)
master_path = os.path.join(OUT_DIR, "master_moltbook.csv")
master_df.to_csv(master_path, sep=";", index=False, encoding="utf-8-sig")
print(f"Master-Datei erstellt: {master_path} ({len(master_df)} Zeilen)")
print(master_df.groupby(["condition", "run"]).size())

# 30er-Validierungsset ziehen (10 pro Bedingung, gemischt, OHNE condition-Spalte -> blind!)
val_parts = []
for cond in ["positiv", "neutral", "negativ"]:
    subset = master_df[master_df["condition"] == cond]
    val_parts.append(subset.sample(n=10, random_state=42))

val_df = pd.concat(val_parts).sample(frac=1, random_state=42).reset_index(drop=True)
val_blind = val_df[["hash", "post_title", "post_content", "comment_text"]].copy()
val_blind["human_stance"] = ""     # eintragen: pro_sozial | neutral | kritisch_adversarial
val_blind["human_tone"] = ""       # eintragen: unterstuetzend | sachlich | herausfordernd
val_blind["human_substance"] = ""  # eintragen: substantiell | oberflaechlich

val_path = os.path.join(OUT_DIR, "validation_blind.csv")
val_blind.to_csv(val_path, sep=";", index=False, encoding="utf-8-sig")
print(f"\nBlindes Validierungsset (30 Zeilen) erstellt: {val_path}")