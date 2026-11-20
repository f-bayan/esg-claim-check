import csv
import re

from agent_tools import load_pages, tokens
from common import ROOT

OFFSETS = {"prosus": 2, "postnl": 2, "aholddelhaize": -76}
PROPOSED = {
    "adyen_01": ("103", "104 repeats the claim in running text"),
    "adyen_02": ("103", "104 repeats the claim in running text"),
    "adyen_04": ("103", "105 repeats the claim in running text"),
    "aholddelhaize_05": ("18;29", "18 has a table with Scope 1 and 2 and the refrigerant share"),
    "akzonobel_05": ("74", "45 has no table row"),
    "asml_01": ("175", "158 is a chart, 163 and 164 are text and charts"),
    "asml_02": ("175", "158 is a chart, 163 and 164 are text and charts"),
    "postnl_01": ("173;201;286", "173 and 286 are summary tables with the Scope 1 row"),
    "postnl_03": ("173;201;286", "173 and 286 are summary tables with the Scope 3 row"),
    "asml_05": ("175", "3 and 169 have no table row"),
    "kpn_02": ("96;100", "100 has the same Scope 1 row without the target column"),
    "postnl_05": ("8;173;199;286", "28 and 33 are common numbers, other pages only match by chance"),
    "aholddelhaize_02": ("21+29", "needs both: 21 is the target table, 29 has the data"),
    "heineken_02": ("174;175", "174 is a progress table with -38% and -34%, found by the agent"),
    "heineken_03": ("174;175", "174 is a progress table with -23% and -23%, found by the agent"),
}
ACCEPTABLE = {"asml_01": "158", "asml_02": "158", "prosus_04": "7"}


def row_numbers(row, header):
    cols = header.split("|")
    cells = row.split("|")
    nums = []
    for j, c in enumerate(cells[1:], 1):
        if j < len(cols) and "change" in cols[j].lower():
            continue
        c = re.sub(r"\(\d{4}\)", "", c)
        nums += re.findall(r"\d[\d,. ]*\d|\d", c)
    return [tokens(n.replace(",", ""))[-1] for n in nums if tokens(n)]


def main():
    keys = {r["claim_id"]: [int(x) for x in r["key_rows"].split(";")]
            for r in csv.DictReader(open(ROOT / "data" / "key_rows.csv", encoding="utf-8"))}
    out = []
    for r in csv.DictReader(open(ROOT / "data" / "gold_set.csv", encoding="utf-8")):
        rows = r["evidence"].split("\n")
        key = [rows[i] for i in keys[r["claim_id"]]]
        header = next(x for x in rows if "|" in x)
        nums = sorted({n for row in key for n in row_numbers(row, header)})
        pages = load_pages(r["company"])
        mapped = int(r["page_table"]) + OFFSETS.get(r["company"], 0)
        strong = [n for n in nums if n != "0"]
        found = [i + 1 for i, p in enumerate(pages) if strong and set(strong) <= set(tokens(p))]
        cands = sorted({mapped, *found})
        lines = []
        for pg in cands:
            for line in pages[pg - 1].splitlines():
                lt = set(tokens(line))
                if strong and sum(n in lt for n in strong) >= min(2, len(strong)):
                    lines.append(f"p{pg}: {' '.join(line.split())[:110]}")
        out.append({"claim_id": r["claim_id"], "label": r["label"], "claim": r["claim"][:160],
                    "key_rows": " || ".join(key), "numbers_checked": " ".join(strong),
                    "printed_page": r["page_table"], "mapped_pdf_page": mapped,
                    "candidate_pages": ";".join(map(str, cands)), "lines_found": " || ".join(lines[:6]),
                    "proposed_pages": PROPOSED.get(r["claim_id"], (";".join(map(str, cands)), ""))[0],
                    "why": PROPOSED.get(r["claim_id"], ("", ""))[1],
                    "acceptable_pages": ACCEPTABLE.get(r["claim_id"], ""),
                    "ok": "", "correct_pages": "", "note": ""})
    path = ROOT / "data" / "gold_pages_review.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    with open(ROOT / "data" / "gold_pages.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["claim_id", "company", "gold_pages", "acceptable_pages"])
        for o, r in zip(out, csv.DictReader(open(ROOT / "data" / "gold_set.csv", encoding="utf-8"))):
            w.writerow([o["claim_id"], r["company"], o["proposed_pages"], o["acceptable_pages"]])
    print("wrote", path.relative_to(ROOT), "and data/gold_pages.csv,", len(out), "claims,",
          sum(1 for o in out if o["why"]), "with a note")


if __name__ == "__main__":
    main()
