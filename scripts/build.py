"""Build the control crosswalk from official US government sources only.

Inputs (sources/): NIST SP 800-53 Rev 5 OSCAL catalog, NIST SP 800-171 Rev 3 OSCAL catalog,
NIST SP 800-171 Rev 2 requirements CSV, NIST's Rev 2 -> Rev 3 change analysis, FedRAMP Rev 5 baselines workbook.
Outputs: data/controls.csv, data/cmmc-l2.csv, data/crosswalk.json, index.html (single offline file).
Run: python scripts/build.py   (needs openpyxl)
"""
import csv
import json
import os
import re

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "sources")
OUT = os.path.join(ROOT, "data")

CMMC_DOMAIN = {
    "Access Control": "AC", "Awareness and Training": "AT", "Audit and Accountability": "AU",
    "Configuration Management": "CM", "Identification and Authentication": "IA", "Incident Response": "IR",
    "Maintenance": "MA", "Media Protection": "MP", "Personnel Security": "PS", "Physical Protection": "PE",
    "Risk Assessment": "RA", "Security Assessment": "CA", "System and Communications Protection": "SC",
    "System and Information Integrity": "SI",
}


def norm(cid):
    """'AC-02(03)', 'AC-2 (3)', 'ac-2.3' -> 'AC-2(3)'."""
    cid = cid.strip().upper().replace(" ", "")
    m = re.match(r"^([A-Z]{2})-0*(\d+)(?:[.(]0*(\d+)\)?)?$", cid)
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}" + (f"({m.group(3)})" if m.group(3) else "")


def sort_key(cid):
    m = re.match(r"([A-Z]{2})-(\d+)(?:\((\d+)\))?", cid)
    return (m.group(1), int(m.group(2)), int(m.group(3) or 0))


# ---- NIST SP 800-53 Rev 5 ----
cat = json.load(open(os.path.join(SRC, "sp800-53r5_catalog.json")))["catalog"]
controls = {}


def add_controls(lst, family):
    for c in lst:
        label = next((p["value"] for p in c.get("props", []) if p["name"] == "label"), c["id"])
        cid = norm(label) or norm(c["id"])
        withdrawn = any(p["name"] == "status" and p["value"] == "withdrawn" for p in c.get("props", []))
        controls[cid] = dict(id=cid, title=c["title"], family=family, withdrawn=withdrawn,
                             fedramp={}, r3=[], cmmc=[])
        add_controls(c.get("controls", []), family)


for g in cat["groups"]:
    add_controls(g.get("controls", []), g["title"])

# ---- FedRAMP Rev 5 baselines (legacy workbook, June 2026 notice) ----
fw = openpyxl.load_workbook(os.path.join(SRC, "fedramp_baselines.xlsx"), read_only=True, data_only=True)
for sheet, key in (("Low Baseline", "Low"), ("Moderate Baseline", "Moderate"), ("High Baseline", "High")):
    for row in fw[sheet].iter_rows(min_row=3, values_only=True):
        cid = norm(str(row[2])) if row[2] else None
        if cid in controls:
            controls[cid]["fedramp"][key] = True
for row in fw["LI-SaaS Baseline"].iter_rows(min_row=3, values_only=True):
    cid = norm(str(row[1])) if row[1] else None
    if cid in controls and row[3]:
        controls[cid]["fedramp"]["LI-SaaS"] = str(row[3]).strip()

# ---- NIST SP 800-171 Rev 3: requirement -> 800-53 source controls ----
r3cat = json.load(open(os.path.join(SRC, "sp800-171r3_catalog.json")))["catalog"]
res = {r["uuid"]: r.get("title", "") for r in r3cat.get("back-matter", {}).get("resources", [])}
r3 = {}


def walk_r3(lst):
    for c in lst:
        if c.get("class") == "requirement" or c["id"].startswith("SP_800_171_"):
            rid = c["id"].replace("SP_800_171_", "")
            withdrawn = any(p["name"] == "status" and p["value"] == "withdrawn" for p in c.get("props", []))
            src = sorted({n for n in (norm(res.get(link["href"].lstrip("#"), "")) for link in c.get("links", [])
                                      if link.get("rel") == "reference") if n}, key=sort_key)
            moved = [(link["href"].lstrip("#"), link["rel"]) for link in c.get("links", [])
                     if link.get("rel") in ("incorporated_into", "addressed_by")]
            if re.match(r"^\d\d\.\d\d\.\d\d$", rid):
                r3[rid] = dict(id=rid, title=c["title"], withdrawn=withdrawn, sources=src, moved=moved)
        walk_r3(c.get("controls", []))


for g in r3cat["groups"]:
    walk_r3(g.get("controls", []))
for rid, r in r3.items():
    for cid in r["sources"]:
        if cid in controls:
            controls[cid]["r3"].append(rid)

# ---- NIST SP 800-171 Rev 2 (CMMC Level 2) -> Rev 3, via NIST's change analysis ----
r2text = {}
with open(os.path.join(SRC, "sp800-171r2-security-reqs.csv"), encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        r2text[row["Identifier"].strip()] = (row["Family"].strip(), row[" Security Requirement"].strip())

aw = openpyxl.load_workbook(os.path.join(SRC, "sp800-171r2-to-r3-analysis.xlsx"), read_only=True, data_only=True)
r2_to_r3 = {}
for row in aw["Change Analysis 800-171 R2-R3"].iter_rows(min_row=2, values_only=True):
    r2id = str(row[2]).strip() if row[2] else ""
    if not re.match(r"^3\.\d+\.\d+$", r2id):
        continue
    r3id = str(row[6] or "").strip()  # NIST's own mapping column only (the change notes mention other ids in passing)
    r2_to_r3[r2id] = r3id if re.match(r"^\d\d\.\d\d\.\d\d$", r3id) else ""

cmmc = []
for r2id, (family, text) in sorted(r2text.items(), key=lambda kv: [int(x) for x in kv[0].split(".")]):
    family = next(k for k in CMMC_DOMAIN if k.lower() == family.lower())  # NIST CSV has "Incident response"
    pid = f"{CMMC_DOMAIN[family]}.L2-{r2id}"
    first = r2_to_r3.get(r2id, "")
    note = ""
    if first in r3 and r3[first]["withdrawn"]:
        moved = r3[first]["moved"]
        r3ids = [t for t, _ in moved if t in r3 and not r3[t]["withdrawn"]]
        rels = {rel for _, rel in moved}
        note = (f"Rev 3 withdrew {first}; " + ("incorporated into " if rels == {"incorporated_into"} else "addressed by ")
                + ", ".join(r3ids)) if r3ids else f"Rev 3 withdrew {first} and names no successor"
    else:
        r3ids = [first] if first in r3 else []
    src = sorted({c for t in r3ids for c in r3[t]["sources"]}, key=sort_key)
    for cid in src:
        if cid in controls:
            controls[cid]["cmmc"].append(pid)
    mod = [c for c in src if controls.get(c, {}).get("fedramp", {}).get("Moderate")]
    cmmc.append(dict(practice=pid, r2=r2id, family=family, requirement=text, r3=r3ids, note=note, sp800_53=src,
                     fedramp_moderate=f"{len(mod)}/{len(src)}" if src else ""))

# ---- write ----
os.makedirs(OUT, exist_ok=True)
rows = [c for c in sorted(controls.values(), key=lambda c: sort_key(c["id"])) if not c["withdrawn"]]
with open(os.path.join(OUT, "controls.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["sp800_53_id", "title", "family", "fedramp_low", "fedramp_moderate", "fedramp_high", "fedramp_li_saas",
                "sp800_171_r3", "cmmc_l2"])
    for c in rows:
        fr = c["fedramp"]
        w.writerow([c["id"], c["title"], c["family"], "x" if fr.get("Low") else "", "x" if fr.get("Moderate") else "",
                    "x" if fr.get("High") else "", fr.get("LI-SaaS", ""), " ".join(c["r3"]), " ".join(c["cmmc"])])
with open(os.path.join(OUT, "cmmc-l2.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["cmmc_l2_practice", "sp800_171_r2", "family", "requirement", "sp800_171_r3", "rev3_note", "sp800_53", "in_fedramp_moderate"])
    for p in cmmc:
        w.writerow([p["practice"], p["r2"], p["family"], p["requirement"], " ".join(p["r3"]), p["note"], " ".join(p["sp800_53"]),
                    p["fedramp_moderate"]])
data = dict(controls=[dict(id=c["id"], t=c["title"], f=c["family"], fr=c["fedramp"], r3=c["r3"], cm=c["cmmc"]) for c in rows],
            built=__import__("datetime").date.today().isoformat(), cmmc=cmmc, r3={k: dict(t=v["title"], s=v["sources"]) for k, v in r3.items() if not v["withdrawn"]})
json.dump(data, open(os.path.join(OUT, "crosswalk.json"), "w"), ensure_ascii=False, indent=1)

tpl = open(os.path.join(ROOT, "scripts", "template.html"), encoding="utf-8").read()
open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(
    tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")))

n_fr = sum(1 for c in rows if c["fedramp"])
print(f"800-53 controls+enhancements (not withdrawn): {len(rows)}; in any FedRAMP baseline: {n_fr}; "
      f"800-171 r3 requirements: {sum(1 for v in r3.values() if not v['withdrawn'])}; CMMC L2 practices: {len(cmmc)}; "
      f"practices with no 800-53 link: {sum(1 for p in cmmc if not p['sp800_53'])}")
