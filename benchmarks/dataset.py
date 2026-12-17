"""Generate 500 auditable prompts, grouped by task family; no model answers fabricated."""

import json
import random
import re
from pathlib import Path

CATEGORIES = [
    "knowledge",
    "math",
    "logic",
    "programming",
    "debugging",
    "summarization",
    "classification",
    "extraction",
    "json",
    "instruction",
]


def build():
    rows = []
    rng = random.Random(42)
    facts = [
        ("France", "Paris"),
        ("Japan", "Tokyo"),
        ("Italy", "Rome"),
        ("India", "New Delhi"),
        ("Canada", "Ottawa"),
        ("Spain", "Madrid"),
        ("Germany", "Berlin"),
        ("Brazil", "Brasilia"),
        ("Egypt", "Cairo"),
        ("Kenya", "Nairobi"),
    ]
    for category in CATEGORIES:
        for i in range(50):
            family = i // 10
            n = i % 10
            a = 11 + n * 7 + family
            b = rng.randint(2, 20)
            expected = None
            rubric = "exact"
            if category == "knowledge":
                country, capital = facts[n]
                templates = [
                    (
                        f"What is the capital city of {country}? Answer with the city name only.",
                        capital,
                    ),
                    (
                        f"Name the chemical symbol for this element: {['hydrogen', 'oxygen', 'carbon', 'nitrogen', 'helium', 'iron', 'gold', 'silver', 'sodium', 'calcium'][n]}. Reply with the symbol.",
                        ["H", "O", "C", "N", "He", "Fe", "Au", "Ag", "Na", "Ca"][n],
                    ),
                    (
                        f"Name the planet described as {['closest to the Sun', 'second from the Sun', 'third from the Sun', 'fourth from the Sun', 'fifth from the Sun', 'sixth from the Sun', 'seventh from the Sun', 'eighth from the Sun', 'the largest in the solar system', 'the hottest on average'][n]}. Reply with its name.",
                        [
                            "Mercury",
                            "Venus",
                            "Earth",
                            "Mars",
                            "Jupiter",
                            "Saturn",
                            "Uranus",
                            "Neptune",
                            "Jupiter",
                            "Venus",
                        ][n],
                    ),
                    (
                        f"Convert the binary number {n + 3:b} to decimal. Answer only the number.",
                        str(n + 3),
                    ),
                    (
                        f"Name the opposite direction to {['north', 'south', 'east', 'west', 'northeast', 'northwest', 'southeast', 'southwest', 'up', 'down'][n]}. Reply with one word.",
                        [
                            "south",
                            "north",
                            "west",
                            "east",
                            "southwest",
                            "southeast",
                            "northwest",
                            "northeast",
                            "down",
                            "up",
                        ][n],
                    ),
                ]
                prompt, expected = templates[family]
                if family == 1:
                    rubric = "exact_case"
            elif category == "math":
                prompt, expected = [
                    (f"Calculate {a} + {b}. Return only the integer.", str(a + b)),
                    (f"Multiply {a} by {b}. Return only the result.", str(a * b)),
                    (
                        f"A shop has {a + b} items and sells {b}. How many remain? Only the number.",
                        str(a),
                    ),
                    (
                        f"What is the remainder of {a} divided by {b}? Only the number.",
                        str(a % b),
                    ),
                    (
                        f"A rectangle has width {a} and height {b}. Find its perimeter. Only the number.",
                        str(2 * (a + b)),
                    ),
                ][family]
            elif category == "logic":
                prompt, expected = [
                    (
                        f"All {a} daxes are green. Some green objects are round. Must every dax be round? Answer yes or no.",
                        "no",
                    ),
                    (
                        f"If a lamp is on then a sensor reads high. The sensor reads low at minute {a}. Can the lamp be on? Answer yes or no.",
                        "no",
                    ),
                    (
                        f"Order these integers from smallest to largest: {a}, {b}, {a + b}. Return a comma-separated list.",
                        ",".join(map(str, sorted([a, b, a + b]))),
                    ),
                    (
                        f"A queue has {a} people before Lee and {b} after Lee. How many people are in the queue? Only the integer.",
                        str(a + b + 1),
                    ),
                    (
                        f"The sequence doubles each time: {a}, {2 * a}, {4 * a}. What comes next? Only the integer.",
                        str(8 * a),
                    ),
                ][family]
            elif category == "programming":
                snippets = [
                    (f"print(sum([{a}, {b}]))", str(a + b)),
                    (f'print(len("{"x" * (n + 2)}"))', str(n + 2)),
                    (f"print(sorted([{a}, {b}])[0])", str(min(a, b))),
                    (f"print({a} // {b})", str(a // b)),
                    (f"print(list(range({n + 2}))[-1])", str(n + 1)),
                ]
                code, expected = snippets[family]
                prompt = f"What does this Python code print? Return only the printed output.\n{code}"
            elif category == "debugging":
                code, label = [
                    (f"for i in range({a})\n    print(i)", "SyntaxError"),
                    (f"x = {a} / 0", "ZeroDivisionError"),
                    (f"xs = [{a}]; print(xs[{b}])", "IndexError"),
                    (f"print(missing_variable_{n})", "NameError"),
                    (f'int("invalid{n}")', "ValueError"),
                ][family]
                prompt = f"Debug this Python snippet. Which exception occurs? Return only its class name.\n{code}"
                expected = label
            elif category == "summarization":
                subjects = [
                    "a library",
                    "a clinic",
                    "a school",
                    "a train station",
                    "a museum",
                ]
                subject = subjects[family]
                prompt = f"Summarize in one sentence: On Monday, {subject} opened at {n + 6}:00 (24-hour clock). It served {a} visitors. The staff closed it at {n + 12}:00 after routine maintenance."
                expected = [subject, str(n + 6), str(a), str(n + 12), "maintenance"]
                rubric = "key_facts"
            elif category == "classification":
                positive = [
                    "excellent",
                    "wonderful",
                    "delightful",
                    "helpful",
                    "reliable",
                ]
                negative = ["awful", "broken", "terrible", "useless", "disappointing"]
                word = (positive if n % 2 == 0 else negative)[family]
                prompt = f'Classify the sentiment as positive or negative. Return one label. Text: "The service on visit {n + 1} was {word}."'
                expected = "positive" if n % 2 == 0 else "negative"
            elif category == "extraction":
                labels = ["invoice", "ticket", "order", "parcel", "record"]
                label = labels[family]
                prompt = f'Extract only the {label} identifier from: "Customer asked about {label} AX-{1000 + n}, created on Tuesday."'
                expected = f"AX-{1000 + n}"
            elif category == "json":
                keys = ["count", "quantity", "visitors", "items", "seats"]
                key = keys[family]
                prompt = f'Return only a JSON object with keys "{key}" and "active". The {key} is {a}, and active is true.'
                expected = {key: a, "active": True}
                rubric = "json_fields"
            else:
                prompt, expected, rubric = [
                    (
                        f"Return the word ready exactly {n + 1} times separated by spaces.",
                        " ".join(["ready"] * (n + 1)),
                        "exact",
                    ),
                    (
                        f"Write exactly {n + 2} lowercase letter a characters with no spaces.",
                        "a" * (n + 2),
                        "exact",
                    ),
                    (
                        f"Return only the reverse of this string: abc{n}z",
                        f"abc{n}z"[::-1],
                        "exact",
                    ),
                    (
                        f"Convert this word to uppercase and return only it: item{n}",
                        f"ITEM{n}",
                        "exact_case",
                    ),
                    (
                        f"Return a JSON array of the first {n + 1} positive integers.",
                        list(range(1, n + 2)),
                        "json_fields",
                    ),
                ][family]
            rows.append(
                {
                    "id": f"{category}-{i:03}",
                    "category": category,
                    "group_id": f"{category}-family-{family}",
                    "prompt": prompt,
                    "expected": expected,
                    "rubric": rubric,
                }
            )
    assert len(rows) == 500 and len({r["prompt"] for r in rows}) == 500
    return rows


def score(answer, row):
    text = answer.strip()
    rubric = row["rubric"]
    expected = row["expected"]
    if rubric == "json_fields":
        try:
            return float(json.loads(text) == expected)
        except ValueError:
            return 0.0
    if rubric == "key_facts":
        facts = sum(
            bool(
                re.search(
                    r"(?<!\w)" + re.escape(str(f).lower()) + r"(?!\w)", text.lower()
                )
            )
            for f in expected
        ) / len(expected)
        return facts * (1 if len(text.split()) <= 60 else 0.5)
    if rubric == "exact_case":
        return float(text == expected)
    return float(text.lower().rstrip(".") == str(expected).lower().rstrip("."))


if __name__ == "__main__":
    target = Path(__file__).parent / "data/prompts.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(build(), indent=2))
    print(f"Wrote {len(build())} authored prompts to {target}")
