"""
Daily operations reports: a language model writes the sentences, code checks them.

  facts (ops_facts.py) -> model -> check (ops_verify.py) -> publish
                                     | problems: send them back, once
                                     | still wrong: publish a basic report made from the facts

The basic report means a day always has a correct report, even if the model or the network fails.

Every run adds one line to data/meta/llm_runs.jsonl. A day that this model already reported on from
the same facts, instructions and checks is skipped, so running the command again costs nothing.

Output: docs/ops_reports/<model>/day_NN.md, data/meta/llm_runs.jsonl, data/meta/llm_comparison.json
Usage: python ops_report.py --days 0 26 [--model NAME] [--estimate] | --days all | --compare
"""
import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone

import llm
from common import META, ROOT
from ops_verify import REQUIRED, clean, verify

REPORTS = ROOT / "docs" / "ops_reports"
RUNS = META / "llm_runs.jsonl"
LIMIT_USD = 1.00  # for all runs in the log together

SYSTEM = f"""You write a short daily report for the team that operates a large group of virtual machines (VMs).
You get facts about one day as JSON. Each fact has a key, a value, a unit and a meaning.

Write 4 to 7 plain English sentences in 2 paragraphs. No title, list or other formatting.
Start with what matters most to an operator on this day.

Every number is checked by a program against the facts. These rules decide whether the report is accepted:
1. Put the key of the fact in square brackets directly after every value: "12,345 [missing_total] missing readings", "9.71% [avg_cpu]".
   This includes times, ranks, changes and deployment ids. One key per bracket.
2. Copy values from the facts. Do not calculate, estimate, add up or compare numbers yourself, and do not write numbers as words.
   Write counts in full with commas, never shortened or approximate. Use "pp" for changes in percentage points.
   Words for quantities count as values too: all, every, each, most, many, some, several, few, no, none. Use one only for a fact whose
   key ends in "_share", with the key directly after the word: "all [returned_share] of them came back". "no [failure_hours]" is fine for 0.
   Otherwise leave the word out: "of expected readings", not "of all expected readings". "The most" as a comparison needs no key.
3. The only number without a key is the day itself, as in "Day 5".
4. Name the subject in every sentence with a number: "missing" readings, "running" VMs, VMs that "stopped" reporting,
   VMs that came "back", "CPU", or the id of the deployment. Call the hours in failure_hours hours with a "possible collection failure".
5. Say that something rose or fell only next to its change fact: "rose 12.3% [missing_change]". Without a change fact, do not
   use words such as rose, fell, dropped, increased, higher or lower.
6. The facts show what happened, not why. Do not state or suggest a cause as if it were known. If you mention one, write
   "possible" or "possibly" directly before it. Leaving causes out is fine.
7. Include at least these facts: {", ".join(REQUIRED)}."""


def prompt_for(day: int, facts: dict, draft: str = "", problems: list = ()) -> str:
    text = f"Facts for day {day}:\n{json.dumps(facts, indent=1)}"
    if problems:
        found = "\n".join(f'- {p["kind"]}: "{p["text"]}" - {p["detail"]}' for p in problems)
        text += f"\n\nYour earlier draft was rejected:\n{draft}\n\nProblems found:\n{found}\n\nWrite the whole report again with these problems fixed."
    return text + "\n\nReturn only the report."


def basic_report(day: int, facts: dict) -> str:
    """A fixed text filled with facts. It carries keys too, so the same check can be run on it."""
    v = {k: f"{f['value']:,}" if isinstance(f["value"], int) else str(f["value"]) for k, f in facts.items()}
    moved = lambda key, unit: "" if key not in facts else (
        f", unchanged from the previous day ({v[key]}{unit} [{key}])" if facts[key]["value"] == 0 else
        f", {'an increase' if facts[key]['value'] > 0 else 'a decrease'} of {v[key].lstrip('-')}{unit} [{key}] from the previous day")
    hours = f" ({v['failure_hours_when']} [failure_hours_when])" if "failure_hours_when" in facts else ""
    lines = [
        f"Day {day} had {v['missing_total']} [missing_total] missing readings{moved('missing_change', '%')}.",
        f"Ranked by missing readings, the day is {v['missing_rank']} [missing_rank].",
        f"The hour with the most missing readings was {v['worst_hour']} [worst_hour], with {v['worst_hour_missing']} [worst_hour_missing].",
        f"Hours with a possible collection failure: {v['failure_hours']} [failure_hours]{hours}.",
        f"Between {v['running_vms_min']} [running_vms_min] and {v['running_vms_max']} [running_vms_max] VMs were running.",
        f"Average CPU use was {v['avg_cpu']}% [avg_cpu]{moved('avg_cpu_change', ' pp')}.",
        f"Deployment {v['deployment_1_id']} [deployment_1_id] had the most missing readings: {v['deployment_1_missing']} [deployment_1_missing].",
    ]
    return " ".join(lines[:4]) + "\n\n" + " ".join(lines[4:])


def page(day: int, body: str, source: str) -> str:
    """Title, limits and source are written by code: they must be there and be right every day."""
    limits = ["The data shows which readings are missing, not why.",
              "Hours and days count from the start of the recording, not clock time.",
              "Deployment ids are shortened; `data/meta/ops_facts.json` has the full ones."]
    if day == 29:
        limits.insert(1, "This is the last day: gaps that were still open when the recording ended are not counted, so the real number may be larger.")
    return f"# Operations report: day {day}\n\n{clean(body)}\n\n**Limits.** {' '.join(limits)}\n\n*{source}*\n"


def read_runs() -> list:
    return [json.loads(line) for line in RUNS.read_text().splitlines()] if RUNS.exists() else []


def input_hash(day: int, facts: dict) -> str:
    """Includes the checker: after a change to its rules, every report is made and judged again."""
    rules = (ROOT / "pipeline" / "ops_verify.py").read_text()
    return hashlib.sha256((SYSTEM + prompt_for(day, facts) + rules).encode()).hexdigest()[:16]


def spent_usd() -> float:
    """Known cost plus the estimated cost of calls whose answer was lost."""
    return sum(r["cost_usd"] + r.get("maybe_billed_usd", 0) for r in read_runs())


def write_report(model, day: int, facts: dict) -> dict:
    """One run: at most two calls. Returns the log entry after saving the report."""
    drafts, checks, error = [], [], None
    tokens_in = tokens_out = seconds = 0
    draft, problems = "", []
    spent, maybe_billed = spent_usd(), 0.0
    for _ in range(2):
        prompt = prompt_for(day, facts, draft, problems)
        # Stop before the call, not after it: assume the longest answer and 2 characters per token.
        worst = llm.cost(model.name, (len(SYSTEM) + len(prompt)) / 2, llm.MAX_OUTPUT_TOKENS)
        if spent + llm.cost(model.name, tokens_in, tokens_out) + worst > LIMIT_USD:
            if not drafts:
                raise SystemExit(f"stopped: the next call could pass the limit of ${LIMIT_USD:.2f} (spent ${spent:.4f})")
            error = "cost limit reached"
            break
        try:
            reply = model.write(SYSTEM, prompt)
        except llm.ModelError as e:
            error = str(e)
            maybe_billed = e.calls_maybe_billed * llm.cost(model.name, (len(SYSTEM) + len(prompt)) / 2, 800)
            break
        draft = reply.text
        tokens_in, tokens_out, seconds = tokens_in + reply.input_tokens, tokens_out + reply.output_tokens, seconds + reply.seconds
        check = verify(draft, facts, day)
        if not reply.complete:
            check["problems"].append({"kind": "incomplete", "text": "", "detail": "the answer was cut off or declined"})
        problems = check["problems"]
        drafts.append(draft)
        checks.append(check)
        if not problems:
            break

    passed = bool(drafts) and not problems
    if passed:
        text, source = draft, f"Written by {model.name} from computed facts. Code checked its numbers and quantity words against them, but not every other wording."
    else:
        text, source = basic_report(day, facts), f"Written by code from computed facts. The text by {model.name} was not used because it did not pass the checks or did not arrive."
    folder = REPORTS / model.name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"day_{day:02d}.md").write_text(page(day, text, source))

    run = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": model.name, "day": day,
        "input_tokens": tokens_in, "output_tokens": tokens_out, "cost_usd": round(llm.cost(model.name, tokens_in, tokens_out), 6),
        "maybe_billed_usd": round(maybe_billed, 6), "seconds": round(seconds, 2), "passed": passed, "passed_first_time": passed and len(drafts) == 1, "calls": len(drafts),
        "published": "model" if passed else "basic", "error": error,
        "attempts": [{"numbers": c["numbers"], "correct": c["correct"], "problems": c["problems"], "draft": d} for c, d in zip(checks, drafts)],
        "input_hash": input_hash(day, facts),
    }
    with RUNS.open("a") as f:
        f.write(json.dumps(run) + "\n")
    return run


def waiting(name: str, days: dict, wanted: list) -> list:
    """Days without a finished report from the same model, facts and instructions."""
    done = {(r["day"], r["input_hash"]) for r in read_runs() if r["model"] == name and not r["error"]}
    return [d for d in wanted if (d, input_hash(d, days[str(d)])) not in done or not (REPORTS / name / f"day_{d:02d}.md").exists()]


def estimate(name: str, days: dict, todo: list) -> dict:
    """Expected cost from earlier runs of this model if there are any; the upper limit assumes two longest answers."""
    runs = [r for r in read_runs() if r["model"] == name and r["calls"]]
    size = lambda d: len(SYSTEM) + len(prompt_for(d, days[str(d)]))
    expected = len(todo) * sum(r["cost_usd"] for r in runs) / len(runs) if runs else sum(llm.cost(name, size(d) / 3, 800) for d in todo)
    most = sum(2 * llm.cost(name, size(d) / 2 + 1500, llm.MAX_OUTPUT_TOKENS) for d in todo)
    return {"model": name, "days": len(todo), "expected_usd": round(expected, 4), "at_most_usd": round(most, 4),
            "based_on": f"{len(runs)} earlier runs" if runs else "3 characters per token and 800 output tokens"}


def compare() -> dict:
    """The latest finished run per model and day, on the days both models have."""
    latest = {(r["model"], r["day"]): r for r in read_runs() if not r["error"]}
    models = sorted({m for m, _ in latest})
    shared = sorted(set.intersection(*({d for m, d in latest if m == name} for name in models))) if models else []
    result = {"days": shared, "models": {}}
    for name in models:
        runs = [latest[name, d] for d in shared]
        first = [r["attempts"][0] for r in runs]
        result["models"][name] = {
            "first_draft_numbers": sum(a["numbers"] for a in first), "first_draft_numbers_correct": sum(a["correct"] for a in first),
            "first_drafts_passed": sum(not a["problems"] for a in first), "first_drafts_rejected": sum(bool(a["problems"]) for a in first),
            # What the checker rejected. A right value in a forbidden form ("nine hours") counts too;
            # llm_review.json says which of these were really wrong.
            "first_draft_numbers_rejected": sum(p["kind"] in ("wrong_number", "not_in_facts") for a in first for p in a["problems"]),
            "first_draft_quantity_words_rejected": sum(p["kind"] in ("wrong_quantity", "quantity_without_fact") for a in first for p in a["problems"]),
            "rewrites": sum(r["calls"] - 1 for r in runs),
            "basic_reports": sum(r["published"] == "basic" for r in runs),
            "first_draft_problems": dict(Counter(p["kind"] for a in first for p in a["problems"])),
            "input_tokens": sum(r["input_tokens"] for r in runs), "output_tokens": sum(r["output_tokens"] for r in runs),
            "cost_usd": round(sum(r["cost_usd"] for r in runs), 4), "seconds_per_report": round(sum(r["seconds"] for r in runs) / max(len(runs), 1), 2),
        }
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--days", nargs="+", default=[], help="day numbers, or all")
    p.add_argument("--model", default=llm.MODEL, choices=list(llm.MODELS))
    p.add_argument("--estimate", action="store_true", help="show the cost and stop; calls nothing")
    p.add_argument("--compare", action="store_true", help="compare the models from the log; calls nothing")
    args = p.parse_args()
    if args.compare:
        result = compare()
        (META / "llm_comparison.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return
    days = json.loads((META / "ops_facts.json").read_text())["days"]
    todo = waiting(args.model, days, [int(d) for d in days] if args.days == ["all"] else [int(d) for d in args.days])
    if args.estimate:
        print(json.dumps(estimate(args.model, days, todo), indent=2))
        return
    if not todo:
        print("nothing to do: these reports are up to date")
        return
    model = llm.MODELS[args.model][0](args.model)
    for day in todo:
        r = write_report(model, day, days[str(day)])
        kinds = [x["kind"] for a in r["attempts"] for x in a["problems"]]
        print(f"day {day:2d}  {r['published']:5s}  calls {r['calls']}  ${r['cost_usd']:.5f}  {r['seconds']:5.1f} s  {kinds or ''} {r['error'] or ''}")


if __name__ == "__main__":
    main()
