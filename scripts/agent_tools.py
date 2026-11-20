import json
import math
import re
import subprocess
from collections import Counter

from common import ROOT

REPORTS = ROOT / "reports"
CACHE = REPORTS / "pages"
_pages = {}
_index = {}


def load_pages(company):
    if company in _pages:
        return _pages[company]
    path = CACHE / f"{company}.json"
    if path.exists():
        pages = json.loads(path.read_text(encoding="utf-8"))
    else:
        out = subprocess.run(["pdftotext", "-layout", str(REPORTS / f"{company}.pdf"), "-"],
                             capture_output=True, text=True, check=True).stdout
        pages = out.split("\f")
        if pages and not pages[-1].strip():
            pages = pages[:-1]
        CACHE.mkdir(exist_ok=True)
        path.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    _pages[company] = pages
    return pages


def tokens(text):
    text = text.lower()
    joined = []

    def join(m):
        joined.append(re.sub(r"[ ,.]", "", m.group(0)))
        if re.fullmatch(r"\d+\.\d+", m.group(0)):
            joined.append(m.group(0))
        return " " + m.group(0).replace(",", " ").replace(".", " ") + " "

    joined += [m.group(0).replace(",", "") for m in re.finditer(r"(?<![\d.,])\d{1,3}(?:,\d{3})+\.\d+(?!\d)", text)]
    text = re.sub(r"(?<![\d.,])\d{1,3}(?:(?:[,.]| (?! ))\d{3})+(?!\d)", join, text)
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?", text) + joined


def index(company):
    if company not in _index:
        docs = [Counter(tokens(p)) for p in load_pages(company)]
        lengths = [sum(d.values()) for d in docs]
        _index[company] = (docs, lengths, sum(lengths) / len(docs))
    return _index[company]


def search_pages(company, query, k=5):
    pages = load_pages(company)
    docs, lengths, avg = index(company)
    n = len(docs)
    terms = set(tokens(query))
    df = {t: sum(1 for d in docs if t in d) for t in terms}
    scores = []
    for d, length in zip(docs, lengths):
        s = 0.0
        for t in terms:
            if d[t]:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * length / avg))
        scores.append(s)
    top = [i for i in sorted(range(n), key=lambda i: -scores[i]) if scores[i] > 0][:k]
    return [{"page": i + 1, "score": round(scores[i], 2), "snippet": " ".join(pages[i].split())[:200]} for i in top]


def read_page(company, page):
    pages = load_pages(company)
    if not 1 <= page <= len(pages):
        return f"Page {page} does not exist. The report has {len(pages)} pages."
    text = pages[page - 1]
    return f"[PDF page {page}]\n" + (text if text.strip() else "(no text on this page)")
