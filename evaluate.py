"""Measure DocGuard AI's answer quality on a labelled question set.

Usage (from the project folder, with Ollama running):
    python eval/make_sample_pdfs.py                 # once, creates sample PDFs
    python eval/evaluate.py                         # full run: retrieval + LLM answers
    python eval/evaluate.py --retrieval-only        # fast check, no LLM needed
    python eval/evaluate.py --compare               # keyword vs hybrid retrieval

Each entry in questions.json:
    pdf                       file name inside eval/pdfs/
    question                  the question to ask
    expected_answer_contains  words that must ALL appear in a correct answer (case-insensitive)
    expected_page             page that holds the answer (for retrieval and citation checks)
    answerable                false when the answer is NOT in the PDF (the app should say so)
    type                      free label, e.g. direct / paraphrase / synonym / not_in_pdf
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import main as docguard  # noqa: E402

def is_not_found(answer: str) -> bool:
    return docguard.is_not_found_answer(answer)


def judge(item: dict, answer: str) -> dict:
    """Return answer_correct and citation_correct for one question."""
    if not item.get("answerable", True):
        return {"answer_correct": is_not_found(answer), "citation_correct": None}
    text = " ".join(answer.lower().split())
    correct = not is_not_found(answer) and all(word.lower() in text for word in item["expected_answer_contains"])
    citation = f"[page {item['expected_page']}]" in text if item.get("expected_page") else None
    return {"answer_correct": correct, "citation_correct": citation}


def retrieved_pages(chunks: list[str]) -> set[int]:
    return {int(page) for chunk in chunks for page in re.findall(r"\[Page (\d+)\]", chunk[:20])}


async def run(items: list[dict], *, mode: str, retrieval_only: bool, ollama_url: str, model: str, embed_model: str) -> list[dict]:
    texts: dict[str, str] = {}
    results = []
    for number, item in enumerate(items, start=1):
        pdf = item["pdf"]
        if pdf not in texts:
            texts[pdf], _ = docguard._extract_pdf((HERE / "pdfs" / pdf).read_bytes())
        text = texts[pdf]
        if mode == "keyword":
            chunks, method = docguard.retrieve_relevant_chunks(text, item["question"]), "keyword"
        else:
            chunks, method = await docguard.retrieve_chunks(text, item["question"], ollama_url=ollama_url, embed_model=embed_model)
        row = {**item, "retrieval_method": method}
        if item.get("answerable", True) and item.get("expected_page"):
            row["retrieval_hit"] = item["expected_page"] in retrieved_pages(chunks)
        if not retrieval_only:
            answer = None
            for attempt in (1, 2):  # a slow CPU can time out once; retry before counting it as an error
                try:
                    answer = await docguard.generate_answer(item["question"], "\n\n---\n\n".join(chunks), ollama_url=ollama_url, model=model)
                    break
                except docguard.HTTPException as error:
                    if error.status_code == 503:
                        sys.exit(f"\nOllama error: {error.detail}\nStart Ollama, pull the models, or use --retrieval-only.")
                    print(f"        (attempt {attempt} failed: {error.detail})")
            if answer is None:
                row.update(answer="ERROR: no answer from Ollama", raw_model_answer="", answer_correct=False, citation_correct=None, error=True)
                print(f"[{number:>2}/{len(items)}] ERROR {item['question']}")
                results.append(row)
                continue
            row["raw_model_answer"] = answer
            answer = docguard.finalize_answer(answer, chunks, item["question"])  # same guard the app uses
            row["answer"] = answer
            row.update(judge(item, answer))
            mark = "PASS" if row["answer_correct"] else "FAIL"
            print(f"[{number:>2}/{len(items)}] {mark}  {item['question']}\n        -> {answer[:140]}")
        else:
            hit = row.get("retrieval_hit")
            print(f"[{number:>2}/{len(items)}] {'-' if hit is None else ('HIT ' if hit else 'MISS')}  {item['question']}")
        results.append(row)
    return results


def percent(values: list[bool]) -> str:
    return f"{100 * sum(values) / len(values):5.1f}%  ({sum(values)}/{len(values)})" if values else "    n/a"


def summarize(results: list[dict], title: str) -> dict:
    hits = [r["retrieval_hit"] for r in results if "retrieval_hit" in r]
    answered = [r for r in results if "answer_correct" in r]
    answerable = [r["answer_correct"] for r in answered if r.get("answerable", True)]
    unanswerable = [r["answer_correct"] for r in answered if not r.get("answerable", True)]
    citations = [r["citation_correct"] for r in answered if r.get("citation_correct") is not None]
    methods = sorted({r["retrieval_method"] for r in results})
    errors = sum(1 for r in results if r.get("error"))
    print(f"\n===== {title}  (retrieval: {', '.join(methods)}) =====")
    if errors:
        print(f"WARNING: {errors} question(s) got no answer from Ollama (timeouts) and are counted as wrong.")
    print(f"Retrieval hit rate (answer page in top {docguard.MAX_CONTEXT_CHUNKS} chunks): {percent(hits)}")
    if answered:
        print(f"Answer accuracy (answer is in the PDF):        {percent(answerable)}")
        print(f"Correct 'not found' (answer NOT in the PDF):  {percent(unanswerable)}")
        print(f"Citation accuracy (correct page cited):       {percent(citations)}")
        print(f"OVERALL ACCURACY:                             {percent([r['answer_correct'] for r in answered])}")
        by_type = defaultdict(list)
        for r in answered:
            by_type[r.get("type", "other")].append(r["answer_correct"])
        print("By question type:")
        for kind, values in sorted(by_type.items()):
            print(f"   {kind:<12} {percent(values)}")
    return {"title": title, "retrieval_hit_rate": hits, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate DocGuard AI answers on labelled questions.")
    parser.add_argument("--questions", default=str(HERE / "questions.json"))
    parser.add_argument("--retrieval-only", action="store_true", help="Only check retrieval; no LLM calls.")
    parser.add_argument("--compare", action="store_true", help="Run keyword-only and hybrid retrieval side by side.")
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"))
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", "qwen2.5:3b"))
    parser.add_argument("--embed-model", default=os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text"))
    parser.add_argument("--out", default=str(HERE / "results.json"))
    args = parser.parse_args()

    items = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    missing = sorted({i["pdf"] for i in items if not (HERE / "pdfs" / i["pdf"]).is_file()})
    if missing:
        sys.exit(f"Missing PDFs in eval/pdfs/: {', '.join(missing)}. Run: python eval/make_sample_pdfs.py")

    modes = ["keyword", "hybrid"] if args.compare else ["hybrid"]
    reports = []
    for mode in modes:
        print(f"\n### Running {mode} retrieval on {len(items)} questions ###")
        results = asyncio.run(run(items, mode=mode, retrieval_only=args.retrieval_only, ollama_url=args.ollama_url, model=args.model, embed_model=args.embed_model))
        reports.append(summarize(results, mode.upper()))
    if any(r["retrieval_method"] == "keyword" for rep in reports if rep["title"] == "HYBRID" for r in rep["results"]):
        print(f"\nNote: embeddings were unavailable, so 'hybrid' fell back to keyword search. Run: ollama pull {args.embed_model}")
    Path(args.out).write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(f"\nDetailed results saved to {args.out}")


if __name__ == "__main__":
    main()
