import argparse
import csv
import hashlib
import json
import os
import re

from agent_tools import read_page, search_pages
from common import LABELS, ROOT

PROMPTS = ROOT / "prompts"
OUT = ROOT / "results" / "agent"
NUDGE = "Submit your answer now."
LIMIT = "Tool limit reached. Submit your answer now with what you have."
FORCE = {"type": "function", "name": "submit_answer"}

TOOLS = [
    {"type": "function", "name": "search_pages",
     "description": "Search the report and return the 5 pages that best match the query, with a short snippet of each.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"],
                    "additionalProperties": False}},
    {"type": "function", "name": "read_page",
     "description": "Return the full text of one PDF page of the report.",
     "parameters": {"type": "object", "properties": {"page": {"type": "integer"}}, "required": ["page"],
                    "additionalProperties": False}},
    {"type": "function", "name": "submit_answer",
     "description": "Give the final answer. This ends the task.",
     "parameters": {"type": "object", "properties": {
         "label": {"type": "string", "enum": LABELS},
         "pages": {"type": "array", "items": {"type": "integer"}, "description": "PDF page numbers you used"},
         "evidence_rows": {"type": "array", "items": {"type": "string"},
                           "description": "The table rows you used, copied from the page"},
         "reason": {"type": "string"}},
         "required": ["label", "pages", "evidence_rows", "reason"], "additionalProperties": False}},
]


def load_env():
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def system_prompt():
    common = (PROMPTS / "common.txt").read_text()
    return (PROMPTS / "agent.txt").read_text() + common[common.index("Labels:"):]


def user_prompt(r):
    return f"Report: {r['company']}\nClaim: {r['claim']}\nContext: {r['context'] or '(none)'}"


def setup_hash(model, system, max_calls):
    parts = [model, system, (ROOT / "scripts" / "agent_tools.py").read_text(),
             (ROOT / "scripts" / "07_agent.py").read_text(), str(max_calls)]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:12]


def run_tool(company, name, args):
    try:
        if name == "search_pages":
            return json.dumps(search_pages(company, str(args.get("query", ""))))
        if name == "read_page":
            return read_page(company, int(args.get("page")))
        return f"Error: unknown tool {name}."
    except Exception as e:
        return f"Error: {e}"


def parse_args(text):
    try:
        args = json.loads(text or "{}")
        return args if isinstance(args, dict) else {}
    except json.JSONDecodeError:
        return {}


def answer(rec, args, stop):
    label = str(args.get("label", "")).strip().upper()
    pages = [p for p in args.get("pages", []) if isinstance(p, int)]
    rec.update(pred=label if label in LABELS else "INVALID", pages=pages,
               evidence_rows=args.get("evidence_rows", []), reason=args.get("reason", ""), stop=stop)
    return rec


def run_claim(client, model, system, r, max_calls):
    rec = {"item_id": r["claim_id"], "company": r["company"], "label": r["label"], "pred": "", "pages": [],
           "evidence_rows": [], "reason": "", "steps": [], "pages_read": [], "stop": "",
           "in_tokens": 0, "out_tokens": 0, "error": ""}

    def call(inp, **kw):
        resp = client.responses.create(model=model, instructions=system, input=inp, tools=TOOLS,
                                       parallel_tool_calls=False, **kw)
        rec["in_tokens"] += resp.usage.input_tokens
        rec["out_tokens"] += resp.usage.output_tokens
        return resp

    resp = call(user_prompt(r))
    while True:
        calls = [o for o in resp.output if o.type == "function_call"]
        if not calls:
            resp = call(NUDGE, previous_response_id=resp.id, tool_choice=FORCE)
            calls = [o for o in resp.output if o.type == "function_call" and o.name == "submit_answer"]
            if not calls:
                rec.update(pred="INVALID", stop="no_answer")
                return rec
            return answer(rec, parse_args(calls[0].arguments), "forced_no_call")
        c = calls[0]
        args = parse_args(c.arguments)
        if c.name == "submit_answer":
            return answer(rec, args, "answer")
        if len(rec["steps"]) >= max_calls:
            out = [{"type": "function_call_output", "call_id": c.call_id, "output": LIMIT}]
            resp = call(out, previous_response_id=resp.id, tool_choice=FORCE)
            sub = [o for o in resp.output if o.type == "function_call" and o.name == "submit_answer"]
            if not sub:
                rec.update(pred="INVALID", stop="no_answer")
                return rec
            return answer(rec, parse_args(sub[0].arguments), "forced_after_limit")
        result = run_tool(r["company"], c.name, args)
        step = {"tool": c.name, "args": args}
        if c.name == "search_pages" and not result.startswith("Error"):
            step["result"] = [x["page"] for x in json.loads(result)]
        if c.name == "read_page" and result.startswith("[PDF page"):
            rec["pages_read"].append(int(args["page"]))
        rec["steps"].append(step)
        out = [{"type": "function_call_output", "call_id": c.call_id, "output": result}]
        resp = call(out, previous_response_id=resp.id)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-6-luna")
    ap.add_argument("--ids", help="comma-separated claim ids")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--max-calls", type=int, default=10)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(ROOT / "data" / "gold_set.csv", encoding="utf-8")))
    if args.ids:
        keep = set(args.ids.split(","))
        rows = [r for r in rows if r["claim_id"] in keep]
    if args.limit:
        rows = rows[:args.limit]
    system = system_prompt()
    shash = setup_hash(args.model, system, args.max_calls)

    if args.dry_run:
        print(system)
        print("---")
        print(user_prompt(rows[0]))
        print(f"--- {len(rows)} claims, setup {shash}")
        return

    load_env()
    from openai import OpenAI
    client = OpenAI(max_retries=8)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{re.sub(r'[^A-Za-z0-9._-]', '_', args.model)}_{shash}_run{args.run}.jsonl"
    done = set()
    if out.exists():
        for line in out.open(encoding="utf-8"):
            rec = json.loads(line)
            if rec.get("stop") != "error":
                done.add(rec["item_id"])

    with out.open("a", encoding="utf-8") as f:
        for r in rows:
            if r["claim_id"] in done:
                continue
            try:
                rec = run_claim(client, args.model, system, r, args.max_calls)
            except Exception as e:
                rec = {"item_id": r["claim_id"], "company": r["company"], "label": r["label"], "pred": "",
                       "stop": "error", "error": str(e)[:300]}
            rec.update(model=args.model, run=args.run, setup_hash=shash, max_calls=args.max_calls)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            ok = "ok" if rec["pred"] == rec["label"] else "WRONG"
            print(f"{r['claim_id']}: {rec['pred'] or '-'} (gold {rec['label']}) {ok} | "
                  f"{len(rec.get('steps', []))} calls | read {rec.get('pages_read', [])} | {rec['stop']}")
    print("output:", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
