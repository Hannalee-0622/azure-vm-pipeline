"""
Check a report written by a language model against the day's facts. No model is used here: the
same text always gets the same verdict, and every verdict can be explained.

The model must put the key of a fact after every number: "90,758 [worst_hour_missing]".
Searching for the number anywhere in the facts would not be enough: with about 20 facts, a wrong
number can match an unrelated fact. With a key there is exactly one right value.

Rounding rule
  - Counts, hours and ranks must be copied exactly. "About 90,000" for 90,758 hides a real
    difference, and a tolerance of 1% would let a mistyped 90,785 through.
  - Percentages may be shown with fewer decimals if they are rounded correctly (9.71% -> 9.7% or
    10%), because the reader can see how precise the number is. Never down to 0 unless it is 0.

Quantity words ("all", "most", "few") are claims about a share, so they need a key as well and the
share must lie in the range given in QUANTITIES.

What this cannot catch is listed in docs/report.md, section 7.
"""
import re

REQUIRED = ["missing_total", "worst_hour", "failure_hours", "running_vms_min", "running_vms_max", "avg_cpu", "deployment_1_missing"]

# A sentence with a fact must name what the fact is about, so a right number cannot describe the wrong thing.
SUBJECT = {"missing": "missing", "worst": "missing", "failure": "possible", "stopped": "stop", "running": "running", "avg": "cpu",
           "returned": "back"}

# Word -> lowest and highest share in percent. EPS means "more than" or "less than" the round number.
#   all, none       fixed by their meaning: one exception makes them false
#   most            more than half, the usual meaning of a majority
#   many, some, few have no exact meaning. The limits are our choice: wide enough for normal use, but a
#                   word must not hide a stronger fact. So "many" and "most" end below 100 (say "all"),
#                   "some" ends at half (say "most"), and "few" ends at 10.
# The first pattern that fits is used, so "almost all" and "not all" come before "all".
EPS = 1e-6
QUANTITIES = [
    (r"(?:almost|nearly|virtually|practically) (?:all|every)", 95, 100 - EPS),
    (r"not (?:all|every)", 0, 100 - EPS),
    (r"(?:almost|nearly|virtually) (?:none|no)|hardly any", EPS, 5),
    (r"all|every|each", 100, 100),
    (r"none|no", 0, 0),
    (r"(?<!the )(?<!at )most|mostly|majority", 50 + EPS, 100 - EPS),  # "the most" and "at most" compare, they are no share
    (r"many|numerous|a lot", 25, 100 - EPS),
    (r"some|several|minority", EPS, 50),
    (r"(?:a )?few|a handful", EPS, 10),
]
QUANTITY = re.compile(r"\b(?:" + "|".join(f"(?P<q{i}>{p})" for i, (p, _, _) in enumerate(QUANTITIES)) + r")\b", re.I)

TAG = re.compile(r"\[([^\]]*)\]")
NUMBER = re.compile(r"\d{1,2}:\d{2}(?:-\d{1,2}:\d{2})?|(?:(?<![\w)])[+-])?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
NUMBER_WORD = re.compile(r"\b(?:zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?|hundreds?|thousands?|millions?"
                         r"|half|halved|twice|doubled?|triple[ds]?|quarter)\b", re.I)
SCALE = re.compile(r"\s?(?:k|m|bn|thousand|million|billion)\b", re.I)
PERCENT = re.compile(r"\s?(?:%|percent\b)", re.I)
POINTS = re.compile(r"\s?(?:pp\b|percentage points?\b)", re.I)

UP = r"rose|rises?|rising|risen|increas\w*|grew|grown|climb\w*|jump\w*|higher|up(?= (?:by )?[+\d])"
DOWN = r"fell|falls?|falling|fallen|decreas\w*|declin\w*|drop\w*|lower|down(?= (?:by )?[-\d])"
DIRECTION = re.compile(rf"\b(?:(?P<up>{UP})|(?P<down>{DOWN}))\b", re.I)

CAUSE = re.compile(r"\b(?:caus(?:e|es|ed|ing)|because|due to|owing to|thanks to|as a result|result(?:s|ed|ing)? (?:in|from)|(?:led|leads?|leading) to"
                   r"|trigger\w*|stem\w* from|attribut\w+|driven by|explain\w*|responsible for|reasons?)\b", re.I)
EVENT = re.compile(r"\b(?:outages?|failures?|failed|maintenance|crash\w*|incidents?|reboot\w*|overload\w*|attacks?|bugs?|misconfigur\w*|network (?:problem|issue)s?)\b", re.I)
POSSIBLE_JUST_BEFORE = re.compile(r"\bpossibl[ey]\s+$", re.I)


def normalize(text: str) -> str:
    for a, b in {"−": "-", "–": "-", "—": " - ", " ": " ", " ": " "}.items():
        text = text.replace(a, b)
    return text


def clean(text: str) -> str:
    """The text for readers: without fact keys."""
    return re.sub(r"\s*\[[^\]]*\]", "", normalize(text)).strip()


def number_matches(written: str, after: str, fact: dict) -> bool:
    if ":" in written or SCALE.match(after):
        return False
    digits = written.lstrip("+-").replace(",", "")
    decimals = len(digits.partition(".")[2])
    value, target, unit = float(digits), fact["value"], fact["unit"]
    if not unit.startswith("change") and written[0] in "+-":
        return False
    points, percent = bool(POINTS.match(after)), bool(PERCENT.match(after))
    if unit in ("%", "change %", "change pp"):
        if points != (unit == "change pp") or percent == points:
            return False
        if written[0] in "+-" and float(written.replace(",", "")) * target < 0:
            return False
        return abs(value - abs(target)) <= 0.5 * 10 ** -decimals + 1e-9 and (value > 0 or target == 0)
    return not points and not percent and decimals == 0 and value == target


def quantity_problem(m: re.Match, key: str, fact: dict) -> str:
    """Empty if the share in the fact fits the word."""
    word, low, high = QUANTITIES[int(m.lastgroup[1:])]
    if key.endswith("_share"):
        return "" if low <= fact["value"] <= high else f"the fact is {fact['value']}%, which \"{m.group()}\" does not describe"
    if high == 0 and fact["unit"] in ("readings", "VMs", "hours"):  # "no hours" is also a count of 0
        return "" if fact["value"] == 0 else f"the fact is {fact['value']}"
    return "this fact is not a share of something, so a quantity word cannot describe it"


def directions(text: str) -> set:
    return {m.lastgroup for m in DIRECTION.finditer(text)}


def verify(text: str, facts: dict, day: int) -> dict:
    """Returns the problems, how many numbers were written and how many of them were right."""
    problems, numbers, correct, used = [], 0, 0, set()

    def problem(kind, found, detail):
        problems.append({"kind": kind, "text": found.strip(), "detail": detail})

    ids = [f["value"] for k, f in facts.items() if k.endswith("_id")]
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", normalize(text)):
        # Ids contain digits. Hide the known ones from the number search; an invented id stays visible.
        plain = sentence
        for i in ids:
            plain = plain.replace(i, "#" * len(i))
        tokens = list(NUMBER.finditer(plain))
        words = TAG.sub(lambda t: " " * len(t.group()), sentence)  # same positions, without the keys
        quantities = {m.end(): m for m in QUANTITY.finditer(words)}
        done, start, has_change = set(), 0, False

        for tag in TAG.finditer(sentence):
            key, before = tag.group(1), sentence[start:tag.start()]
            inside = [t for t in tokens if start <= t.start() and t.end() <= tag.start()]
            start = tag.end()
            # Digits inside the brackets belong to the key.
            done.update(t.start() for t in tokens if tag.start() <= t.start() < tag.end())
            if key not in facts:
                problem("unknown_fact", tag.group(0), "there is no fact with this key")
                continue
            fact = facts[key]
            used.add(key)
            quantity = quantities.pop(tag.start() - len(before) + len(before.rstrip()), None)
            if quantity:  # "all [returned_share]": a word instead of a number
                found, ok = quantity.group(), True
                wrong = quantity_problem(quantity, key, fact)
                if wrong:
                    problem("wrong_quantity", f"{found} {tag.group(0)}", wrong)
            elif fact["unit"] == "text":
                shown = before.rstrip(" `*\"'")
                if key.endswith("_when"):  # several time ranges: "A, B" and "A and B" say the same
                    shown = re.sub(r"(\d),? and (?=\d{2}:)", r"\1, ", shown)
                ok = shown.endswith(fact["value"])
                # The numbers that belong to this value: as many as the value itself has.
                inside = inside[-max(len(NUMBER.findall(fact["value"])), 1):] if ok and not key.endswith("_id") else [] if ok else inside[-1:]
                found = fact["value"] if ok else before[-30:]
            else:
                inside = inside[-1:]
                ok = bool(inside) and number_matches(inside[0].group(), sentence[inside[0].end():], fact)
                found = inside[0].group() if inside else before[-30:]
            if not quantity:
                done.update(t.start() for t in inside)
            if not quantity and not key.endswith("_id"):
                numbers += 1
                correct += ok
            if not ok:
                problem("wrong_number", f"{found} {tag.group(0)}", f"the fact is {fact['value']} ({fact['unit']})")

            subject = facts[key.rsplit("_", 1)[0] + "_id"]["value"] if key.startswith("deployment_") else SUBJECT[key.split("_")[0]]
            if (subject not in sentence) if key.startswith("deployment_") else (subject not in TAG.sub("", sentence).lower()):
                problem("wrong_subject", f"{found} {tag.group(0)}", f'the sentence must say "{subject}", which is what this fact is about')

            if fact["unit"].startswith("change") and ok and not quantity:
                has_change = True
                right = "up" if fact["value"] > 0 else "down" if fact["value"] < 0 else None
                # The words next to the number count first: one sentence can hold a rise and a fall.
                ends = [m.end() for m in re.finditer(r"[;,:](?!\d)|\b(?:and|but|while|whereas)\b", sentence)]
                clause = sentence[max([e for e in ends if e <= inside[0].start()], default=0):
                                  min([e for e in ends if e >= tag.end()], default=len(sentence))]
                said = directions(clause) or directions(sentence)
                if said - {right} or (not said and right and found[0] not in "+-"):
                    problem("wrong_direction", f"{found} {tag.group(0)}", f"the change is {fact['value']:+}, so it went {right or 'neither up nor down'}")

        for m in re.finditer(r"\bday (\d+)\b", plain, re.I):
            if int(m.group(1)) in (day, day - 1):
                done.add(m.start(1))
        for t in tokens:
            if t.start() not in done:
                numbers += 1
                known = any(t.group() in f["value"] if f["unit"] == "text" else number_matches(t.group(), plain[t.end():], f) for f in facts.values())
                problem("no_source" if known else "not_in_facts", t.group(),
                        "put the key of the fact after it" if known else "this number is not in the facts")
        for m in quantities.values():
            problem("quantity_without_fact", m.group(), "put the key of a share directly after this word, or leave the word out")
        for m in NUMBER_WORD.finditer(TAG.sub(lambda t: " " * len(t.group()), plain)):
            numbers += 1
            problem("not_in_facts", m.group(), "write numbers as digits, copied from the facts")

        words = TAG.sub("", sentence)  # without gaps, for rules about neighboring words
        if directions(words) and not has_change:
            problem("claim_without_fact", sentence, "a rise or fall needs a change fact in the same sentence")
        for m in CAUSE.finditer(words):
            if not POSSIBLE_JUST_BEFORE.search(words[:m.start()]):
                problem("stated_cause", m.group(), 'the facts do not show causes; write "possibly" directly before it or leave it out')
        for m in EVENT.finditer(words):
            if not re.search(r"\bpossibl[ey]\b", words[:m.start()], re.I):
                problem("stated_cause", m.group(), 'not confirmed by the facts; write "possible" before it or leave it out')

    for key in REQUIRED:
        if key not in used:
            problem("missing_fact", key, "the report must include this fact")
    return {"problems": problems, "numbers": numbers, "correct": correct}
