import argparse
import csv
import json
from collections import Counter

from common import LABELS, ROOT

PRICE = {"gpt-6-luna": (0.10, 0.50), "gpt-6.1-sol": (2.0, 10.0)}
ALT_LABELS = {"aholddelhaize_05": "CONSISTENT"}


def groups(text):
    return [{int(p) for p in g.split("+")} for g in text.split(";") if g]


def hit(read, gs):
    return any(g <= set(read) for g in gs)


def load_last(path, setup=None):
    recs = {}
    for line in path.open(encoding="utf-8"):
        rec = json.loads(line)
        if setup and rec.get("setup_hash") != setup:
            raise SystemExit(f"{path.name}: record {rec['item_id']} has another setup hash")
        if rec.get("stop") == "error":
            print(f"warning: {path.name} {rec['item_id']} has an error record, it is skipped")
            continue
        recs[rec["item_id"]] = rec
    return recs


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "-"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", required=True)
    ap.add_argument("--model", default="gpt-6-luna")
    ap.add_argument("--runs", default="1,2,3")
    ap.add_argument("--alt-labels", action="store_true")
    args = ap.parse_args()

    gold = {r["claim_id"]: r for r in csv.DictReader(open(ROOT / "data" / "gold_set.csv", encoding="utf-8"))}
    gp = {r["claim_id"]: r for r in csv.DictReader(open(ROOT / "data" / "gold_pages.csv", encoding="utf-8"))}
    base = list(csv.DictReader(open(ROOT / "results" / "retrieval_baseline.csv", encoding="utf-8")))
    label = {k: r["label"] for k, r in gold.items()}
    if args.alt_labels:
        label.update(ALT_LABELS)
    ids = list(gold)
    n = len(ids)
    runs = [int(x) for x in args.runs.split(",")]
    agent = {k: load_last(ROOT / "results" / "agent" / f"{args.model}_{args.setup}_run{k}.jsonl", args.setup)
             for k in runs}
    missing = [(k, i) for k in runs for i in ids if i not in agent[k]]
    if missing:
        raise SystemExit(f"missing records: {missing}")
    old_files = {1: "gpt-6-luna__A.jsonl", 2: "gpt-6-luna__A_run2.jsonl", 3: "gpt-6-luna__A_run3.jsonl"}
    old = {k: load_last(ROOT / "results" / "llm" / f) for k, f in old_files.items()}
    right = {i: groups(gp[i]["gold_pages"]) for i in ids}
    okp = {i: right[i] + groups(gp[i]["acceptable_pages"]) for i in ids}
    nr = n * len(runs)

    lines = [f"# Agent results ({args.model}, setup {args.setup}, runs {args.runs})", ""]
    if args.alt_labels:
        lines += [f"Labels changed for this view: {ALT_LABELS}", ""]

    lines += ["## Labels", "", "| System | " + " | ".join(f"run {k}" for k in runs) + " | mean |",
              "|---|" + "---|" * (len(runs) + 1)]
    acc = [sum(agent[k][i]["pred"] == label[i] for i in ids) for k in runs]
    lines.append("| Agent, finds the table itself | " + " | ".join(f"{a}/{n}" for a in acc) + f" | {pct(sum(acc), nr)} |")
    acc_old = [sum(old[k][i]["pred"] == label[i] for i in ids) for k in (1, 2, 3)]
    lines.append("| Mode A, given the right table (same 49 claims) | " + " | ".join(f"{a}/{n}" for a in acc_old) +
                 f" | {pct(sum(acc_old), 3 * n)} |")
    always = sum(label[i] == "CONSISTENT" for i in ids)
    lines += [f"| Always CONSISTENT | {always}/{n} | | | {pct(always, n)} |", ""]

    lines += ["Per gold label (all runs together):", "", "| Label | recall | precision |", "|---|---|---|"]
    for lab in LABELS:
        tp = sum(agent[k][i]["pred"] == lab and label[i] == lab for k in runs for i in ids)
        gold_n = sum(label[i] == lab for k in runs for i in ids)
        pred_n = sum(agent[k][i]["pred"] == lab for k in runs for i in ids)
        lines.append(f"| {lab} | {tp}/{gold_n} ({pct(tp, gold_n)}) | {tp}/{pred_n} ({pct(tp, pred_n)}) |")
    lines.append("")

    a_only = sorted({i for k in runs for i in ids if agent[k][i]["pred"] != label[i]} -
                    {i for k in (1, 2, 3) for i in ids if old[k][i]["pred"] != label[i]})
    m_only = sorted({i for k in (1, 2, 3) for i in ids if old[k][i]["pred"] != label[i]} -
                    {i for k in runs for i in ids if agent[k][i]["pred"] != label[i]})
    lines += [f"Wrong at least once for the agent but never in mode A: {', '.join(a_only) or 'none'}",
              f"Wrong at least once in mode A but never for the agent: {', '.join(m_only) or 'none'}", ""]

    b5 = sum(1 for b in base if 0 < int(b["right_page_rank"]) <= 5)
    lines += ["## Finding the table", "",
              f"Baseline (06): one search with the claim text puts a right page in the top 5 for {b5}/{n} claims "
              f"({pct(b5, n)}). A claim that needs two pages (written 21+29) counts only if both are read.", "",
              "| Measure | " + " | ".join(f"run {k}" for k in runs) + " | mean |", "|---|" + "---|" * (len(runs) + 1)]

    def row(name, f):
        v = [sum(1 for i in ids if f(agent[k][i], i)) for k in runs]
        lines.append(f"| {name} | " + " | ".join(f"{x}/{n}" for x in v) + f" | {pct(sum(v), nr)} |")

    row("Read a right page", lambda r, i: hit(r["pages_read"], right[i]))
    row("Read a right or acceptable page", lambda r, i: hit(r["pages_read"], okp[i]))
    row("Cited a right or acceptable page it had read",
        lambda r, i: hit(set(r["pages"]) & set(r["pages_read"]), okp[i]))
    row("Right label and read a right or acceptable page", lambda r, i: r["pred"] == label[i] and hit(r["pages_read"], okp[i]))
    row("Right label without reading a right or acceptable page",
        lambda r, i: r["pred"] == label[i] and not hit(r["pages_read"], okp[i]))
    lines.append("")

    calls = [len(agent[k][i]["steps"]) for k in runs for i in ids]
    stops = Counter(agent[k][i]["stop"] for k in runs for i in ids)
    tin = sum(agent[k][i]["in_tokens"] for k in runs for i in ids)
    tout = sum(agent[k][i]["out_tokens"] for k in runs for i in ids)
    p_in, p_out = PRICE.get(args.model, (0, 0))
    cost = tin / 1e6 * p_in + tout / 1e6 * p_out
    lines += ["## Effort and cost", "",
              f"- Tool calls per claim: mean {sum(calls) / len(calls):.1f}, min {min(calls)}, max {max(calls)}",
              f"- How the agent stopped: {dict(stops)}",
              f"- Tokens: {tin} in, {tout} out, cost ${cost:.3f} for {len(runs)} runs (${cost / len(runs):.3f} per run)", ""]

    changed = [i for i in ids if len({agent[k][i]["pred"] for k in runs}) > 1]
    always_wrong = [i for i in ids if all(agent[k][i]["pred"] != label[i] for k in runs)]
    left = [sum(agent[k][i]["pred"] != label[i] for i in ids if i not in changed) for k in runs]
    lines += ["## Stability", "",
              f"- Label changed between runs: {len(changed)} claims ({', '.join(changed) or 'none'})",
              f"- Wrong in every run: {len(always_wrong)} ({', '.join(always_wrong) or 'none'})",
              f"- If a person checks the {len(changed)} claims whose label changed ({pct(len(changed), n)} of all), "
              f"errors left per run: {left}", ""]

    errs = []
    for k in runs:
        for i in ids:
            r = agent[k][i]
            if r["pred"] != label[i]:
                errs.append({"run": k, "item_id": i, "gold": label[i], "pred": r["pred"], "stop": r["stop"],
                             "calls": len(r["steps"]), "right_pages": gp[i]["gold_pages"],
                             "acceptable_pages": gp[i]["acceptable_pages"],
                             "pages_read": ";".join(map(str, r["pages_read"])),
                             "read_right_page": hit(r["pages_read"], right[i]),
                             "read_right_or_acceptable": hit(r["pages_read"], okp[i]),
                             "cited": ";".join(map(str, r["pages"])), "reason": r["reason"][:300]})
    lines += ["## Wrong answers", "",
              "| run | claim | gold | pred | stop | read right page | read right or acceptable | pages read |",
              "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {e['run']} | {e['item_id']} | {e['gold']} | {e['pred']} | {e['stop']} | {e['read_right_page']} | "
              f"{e['read_right_or_acceptable']} | {e['pages_read']} |" for e in errs]

    tag = "_alt" if args.alt_labels else ""
    (ROOT / "results" / f"agent_summary{tag}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if errs:
        with open(ROOT / "results" / f"agent_errors{tag}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(errs[0]))
            w.writeheader()
            w.writerows(errs)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
