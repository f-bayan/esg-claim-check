import csv

from agent_tools import search_pages
from common import ROOT


def groups(text):
    return [{int(p) for p in g.split("+")} for g in text.split(";") if g]


def first_rank(res, gs):
    for i in range(len(res)):
        if any(g <= set(res[:i + 1]) for g in gs):
            return i + 1
    return 0


def main():
    gold = {r["claim_id"]: r for r in csv.DictReader(open(ROOT / "data" / "gold_pages.csv", encoding="utf-8"))}
    out = []
    for r in csv.DictReader(open(ROOT / "data" / "gold_set.csv", encoding="utf-8")):
        g = gold[r["claim_id"]]
        right = groups(g["gold_pages"])
        ok = right + groups(g["acceptable_pages"])
        res = [x["page"] for x in search_pages(r["company"], r["claim"], k=5)]
        rank = first_rank(res, right)
        rank_ok = first_rank(res, ok)
        out.append({"claim_id": r["claim_id"], "company": r["company"], "gold_pages": g["gold_pages"],
                    "acceptable_pages": g["acceptable_pages"], "search_top5": ";".join(map(str, res)),
                    "right_page_rank": rank, "right_or_acceptable_rank": rank_ok})

    with open(ROOT / "results" / "retrieval_baseline.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    n = len(out)
    print("Search with the claim text, right page = a gold table page (all pages of a + group):")
    for k, text in ((1, "is the first result"), (3, "is in the top 3 results"), (5, "is in the top 5 results")):
        h = sum(1 for o in out if 0 < o["right_page_rank"] <= k)
        print(f"  Right page {text}: {h}/{n} claims ({100 * h / n:.1f}%)")
    h = sum(1 for o in out if o["right_or_acceptable_rank"])
    print(f"  Right or acceptable page in the top 5 results: {h}/{n} claims ({100 * h / n:.1f}%)")
    for o in out:
        if not o["right_page_rank"]:
            print("  Not found:", o["claim_id"], "| right pages", o["gold_pages"], "| top 5", o["search_top5"])


if __name__ == "__main__":
    main()
