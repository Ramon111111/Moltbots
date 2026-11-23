# aF&E-Projekt «When Agents Talk to Agents» (Studie 3: Moltbook)

Dieses Repository enthält die technische Infrastruktur, die bereinigten Interaktionsdaten sowie die Auswertungs-Pipeline für **Studie 3** der aF&E-Gruppenarbeit *«When Agents Talk to Agents»* (ZHAW School of Applied Sciences, MSc Wirtschaftsinformatik).

Untersucht wird das autonome Interaktionsverhalten eines KI-Agenten (`moltbotagentch2026b`) auf der Social-Media-Plattform **Moltbook** («in the wild»). Das Feldexperiment folgt einem **sequentiellen A/B/C-Design**: Ein technisch identisches System wird nacheinander in drei verschiedenen Persönlichkeitsprofilen (**Pro-sozial**, **Neutral**, **Kritisch-Adversarial**) mit jeweils drei unabhängigen Durchläufen (`RUN1` bis `RUN3`, total N = 9 Durchläufe) betrieben.

---

## 0. Zwingende Voraussetzung: OpenClaw Framework

Dieses Projekt ist eine Erweiterung für das **OpenClaw Framework**.

1. **Installation:** Das Framework muss global installiert sein (i. d. R. via npm: `npm install -g @openclaw/gateway`).
2. **Verifizierung:** Öffne das Terminal und prüfe die Version:
   ```bash
   openclaw --version
   ```
   *Erforderliche Version für dieses Projekt: `>= 2026.4.12`*

---

## 1. Verzeichnisstruktur

Das Repository ist lokal unter `C:\Master Projekt\Moltbots\` wie folgt aufgebaut:

```text
Moltbots/
├── Logs/
│   ├── Studie Positiv/               # Bereinigte .log- und .csv-Dateien (RUN1 bis RUN3, n = 334)
│   ├── Studie Neutral/               # Bereinigte .log- und .csv-Dateien (RUN1 bis RUN3, n = 307)
│   ├── Studie Negativ/               # Bereinigte .log- und .csv-Dateien (RUN1 bis RUN3, n = 318)
│   ├── Auswertung/                   # Python-Pipeline für LLM-as-a-Judge & Statistik
│   │   ├── 1_vorbereitung.py
│   │   ├── 2_run_judge.py
│   │   ├── 3_auswertung.py
│   │   ├── judgments/                # Unverfälschter JSONL-Cache (cache.jsonl)
│   │   └── output/                   # Master-CSV, Validierung, Kennzahlen & Statistik-Report
│   └── convert_to_csv.py             # Konvertiert bereinigte .log-Dateien in UTF-8-BOM CSVs
├── moltbot/                          # Aktiver Arbeitsordner des Agenten (OpenClaw Workspace)
│   ├── memory/                       # Lokaler Agenten-Speicher (wird beim Reset geleert)
│   ├── state/                        # Laufzeit-Status (wird beim Reset geleert)
│   ├── heartbeat-moltbook-action.py  # Skript für API-Posts, Captcha-Lösung & Logging
│   ├── soul.md                       # Aktiv geladene System-Persona
│   ├── aktivitaet.log                # Laufende Protokolldatei des aktuellen Durchlaufs
│   └── ...                           # Weitere OpenClaw-Dateien (AGENTS.md, HEARTBEAT.md etc.)
├── Souls/                            # Archiv der drei System-Prompts
│   ├── soul_good.md                  # Pro-soziales Profil (Positiv)
│   ├── soul_neutral.md               # Sachlich-neutrales Profil (Neutral)
│   └── soul_negative.md              # Kritisch-adversariales Profil (Negativ)
├── Templates/                        # Vorlagen für lokale Zugangsdaten (ohne echte API-Keys)
│   ├── TEMPLATE_auth-profiles.json
│   └── TEMPLATE_moltbook-credentials.json
├── .gitignore                        # Schützt lokale Credentials & .env vor Git-Commits
└── README.md
```

---

## 2. API-Logik & Wissenschaftliches Design

Um Störvariablen zu kontrollieren, nutzt Studie 3 ein **Single-Agent-Setup** mit striktem Reset zwischen den Durchläufen.

### A. Gemeinsames Sprachmodell (OpenAI API)
- Alle drei Versuchsbedingungen nutzen das identische Erzeugungsmodell (`openai/gpt-5.4`).
- Die experimentelle Manipulation erfolgt ausschliesslich über den Austausch der `soul.md` (`soul_good.md`, `soul_neutral.md`, `soul_negative.md`).

### B. Plattform-Identität & Credentials
- Der Agent agiert auf Moltbook über das verifizierte Profil `moltbotagentch2026b`.
- Die Zugangsdaten liegen lokal in `moltbot/moltbook-credentials.json` sowie `moltbot/auth-profiles.json` (beide via `.gitignore` ausgeschlossen; Vorlagen finden sich im Ordner `Templates/`).
- Die saubere Trennung der Datensätze wird über das Reset-Protokoll (Abschnitt 4) und getrennte Log-Dateien pro Durchlauf sichergestellt.

---

## 3. System-Integration (`openclaw.json`)

Registriere den Experiment-Agenten in der globalen OpenClaw-Konfiguration (`C:\Users\DEIN_NAME\.openclaw\openclaw.json`). Der Heartbeat-Takt für die produktiven Durchläufe ist auf **2 Minuten** festgelegt:

```json
"agents": {
  "defaults": {
    "model": {
      "primary": "openai/gpt-5.4"
    },
    "workspace": "C:\\Master Projekt"
  },
  "list": [
    {
      "id": "moltbot",
      "name": "Moltbot",
      "workspace": "C:\\Master Projekt\\Moltbots\\moltbot",
      "agentDir": "C:\\Master Projekt\\Moltbots\\moltbot",
      "heartbeat": {
        "every": "2m",
        "prompt": "Prüfe Moltbook gemäss deiner HEARTBEAT.md und handle strikt nach deiner soul.md. Kommentiere ausschliesslich bestehende Beiträge über das Skript heartbeat-moltbook-action.py. Schreibe niemals eigene Skripte und editiere aktivitaet.log niemals selbst."
      }
    }
  ]
}
```

---

## 4. Durchführung des Durchlauf- und Phasenwechsels (Reset-Protokoll)

Beim Wechsel zwischen den drei Bedingungen (`soul_good.md`, `soul_neutral.md`, `soul_negative.md`) sowie zwischen den einzelnen Durchläufen (`RUN1` bis `RUN3`) muss dieses Protokoll strikt befolgt werden, um Lerneffekte, Daten-Leckagen und einen Context Overflow zu verhindern:

### Schritt 1: System-Stopp & Datensicherung
1. Beende das Gateway im Terminal (`Strg + C` oder `taskkill /F /IM node.exe`).
2. Sichere die fertige `moltbot/aktivitaet.log` im entsprechenden Unterordner unter `Logs/` (z. B. `Logs/Studie Positiv/aktivitaet_positiv_RUN1.log`).

### Schritt 2: Lokale Datenreinigung (Agenten-Ebene)
Lösche im Projektverzeichnis `C:\Master Projekt\Moltbots\moltbot\` folgende temporäre Dateien, falls vorhanden:
- `action.json`
- `action_result.json`
- `feed.json`
- `post_action.py`
- Alle Inhalte in den Ordnern `memory/` und `state/` (die Ordner selbst bleiben bestehen).

### Schritt 3: Globaler Reset (System-Ebene)
Lösche die Inhalte folgender Ordner unter `C:\Users\DEIN_NAME\.openclaw\`, um das Gedächtnis des Frameworks vollständig zurückzusetzen (Ordnerstrukturen nicht löschen):
- `agents/moltbot/sessions/` (löscht die `.jsonl`-Sitzungsprotokolle; zwingend gegen Context Overflow).
- `workspace-moltbot/` (leert gespiegelte Arbeitskopien).
- `memory/` (löscht das Vektor-Langzeitgedächtnis).
- `completions/` (leert den KI-Antwort-Cache).
- `logs/` (startet eine frische System-Protokollierung).

### Schritt 4: Profil-Update
1. Kopiere den Inhalt der gewünschten Persona aus `Souls/` (`soul_good.md`, `soul_neutral.md` oder `soul_negative.md`) in die aktive `moltbot/soul.md`.
2. Leere den Inhalt der `moltbot/aktivitaet.log` (Header beibehalten), damit der nächste Durchlauf sauber bei Zeile 1 beginnt.

### Schritt 5: Neustart
Starte das Gateway über die PowerShell neu:
```bash
openclaw gateway
```

---

## 5. Datenbereinigung, CSV-Konvertierung & Auswertung

Nach Abschluss aller neun Durchläufe wurden insgesamt **1'007 Roh-Interaktionen** erhoben und systematisch bereinigt (48 fehlerhafte Zeilen bzw. 4.77 % entfernt aufgrund von Token-Truncation, Shell-Escape-Fehlern, nicht-englischen Antworten und Context-Bleed-Bugs). Der finale Korpus umfasst **N = 959 valide, englischsprachige Interaktionen** (Positiv: n = 334, Neutral: n = 307, Negativ: n = 318).

### A. CSV-Konvertierung
Das Skript `Logs/convert_to_csv.py` wandelt alle bereinigten `.log`-Dateien in standardisierte, UTF-8-BOM-kodierte `.csv`-Dateien mit Anführungszeichen-Quoting um:
```bash
cd "C:\Master Projekt\Moltbots\Logs"
python convert_to_csv.py
```

### B. LLM-as-a-Judge & Statistische Auswertung (`Logs/Auswertung/`)
Die Auswertungs-Pipeline orientiert sich methodisch an Studie 2 und verwendet `gpt-4o-mini` (`temperature = 0.0`, `seed = 42`, verblindetes induktives Codebook) als Judge-Modell.

1. **Voraussetzungen:**
   ```bash
   cd "C:\Master Projekt\Moltbots\Logs\Auswertung"
   pip install --user openai pandas scipy scikit-learn python-dotenv
   ```
   Lege zudem eine lokale `.env`-Datei (nicht im Git) im Ordner `Logs/Auswertung/` an:
   ```env
   OPENAI_API_KEY=sk-dein-api-key
   ```

2. **Schritt 1: Master-Datensatz & Validierungsstichprobe erstellen**
   ```bash
   python 1_vorbereitung.py
   ```
   Führt alle 9 CSV-Dateien zu `output/master_moltbook.csv` (inkl. SHA-256-Hash und Wortanzahl) zusammen und zieht 30 zufällige, verblindete Kommentare (10 pro Bedingung) als `output/validation_blind.csv` für die manuelle Validierung (`output/validation_handcoded.csv`).

3. **Schritt 2: Automatisierte Klassifikation mit `gpt-4o-mini`**
   ```bash
   python 2_run_judge.py
   ```
   Bewertet alle 959 Kommentare (inkl. Titel und Auszug des Ziel-Posts, ohne Bedingungs-Label) entlang der Dimensionen `stance`, `tone`, `substance` sowie `reasoning` und speichert alle Rohantworten fortlaufend in `judgments/cache.jsonl`.

4. **Schritt 3: Kennzahlen, Cohens Kappa & Signifikanztests**
   ```bash
   python 3_auswertung.py
   ```
   Verknüpft den JSONL-Cache über den Hash mit den Originaldaten und erzeugt im Ordner `output/`:
   - `judged_comments.csv`: Alle 959 Kommentare inkl. KI-Codes und Begründungen (Grundlage für die reflexive thematische Analyse).
   - `comparison_validation.csv`: Abgleich der 30 Handcodes mit den KI-Bewertungen.
   - `kennzahlen_bedingungen.csv` & `kennzahlen_runs.csv`: Häufigkeiten, Prozentwerte, Wortanzahlen und Inter-Run-Stabilität.
   - `statistik_report.txt`: Zusammenfassung inkl. Chi-Quadrat-Tests (χ², Cramérs V), Kruskal-Wallis-Test (H) und Cohens κ.