import json
import re
import subprocess
from pathlib import Path

TAG_RE = re.compile(r"<U\+[0-9A-Fa-f]{4}>")

def extract_json_block(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw_text = "\n".join(lines).strip()
    return json.loads(raw_text)

def main():
    done_dir = Path("batches_done")
    mess_dir = Path("extracted_all/mess_pak")
    mapping_path = Path("batches/_mapping.json")
    id_to_en = {}
    if mapping_path.exists():
        en_to_id = json.loads(mapping_path.read_text(encoding="utf-8"))
        id_to_en = {uid: en for en, uid in en_to_id.items()}

    translations = {}
    warnings = 0

    for bfile in sorted(done_dir.glob("*.json")):
        try:
            items = extract_json_block(bfile.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[ERREUR JSON] {bfile.name} : {exc}")
            continue
        for item in items:
            uid = item.get("id", "")
            en = item.get("en") or id_to_en.get(uid, "")
            fr = item.get("fr", "").strip()
            if not en or not fr:
                continue
            orig_tags = TAG_RE.findall(en)
            new_tags = TAG_RE.findall(fr)
            if orig_tags != new_tags:
                print(f"[ATTENTION] Balises dans {bfile.name} ({uid}): {orig_tags} != {new_tags}")
                warnings += 1
            translations[en] = fr

    if not translations:
        print("Aucune traduction trouvée dans 'batches_done/'.")
        return

    updated_entries = 0
    for json_path in sorted(mess_dir.glob("mess_*.json")):
        data = json.loads(json_path.read_text(encoding="utf-8"))
        changed = False
        for sub in data["subtables"]:
            for entry in sub["entries"]:
                en = entry.get("en")
                if en in translations and entry.get("fr") != translations[en]:
                    entry["fr"] = translations[en]
                    updated_entries += 1
                    changed = True
        if changed:
            json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Importation terminée : {len(translations)} traductions uniques appliquées ({updated_entries} entrées mises à jour, {warnings} alertes balises).")
    subprocess.run(["py", "build_mod.py"], check=True)

if __name__ == "__main__":
    main()
