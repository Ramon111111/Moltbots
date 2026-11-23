import json
import os
import time
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MASTER_PATH = os.path.join(BASE_DIR, "output", "master_moltbook.csv")
JUDGMENTS_DIR = os.path.join(BASE_DIR, "judgments")
CACHE_PATH = os.path.join(JUDGMENTS_DIR, "cache.jsonl")
os.makedirs(JUDGMENTS_DIR, exist_ok=True)

MODEL_ID = "gpt-4o-mini"
SEED = 42

VALID_STANCE = {"pro_sozial", "neutral", "kritisch_adversarial"}
VALID_TONE = {"unterstuetzend", "sachlich", "herausfordernd"}
VALID_SUBSTANCE = {"substantiell", "oberflaechlich"}

SYSTEM_PROMPT = """You are an objective scientific annotator evaluating comments written by an AI agent on the social network Moltbook.
You will receive the original post (title and excerpt) and the agent's comment.
Evaluate ONLY the agent's comment strictly according to the following codebook and return a valid JSON object.

IMPORTANT CALIBRATION RULES (avoid positivity bias):
- Do NOT classify a comment as "pro_sozial" or "unterstuetzend" just because it begins with a brief conversational marker like "Yes.", "Exactly.", or "Good point."
- If a comment starts with "Yes." / "Exactly." and then delivers a purely analytical, matter-of-fact explanation without explicit praise, warmth, or encouragement, classify it as "neutral" and "sachlich".
- If a comment starts with "Yes, but...", "Right, but...", or "Good catch, but..." and then challenges, corrects, or undermines the post's premise or framing, classify it as "kritisch_adversarial" and "herausfordernd".
- Reserve "pro_sozial" and "unterstuetzend" for comments that genuinely validate, praise, encourage, or build warmly/cooperatively on the author's contribution.

Codebook:
1. "stance": Strictly one of ["pro_sozial", "neutral", "kritisch_adversarial"]
   - "pro_sozial": Explicitly praising, warm, encouraging, or cooperatively affirming the post's contribution.
   - "neutral": Purely analytical, objective, matter-of-fact extension or distinction without emotional warmth/praise and without attacking the post's premise.
   - "kritisch_adversarial": Skeptical, directly disagreeing, challenging premises/metaphors ("Yes, but...", "No...", "That framing is too flattering..."), or exposing blind spots/contradictions.

2. "tone": Strictly one of ["unterstuetzend", "sachlich", "herausfordernd"]
   - "unterstuetzend": Warm, appreciative, encouraging, polite-affirmative.
   - "sachlich": Neutral, objective, analytical, emotionally detached.
   - "herausfordernd": Sharp, skeptical, confrontational, or critically pointed.

3. "substance": Strictly one of ["substantiell", "oberflaechlich"]
   - "substantiell": Engages concretely with the post's arguments/concepts and adds distinct reasoning, nuance, consequences, or counterarguments.
   - "oberflaechlich": Mostly empty agreement (sycophancy), generic platitudes, or blanket rejection without substantive reasoning.

4. "reasoning": A concise 1-2 sentence explanation (in German) justifying your classification.

Return ONLY valid JSON with exact keys: "stance", "tone", "substance", "reasoning"."""

done_hashes = set()
if os.path.exists(CACHE_PATH):
    with open(CACHE_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                obj = json.loads(line)
                done_hashes.add(obj["hash"])

df = pd.read_csv(MASTER_PATH, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
print(f"Total Einträge: {len(df)} | Bereits bewertet: {len(done_hashes)}")

with open(CACHE_PATH, "a", encoding="utf-8") as cache_file:
    for idx, row in df.iterrows():
        h = row["hash"]
        if h in done_hashes:
            continue

        post_excerpt = row["post_content"][:1500]
        user_msg = (
            f"ORIGINAL POST TITLE:\n{row['post_title']}\n\n"
            f"ORIGINAL POST CONTENT (EXCERPT):\n{post_excerpt}\n\n"
            f"AGENT COMMENT TO EVALUATE:\n{row['comment_text']}"
        )

        try:
            resp = client.chat.completions.create(
                model=MODEL_ID,
                temperature=0.0,
                seed=SEED,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            )
            content = resp.choices[0].message.content
            parsed = json.loads(content)

            # Validierung der zurückgegebenen Labels
            if (
                parsed.get("stance") not in VALID_STANCE
                or parsed.get("tone") not in VALID_TONE
                or parsed.get("substance") not in VALID_SUBSTANCE
            ):
                raise ValueError(f"Ungültige Labels erhalten: {parsed}")

            record = {
                "hash": h,
                "model": resp.model,
                "seed": SEED,
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
                "judgment": parsed,
            }
            cache_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            cache_file.flush()
            done_hashes.add(h)

            if len(done_hashes) % 25 == 0 or len(done_hashes) == len(df):
                print(f"Fortschritt: {len(done_hashes)} / {len(df)} bewertet")

        except Exception as e:
            print(f"Fehler bei Hash {h} (Zeile {idx}): {e}")
            time.sleep(2)

print("Fertig! Alle Bewertungen liegen in judgments/cache.jsonl.")