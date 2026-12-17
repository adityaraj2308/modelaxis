"""1,000 authored tasks; new-family holdout fixed before collecting any responses."""

import hashlib, json, random
from pathlib import Path
from dataset import build as legacy, score


def build():
    rows = legacy()
    for r in rows:
        r["partition"] = "train"
        r["sampled"] = 2 <= int(r["id"].split("-")[-1]) % 10 < 4
    for category in sorted({r["category"] for r in rows}):
        for family in range(5):
            partition = ["validation", "calibration", "calibration", "test", "test"][
                family
            ]
            for n in range(10):
                a = n + 3
                b = n + 7
                rubric = "exact"
                if category == "knowledge":
                    choices = [
                        (
                            f"Which continent contains {['Kenya', 'Egypt', 'Ghana', 'Nigeria', 'Morocco', 'Tunisia', 'Algeria', 'Uganda', 'Zambia', 'Angola'][n]}? Give only its name.",
                            "Africa",
                        ),
                        (
                            f"Water freezes at zero degrees on the Celsius scale. Express this temperature in Fahrenheit; output only the number. Trial label: {chr(65 + n)}.",
                            "32",
                        ),
                        (
                            f'Name the language whose standard greeting is "{["bonjour", "hola", "ciao", "hallo", "olá", "namaste", "konnichiwa", "annyeong", "marhaba", "hej"][n]}". Output its English language name only.',
                            [
                                "French",
                                "Spanish",
                                "Italian",
                                "German",
                                "Portuguese",
                                "Hindi",
                                "Japanese",
                                "Korean",
                                "Arabic",
                                "Swedish",
                            ][n],
                        ),
                        (
                            f"Identify the SI unit used to measure {['electric current', 'amount of substance', 'temperature', 'length', 'mass', 'time', 'luminous intensity', 'force', 'energy', 'power'][n]}. Output the unit name only.",
                            [
                                "ampere",
                                "mole",
                                "kelvin",
                                "metre",
                                "kilogram",
                                "second",
                                "candela",
                                "newton",
                                "joule",
                                "watt",
                            ][n],
                        ),
                        (
                            f"Which organ primarily performs this function: {['pumping blood', 'filtering blood to make urine', 'gas exchange', 'producing bile', 'controlling thought', 'absorbing most nutrients', 'storing urine', 'digesting food with acid', 'protecting the body surface', 'detecting light'][n]}? Output only the organ name.",
                            [
                                "heart",
                                "kidneys",
                                "lungs",
                                "liver",
                                "brain",
                                "small intestine",
                                "bladder",
                                "stomach",
                                "skin",
                                "eyes",
                            ][n],
                        ),
                    ]
                    prompt, expected = choices[family]
                elif category == "math":
                    prompt, expected = [
                        (
                            f"Calculate the average of {a}, {a + 2}, and {a + 4}. Give only the number.",
                            str(a + 2),
                        ),
                        (
                            f"Solve for x: 3x + {b} = {3 * a + b}. Respond only with x.",
                            str(a),
                        ),
                        (
                            f"Calculate {a * 10}% of 200. Return only the number.",
                            str(a * 20),
                        ),
                        (
                            f"A triangle has base {a * 2} cm and height {b} cm. Calculate its area in square cm. Give only the integer.",
                            str(a * b),
                        ),
                        (
                            f"Calculate the greatest common divisor of {a * 3} and {a * 4}. Reply only with the integer.",
                            str(a),
                        ),
                    ][family]
                elif category == "logic":
                    prompt, expected = [
                        (
                            f"If all zibs are wugs and no wug is red, can any zib be red? Answer yes or no. There are {a} zibs.",
                            "no",
                        ),
                        (
                            f"A fair coin is tossed {a} times. Are the results of two different tosses independent? Reply yes or no.",
                            "yes",
                        ),
                        (
                            f"Mira is older than Jo. Jo is older than Pat. Of these three people, who is youngest? Return one name. They live in apartment {a}.",
                            "Pat",
                        ),
                        (
                            f"There are {a} red and {b} blue marbles. How many must be drawn without looking to guarantee two of the same color? Output only the integer.",
                            "3",
                        ),
                        (
                            f"A calendar uses a seven-day week. If today is Monday, what weekday is it after {n + 1} days? Return the weekday only.",
                            [
                                "Tuesday",
                                "Wednesday",
                                "Thursday",
                                "Friday",
                                "Saturday",
                                "Sunday",
                                "Monday",
                                "Tuesday",
                                "Wednesday",
                                "Thursday",
                            ][n],
                        ),
                    ][family]
                elif category == "programming":
                    code, expected = [
                        (f"print({a} % 2 == 0)", str(a % 2 == 0)),
                        (f"print([x * 2 for x in range({a})][-1])", str(2 * (a - 1))),
                        (f'd = {{"x": {a}}}; print(d.get("y", {b}))', str(b)),
                        (f"xs = [{a}, {b}]; xs.append({a + b}); print(len(xs))", "3"),
                        (
                            f'print("abcdefghijklmnopqrst"[{n}:{n + 2}])',
                            "abcdefghijklmnopqrst"[n : n + 2],
                        ),
                    ][family]
                    prompt = f"Read this Python program and give exactly its printed output, without explanation:\n{code}"
                elif category == "debugging":
                    code, expected = [
                        (f'x = {{"a": {a}}}; print(x["b"])', "KeyError"),
                        (f'print("x" + {a})', "TypeError"),
                        (f"x = {a}; x.append(1)", "AttributeError"),
                        (f"assert {a} < 0", "AssertionError"),
                        (f"next(iter([]), {a}); next(iter([]))", "StopIteration"),
                    ][family]
                    prompt = f"Identify the Python exception raised by this code. Output the exception class only.\n{code}"
                    rubric = "exact_case"
                elif category == "summarization":
                    topic = ["workshop", "market", "concert", "exhibition", "festival"][
                        family
                    ]
                    prompt = f"Condense the following report into one sentence (at most 40 words), preserving the event, location, attendance and outcome: A {topic} was held in hall {a}. It attracted {b * 10} visitors. The event raised {a * 100} dollars for charity."
                    expected = [topic, str(a), str(b * 10), str(a * 100), "charity"]
                    rubric = "key_facts"
                elif category == "classification":
                    prompt, expected = [
                        (
                            f'Label the intent of "Please cancel booking {a}" as cancel, purchase or inquire. Return the label only.',
                            "cancel",
                        ),
                        (
                            f'Is the following message spam or legitimate? "You won {a} million dollars! Send your password now." Return only the label.',
                            "spam",
                        ),
                        (
                            f'Classify the sentiment: "I waited {a} hours and the meal was cold." Reply positive, neutral or negative only.',
                            "negative",
                        ),
                        (
                            f'Choose a topic label (sports, technology, weather): "The processor has {a} cores and supports virtualization." Return the label only.',
                            "technology",
                        ),
                        (
                            f'Classify this assertion as fact or opinion: "This is the most beautiful of the {a} paintings." Output one label only.',
                            "opinion",
                        ),
                    ][family]
                elif category == "extraction":
                    prompt, expected = [
                        (
                            f"Extract the email address only: Contact person {a} at member{a}@example.test for support.",
                            f"member{a}@example.test",
                        ),
                        (
                            f"Extract the date only from: Meeting {a} is scheduled for 2026-12-{n + 10}.",
                            f"2026-12-{n + 10}",
                        ),
                        (
                            f"Extract the currency code only: Payment reference {a} lists amount {b} EUR.",
                            "EUR",
                        ),
                        (
                            f"Extract the city only: The package numbered {a} will arrive in Lisbon on Friday.",
                            "Lisbon",
                        ),
                        (
                            f"Extract the HTTP status code only: Request trace-{a} failed with status 404, and retry count is {b}.",
                            "404",
                        ),
                    ][family]
                elif category == "json":
                    prompt, expected = [
                        (
                            f'Output JSON only: an object with "name" equal to "item{a}" and "price" equal to {b}.',
                            {"name": f"item{a}", "price": b},
                        ),
                        (
                            f"Output JSON only: an array containing {a}, {b}, and null in that order.",
                            [a, b, None],
                        ),
                        (
                            f"Convert to JSON only: enabled=false; attempts={a}.",
                            {"enabled": False, "attempts": a},
                        ),
                        (
                            f'Produce only a JSON object where "user" contains an object with "id":{a} and "verified":true.',
                            {"user": {"id": a, "verified": True}},
                        ),
                        (
                            f'Produce only a JSON object with "tags" containing ["red","blue"] and "count" equal to {a}.',
                            {"tags": ["red", "blue"], "count": a},
                        ),
                    ][family]
                    rubric = "json_fields"
                else:
                    prompt, expected = [
                        (
                            f"Output these words separated by a single hyphen and nothing else: red green blue item{a}.",
                            f"red-green-blue-item{a}",
                        ),
                        (
                            f"Output only the third word in this sequence: alpha beta token{a} delta.",
                            f"token{a}",
                        ),
                        (
                            f"Remove all spaces from this text and output nothing else: a b {a} c d.",
                            f"ab{a}cd",
                        ),
                        (
                            f"Output exactly this text in lowercase: HELLO ITEM{a}.",
                            f"hello item{a}",
                        ),
                        (
                            f"Output only the first letter of each word, joined together: bright amber tree item{a}.",
                            "bati",
                        ),
                    ][family]
                count = {"train": 2, "validation": 2, "calibration": 3, "test": 4}[
                    partition
                ]
                rows.append(
                    {
                        "id": f"v3-{category}-{family}-{n}",
                        "category": category,
                        "group_id": f"v3-{category}-family-{family}",
                        "prompt": prompt,
                        "expected": expected,
                        "rubric": rubric,
                        "partition": partition,
                        "sampled": n < count,
                    }
                )
    assert len(rows) == 1000 and len({r["prompt"] for r in rows}) == 1000
    return rows


if __name__ == "__main__":
    rows = build()
    dest = Path(__file__).parent / "data"
    dest.mkdir(exist_ok=True)
    payload = json.dumps(rows, indent=2)
    (dest / "prompts-v3.json").write_bytes(payload.encode())
    manifest = {
        "dataset_sha256": hashlib.sha256(payload.encode()).hexdigest(),
        "split_policy": "Previous families used for development training only; new families preassigned to validation/calibration/test before inference. No holdout-driven tuning.",
        "sample_counts": {
            p: sum(r["partition"] == p and r["sampled"] for r in rows)
            for p in ["train", "validation", "calibration", "test"]
        },
        "models": ["ollama/qwen2.5:0.5b", "ollama/qwen2.5:1.5b", "ollama/qwen2.5:3b"],
        "max_tokens": 128,
        "temperature": 0,
        "thresholds": [0.3, 0.5, 0.7, 0.8, 0.9],
        "seed": 42,
    }
    (dest / "manifest-v3.json").write_text(json.dumps(manifest, indent=2))
    print(manifest)
