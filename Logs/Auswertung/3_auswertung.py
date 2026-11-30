import json
import os
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, kruskal
from sklearn.metrics import cohen_kappa_score

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "output")
MASTER_PATH = os.path.join(OUT_DIR, "master_moltbook.csv")
CACHE_PATH = os.path.join(BASE_DIR, "judgments", "cache.jsonl")
HANDCODE_PATH = os.path.join(OUT_DIR, "validation_handcoded.csv")

# 1. Master-Daten und JSONL-Cache zusammenführen
master = pd.read_csv(MASTER_PATH, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
master["word_count"] = master["word_count"].astype(int)
master["char_count"] = master["char_count"].astype(int)

judgments = []
with open(CACHE_PATH, "r", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            obj = json.loads(line)
            j = obj["judgment"]
            judgments.append({
                "hash": obj["hash"],
                "judge_model": obj["model"],
                "ai_stance": j.get("stance", ""),
                "ai_tone": j.get("tone", ""),
                "ai_substance": j.get("substance", ""),
                "ai_reasoning": j.get("reasoning", ""),
            })

j_df = pd.DataFrame(judgments).drop_duplicates(subset=["hash"], keep="last")
merged = master.merge(j_df, on="hash", how="inner")

judged_path = os.path.join(OUT_DIR, "judged_comments.csv")
merged.to_csv(judged_path, sep=";", index=False, encoding="utf-8-sig")
print(f"Gespeichert: {judged_path} ({len(merged)} Zeilen)")

report_lines = []
report_lines.append("=== STUDIE 3 (MOLTBOOK) – STATISTISCHER AUSWERTUNGSREPORT ===\n")
report_lines.append(f"Bewertete Interaktionen total: N = {len(merged)}\n")

# 2. Kennzahlentabellen pro Bedingung & Chi-Quadrat-Tests
all_tables = []
for col in ["ai_stance", "ai_tone", "ai_substance"]:
    ct_abs = pd.crosstab(merged["condition"], merged[col])
    ct_pct = pd.crosstab(merged["condition"], merged[col], normalize="index") * 100

    chi2, p, dof, _ = chi2_contingency(ct_abs)
    n_total = ct_abs.values.sum()
    min_dim = min(ct_abs.shape) - 1
    cramers_v = np.sqrt(chi2 / (n_total * min_dim)) if min_dim > 0 else 0.0

    report_lines.append(f"\n--- Dimension: {col} ---")
    report_lines.append(ct_abs.to_string())
    report_lines.append("\nIn Prozent pro Bedingung:")
    report_lines.append(ct_pct.round(2).to_string())
    report_lines.append(f"\nChi-Quadrat-Test: chi2({dof}) = {chi2:.2f}, p = {p:.4e}, Cramers V = {cramers_v:.3f}\n")

    # Für kombinierte CSV aufbereiten
    temp = ct_abs.copy()
    temp.columns = [f"{col}_{c}_n" for c in temp.columns]
    temp_p = ct_pct.round(2).copy()
    temp_p.columns = [f"{col}_{c}_pct" for c in temp_p.columns]
    all_tables.extend([temp, temp_p])

# Deskriptive Textlänge (Wortanzahl) + Kruskal-Wallis-Test
wc_stats = merged.groupby("condition")["word_count"].agg(["count", "mean", "std", "median"]).round(2)
groups = [g["word_count"].values for _, g in merged.groupby("condition")]
h_stat, p_kw = kruskal(*groups)
report_lines.append("\n--- Wortanzahl pro Bedingung ---")
report_lines.append(wc_stats.to_string())
report_lines.append(f"\nKruskal-Wallis-Test (Wortanzahl): H = {h_stat:.2f}, p = {p_kw:.4e}\n")

kennzahlen_df = pd.concat([wc_stats] + all_tables, axis=1)
kennzahlen_path = os.path.join(OUT_DIR, "kennzahlen_bedingungen.csv")
kennzahlen_df.to_csv(kennzahlen_path, sep=";", encoding="utf-8-sig")
print(f"Gespeichert: {kennzahlen_path}")

# Inter-Run-Stabilität (pro Bedingung & Run)
run_ct = pd.crosstab([merged["condition"], merged["run"]], merged["ai_stance"], normalize="index").round(4) * 100
run_path = os.path.join(OUT_DIR, "kennzahlen_runs.csv")
run_ct.to_csv(run_path, sep=";", encoding="utf-8-sig")
print(f"Gespeichert: {run_path}")

# Hilfsfunktion für Gwets AC1 (analog zu Studie 1)
def gwets_ac1(y_true, y_pred, categories):
    y1 = np.asarray(y_true)
    y2 = np.asarray(y_pred)
    n = len(y1)
    q = len(categories)
    pa = np.mean(y1 == y2)
    pis = [(np.sum(y1 == c) + np.sum(y2 == c)) / (2.0 * n) for c in categories]
    pe = (1.0 / (q - 1.0)) * sum(pi_k * (1.0 - pi_k) for pi_k in pis)
    return (pa - pe) / (1.0 - pe) if pe < 1.0 else np.nan


CODEBOOK_CATEGORIES = {
    "stance": ["pro_sozial", "neutral", "kritisch_adversarial"],
    "tone": ["unterstuetzend", "sachlich", "herausfordernd"],
    "substance": ["substantiell", "oberflaechlich"],
}

# 3. Validierung gegen Handcodes (Cohens Kappa & Gwets AC1)
if os.path.exists(HANDCODE_PATH):
    hc = pd.read_csv(HANDCODE_PATH, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
    comp = hc.merge(
        merged[["hash", "condition", "run", "ai_stance", "ai_tone", "ai_substance", "ai_reasoning"]],
        on="hash",
        how="inner",
    )
    comp_path = os.path.join(OUT_DIR, "comparison_validation.csv")
    comp.to_csv(comp_path, sep=";", index=False, encoding="utf-8-sig")
    print(f"Gespeichert: {comp_path} ({len(comp)} validierte Zeilen)")

    report_lines.append("\n=== VALIDIERUNG GEGEN HANDCODES (COHENS KAPPA & GWETS AC1) ===")
    for dim, cats in CODEBOOK_CATEGORIES.items():
        h_col = f"human_{dim}"
        a_col = f"ai_{dim}"
        valid_rows = comp[(comp[h_col].str.strip() != "") & (comp[a_col].str.strip() != "")]
        if len(valid_rows) > 0:
            y_true = valid_rows[h_col].str.strip().str.lower()
            y_pred = valid_rows[a_col].str.strip().str.lower()
            kappa = cohen_kappa_score(y_true, y_pred)
            ac1 = gwets_ac1(y_true, y_pred, cats)
            acc = (y_true == y_pred).mean() * 100
            report_lines.append(
                f"{dim}: Cohens kappa = {kappa:.3f} | Gwets AC1 = {ac1:.3f} | Übereinstimmung = {acc:.1f}% (n = {len(valid_rows)})"
            )
else:
    report_lines.append("\nHinweis: validation_handcoded.csv noch nicht vorhanden -> Cohens Kappa übersprungen.")

report_text = "\n".join(report_lines)
report_path = os.path.join(OUT_DIR, "statistik_report.txt")
with open(report_path, "w", encoding="utf-8") as f:
    f.write(report_text)

print("\n" + report_text)