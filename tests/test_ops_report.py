"""
Check the report checker and the flow around it with a fake model that returns fixed answers.
No API call, no key and no API package needed.

Run: pytest tests/test_ops_report.py
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import llm  # noqa: E402
import ops_report  # noqa: E402
from ops_facts import hour_ranges  # noqa: E402
from ops_verify import clean, verify  # noqa: E402

DAY = 5
FACTS = {k: {"value": v, "unit": u, "meaning": ""} for k, v, u in [
    ("missing_total", 12345, "readings"), ("missing_share", 0.46, "%"), ("missing_rank", "3 of 30", "text"),
    ("missing_change", -25.8, "change %"), ("worst_hour", "21:00", "text"), ("worst_hour_missing", 9075, "readings"),
    ("failure_hours", 4, "hours"), ("failure_hours_when", "15:00-17:59, 20:00-20:59", "text"),
    ("stopped_hour", "16:00", "text"), ("stopped_vms", 812, "VMs"), ("stopped_share", 6.48, "%"), ("returned_share", 100.0, "%"),
    ("running_vms_min", 227056, "VMs"), ("running_vms_max", 232071, "VMs"), ("avg_cpu", 9.71, "%"), ("avg_cpu_change", 0.58, "change pp"),
    ("deployment_1_id", "PoB8gEmQ", "text"), ("deployment_1_missing", 2615, "readings"), ("deployment_1_share", 21.2, "%"),
    ("deployment_2_id", "k+kQMvWQ", "text"), ("deployment_2_missing", 1111, "readings"), ("deployment_2_share", 9.0, "%")]}

GOOD = """Day 5 had 12,345 [missing_total] missing readings, which fell 25.8% [missing_change] from day 4. \
The worst hour for missing readings was 21:00 [worst_hour], and 4 [failure_hours] hours (15:00–17:59, 20:00–20:59 [failure_hours_when]) \
had a possible collection failure.

Between 227,056 [running_vms_min] and 232,071 [running_vms_max] VMs were running. Average CPU was 9.7% [avg_cpu], up 0.58 pp [avg_cpu_change]. \
Deployment `PoB8gEmQ` [deployment_1_id] had 2,615 [deployment_1_missing] missing readings."""


def kinds(text):
    return [p["kind"] for p in verify(text, FACTS, DAY)["problems"]]


def test_a_correct_text_passes():
    r = verify(GOOD, FACTS, DAY)
    assert r["problems"] == []
    assert r["numbers"] == r["correct"] == 10
    assert "[" not in clean(GOOD) and "12,345 missing readings, which fell 25.8% from day 4." in clean(GOOD)


@pytest.mark.parametrize("old, new, kind", [
    ("12,345 [missing_total]", "12,354 [missing_total]", "wrong_number"),                 # two digits swapped
    ("12,345 [missing_total]", "about 12,000 [missing_total]", "wrong_number"),           # counts are not rounded
    ("12,345 [missing_total]", "12.3 thousand [missing_total]", "wrong_number"),
    ("9.7% [avg_cpu]", "9.8% [avg_cpu]", "wrong_number"),                                 # rounded the wrong way
    ("9.7% [avg_cpu]", "9.7 pp [avg_cpu]", "wrong_number"),                               # wrong unit
    ("0.58 pp [avg_cpu_change]", "0.58% [avg_cpu_change]", "wrong_number"),
    ("21:00 [worst_hour]", "20:00 [worst_hour]", "wrong_number"),
    ("15:00–17:59, 20:00–20:59 [f", "15:00–17:59 and 20:00–21:59 [f", "wrong_number"),    # one of two ranges is wrong
    ("15:00–17:59, 20:00–20:59 [f", "20:00–20:59 [f", "wrong_number"),                    # one of two ranges is missing
    ("15:00–17:59, 20:00–20:59 [f", "11:00, 15:00–17:59, 20:00–20:59 [f", "not_in_facts"),  # one hour too many
    ("232,071 [running_vms_max]", "227,056 [running_vms_max]", "wrong_number"),           # a right number for another fact
    ("2,615 [deployment_1_missing]", "1,111 [deployment_2_missing]", "wrong_subject"),    # another deployment's number
    ("VMs were running.", "VMs were running, 77 more than planned.", "not_in_facts"),
    ("VMs were running.", "VMs were running for twice as long.", "not_in_facts"),
    ("VMs were running.", "VMs were running, unlike on day 12.", "not_in_facts"),
    ("PoB8gEmQ` [deployment_1_id]", "PoB9gEmQ` [deployment_1_id]", "wrong_number"),       # an id that does not exist
    ("12,345 [missing_total]", "12,345", "no_source"),
    ("12,345 [missing_total]", "12,345 [total_missing]", "unknown_fact"),
    ("fell 25.8%", "rose 25.8%", "wrong_direction"),
    ("fell 25.8%", "changed by 25.8%", "wrong_direction"),                                # the reader cannot tell which way
    ("VMs were running.", "VMs were running, a higher number than usual.", "claim_without_fact"),
    ("VMs were running.", "VMs were running. The missing readings were caused by the network.", "stated_cause"),
    ("VMs were running.", "VMs were running. VMs stopped because of an update.", "stated_cause"),
    ("VMs were running.", "VMs were running. An outage hit the region.", "stated_cause"),
    ("had a possible collection failure", "had a possible collection failure due to a full disk", "stated_cause"),
    ("had a possible collection failure", "had a collection failure", "stated_cause"),
])
def test_a_wrong_text_is_caught(old, new, kind):
    assert GOOD.count(old) == 1
    assert kind in kinds(GOOD.replace(old, new))


@pytest.mark.parametrize("old, new", [
    ("9.7% [avg_cpu]", "9.71% [avg_cpu]"), ("9.7% [avg_cpu]", "10% [avg_cpu]"), ("9.7% [avg_cpu]", "9.7 percent [avg_cpu]"),
    ("fell 25.8% [missing_change]", "changed by -25.8% [missing_change]"),
    ("15:00–17:59, 20:00–20:59 [f", "15:00–17:59 and 20:00–20:59 [f"),
    ("up 0.58 pp", "an increase of 0.6 percentage points"),
    ("VMs were running.", "VMs were running. The missing readings were possibly caused by maintenance."),
])
def test_correct_rounding_and_possible_causes_pass(old, new):
    assert GOOD.count(old) == 1
    assert kinds(GOOD.replace(old, new)) == []


def test_small_values_are_not_rounded_to_zero():
    small = {**FACTS, "missing_share": {"value": 0.29, "unit": "%", "meaning": ""}}
    text = GOOD + " The missing share was 0% [missing_share]."
    assert [p["kind"] for p in verify(text, small, DAY)["problems"]] == ["wrong_number"]


STOPPED = " At 16:00 [stopped_hour], 812 [stopped_vms] VMs stopped reporting, and {} came back later."


def test_many_is_caught_when_all_vms_came_back():
    """Seen in a real draft for day 29: the number was right, the quantity word was not."""
    assert kinds(GOOD + STOPPED.format("all [returned_share] of them")) == []
    assert kinds(GOOD + STOPPED.format("many [returned_share] of them")) == ["wrong_quantity"]
    assert kinds(GOOD + STOPPED.format("many of them")) == ["quantity_without_fact"]


@pytest.mark.parametrize("word, fits, does_not_fit", [
    ("all", [100], [99.99, 0]), ("every", [100], [99]), ("not all", [0, 99.99], [100]), ("almost all", [95, 99.9], [94.9, 100]),
    ("most", [50.01, 99.9], [50, 100]), ("many", [25, 99.9], [24.9, 100]), ("some", [0.01, 50], [0, 50.1]),
    ("few", [0.01, 10], [0, 10.1]), ("a few", [0.01, 10], [0, 10.1]), ("hardly any", [0.01, 5], [0, 5.1]), ("none", [0], [0.01, 100]),
])
def test_range_of_each_quantity_word(word, fits, does_not_fit):
    text = GOOD + STOPPED.format(f"{word} [returned_share] of them")
    for share in fits + does_not_fit:
        facts = {**FACTS, "returned_share": {"value": share, "unit": "%", "meaning": ""}}
        assert [p["kind"] for p in verify(text, facts, DAY)["problems"]] == ([] if share in fits else ["wrong_quantity"]), share


def test_quantity_words_for_counts_and_other_facts():
    none = GOOD.replace("4 [failure_hours] hours (15:00–17:59, 20:00–20:59 [failure_hours_when])", "no [failure_hours] hours")
    assert none != GOOD and kinds(none) == ["wrong_quantity"]  # there were 4
    assert verify(none, {**FACTS, "failure_hours": {"value": 0, "unit": "hours", "meaning": ""}}, DAY)["problems"] == []
    assert kinds(GOOD + " Most [avg_cpu] of the CPU was idle.") == ["wrong_quantity"]  # average CPU is not a share of VMs
    assert kinds(GOOD + " Deployment PoB8gEmQ had the most missing readings.") == []   # a comparison, not a share


def test_leaving_out_a_required_fact_is_caught():
    assert "missing_fact" in kinds("Nothing unusual on day 5.")


class FakeModel:
    name = "claude-haiku-5-5"

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def write(self, system, prompt):
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return llm.Reply(answer, 1000, 200, 1.5, True)


@pytest.fixture
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(ops_report, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(ops_report, "RUNS", tmp_path / "llm_runs.jsonl")
    return tmp_path


BAD = GOOD.replace("12,345", "99,999")


def published(folders):
    return (folders / "reports" / FakeModel.name / "day_05.md").read_text()


def test_correct_text_is_published_and_logged(folders):
    model = FakeModel(GOOD)
    ops_report.write_report(model, DAY, FACTS)
    assert clean(GOOD) in published(folders)
    assert json.dumps(FACTS, indent=1) in model.prompts[0]
    (run,) = ops_report.read_runs()
    assert (run["model"], run["input_tokens"], run["output_tokens"], run["seconds"]) == (FakeModel.name, 1000, 200, 1.5)
    assert run["cost_usd"] == pytest.approx((1000 * 0.10 + 200 * 0.50) / 1e6)
    assert run["passed_first_time"] and run["published"] == "model"


def test_rewrite_gets_the_problems_and_can_pass(folders):
    model = FakeModel(BAD, GOOD)
    run = ops_report.write_report(model, DAY, FACTS)
    assert "99,999 [missing_total]" in model.prompts[1] and "the fact is 12345" in model.prompts[1]
    assert (run["calls"], run["passed"], run["passed_first_time"], run["input_tokens"]) == (2, True, False, 2000)
    assert run["attempts"][0]["problems"][0]["kind"] == "wrong_number"
    assert "99,999" not in published(folders)


def test_after_two_wrong_texts_the_basic_report_is_published(folders):
    model = FakeModel(BAD, BAD, GOOD)
    run = ops_report.write_report(model, DAY, FACTS)
    assert len(model.prompts) == 2  # it never asks a third time
    assert (run["passed"], run["published"]) == (False, "basic")
    assert "99,999" not in published(folders) and "12,345 missing readings" in published(folders)


def test_an_api_error_still_gives_a_report_and_is_tried_again_later(folders):
    run = ops_report.write_report(FakeModel(llm.ModelError("RateLimitError 429")), DAY, FACTS)
    assert run["error"] == "RateLimitError 429" and "12,345 missing readings" in published(folders)
    assert ops_report.waiting(FakeModel.name, {"5": FACTS}, [5]) == [5]


def test_lost_answers_count_towards_the_limit(folders):
    run = ops_report.write_report(FakeModel(llm.ModelError("APIConnectionError", 3)), DAY, FACTS)
    assert run["cost_usd"] == 0 and run["maybe_billed_usd"] > 0
    assert ops_report.spent_usd() == run["maybe_billed_usd"]


def test_a_finished_day_is_not_paid_for_twice(folders):
    days = {"5": FACTS}
    ops_report.write_report(FakeModel(GOOD), DAY, FACTS)
    assert ops_report.waiting(FakeModel.name, days, [5]) == []
    assert ops_report.waiting("claude-sonnet-5-5", days, [5]) == [5]
    changed = {"5": {**FACTS, "stopped_vms": {"value": 813, "unit": "VMs", "meaning": ""}}}
    assert ops_report.waiting(FakeModel.name, changed, [5]) == [5]


def test_no_call_is_made_past_the_cost_limit(folders):
    ops_report.RUNS.write_text(json.dumps({"cost_usd": ops_report.LIMIT_USD - 0.0001}) + "\n")
    model = FakeModel(GOOD)
    with pytest.raises(SystemExit, match="limit"):
        ops_report.write_report(model, DAY, FACTS)
    assert model.prompts == []


def test_comparison_uses_the_latest_run_on_shared_days(folders):
    ops_report.write_report(FakeModel(BAD, BAD), DAY, FACTS)
    ops_report.write_report(FakeModel(BAD, GOOD), DAY, FACTS)
    other = FakeModel(GOOD)
    other.name = "claude-sonnet-5-5"
    ops_report.write_report(other, DAY, FACTS)
    r = ops_report.compare()
    haiku, sonnet = r["models"]["claude-haiku-5-5"], r["models"]["claude-sonnet-5-5"]
    assert r["days"] == [5]
    assert (haiku["first_draft_numbers"], haiku["first_draft_numbers_correct"]) == (10, 9)
    assert (haiku["first_drafts_rejected"], haiku["rewrites"], haiku["basic_reports"]) == (1, 1, 0)
    assert (sonnet["first_drafts_rejected"], sonnet["rewrites"]) == (0, 0)


def test_basic_report_passes_the_same_check_on_every_real_day():
    for day, facts in json.loads((ROOT / "data" / "meta" / "ops_facts.json").read_text())["days"].items():
        assert verify(ops_report.basic_report(int(day), facts), facts, int(day))["problems"] == [], day


@pytest.mark.parametrize("document", ["README.md", "docs/report.md"])
def test_model_table_matches_the_saved_comparison(document):
    models = json.loads((ROOT / "data" / "meta" / "llm_comparison.json").read_text())["models"]
    text = (ROOT / document).read_text()
    for label, key, digits in [("First drafts accepted", "first_drafts_passed", 0), ("Rewrites", "rewrites", 0),
                               ("Replaced by the fixed text", "basic_reports", 0), ("Numbers rejected in first drafts", "first_draft_numbers_rejected", 0),
                               ("Quantity words rejected in first drafts", "first_draft_quantity_words_rejected", 0),
                               ("Cost (USD)", "cost_usd", 4), ("Seconds per report", "seconds_per_report", 1)]:
        haiku, sonnet = (f"{models[m][key]:.{digits}f}" for m in ("claude-haiku-5-5", "claude-sonnet-5-5"))
        if document == "docs/report.md" or "rejected" not in label:  # the README leaves out the rejected counts
            assert f"| {label} | {haiku} | {sonnet} |" in text, label


def test_hours_next_to_each_other_become_one_range():
    assert hour_ranges([15, 16, 17, 20]) == "15:00-17:59, 20:00-20:59"
