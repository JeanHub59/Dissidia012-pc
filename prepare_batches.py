import json
import re
from pathlib import Path

BATCH_SIZE = 100
TAG_STRIP = re.compile(r"<U\+[0-9A-Fa-f]{4}>|%\w+|\s+")

def needs_translation(text):
    if not text:
        return False
    cleaned = TAG_STRIP.sub("", text)
    # Ignore les chaînes sans lettres latines (ex: ponctuation seule ou japonais pur)
    return bool(re.search(r"[A-Za-z]", cleaned))

def main():
    mess_dir = Path("extracted_all/mess_pak")
    batch_dir = Path("batches")
    done_dir = Path("batches_done")
    batch_dir.mkdir(exist_ok=True)
    done_dir.mkdir(exist_ok=True)

    unique_map = {}
    ordered_texts = []

    for json_path in sorted(mess_dir.glob("mess_*.json")):
        data = json.loads(json_path.read_text(encoding="utf-8"))
        for sub in data["subtables"]:
            for entry in sub["entries"]:
                en = entry.get("en")
                if not needs_translation(en):
                    continue
                # Si déjà traduit proprement (différent de l'anglais), on passe
                if entry.get("fr") and entry["fr"] != en:
                    continue
                if en not in unique_map:
                    uid = f"S{len(ordered_texts):05d}"
                    unique_map[en] = uid
                    ordered_texts.append({"id": uid, "en": en, "fr": ""})

    # Sauvegarde le dictionnaire de correspondance
    (batch_dir / "_mapping.json").write_text(
        json.dumps(unique_map, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    total_batches = 0
    for i in range(0, len(ordered_texts), BATCH_SIZE):
        chunk = ordered_texts[i:i + BATCH_SIZE]
        total_batches += 1
        bname = batch_dir / f"batch_{total_batches:03d}.json"
        bname.write_text(json.dumps(chunk, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Déduplication terminée : {len(ordered_texts)} phrases uniques à traduire (au lieu de 16 430) !")
    print(f"Généré : {total_batches} lots dans le dossier 'batches/' (100 lignes par lot).")
    print("Instructions : glissez un fichier 'batches/batch_001.json' dans votre IA avec le contenu de 'PROMPT_A_COPIER.txt',")
    print("puis enregistrez la réponse JSON dans 'batches_done/batch_001.json' et lancez 'py import_batches.py'.")

if __name__ == "__main__":
    main()
