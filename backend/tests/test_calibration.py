import copy
import pytest
from app import intelligence, calibration


def observations():
    rows = []
    for partition, families in [
        ("train", 12),
        ("validation", 4),
        ("calibration", 8),
        ("test", 8),
    ]:
        for family in range(families):
            for model, quality in [("ollama/strong", 1.0), ("ollama/weak", 0.2)]:
                rows.append(
                    dict(
                        prompt=f"Calculate {partition} operation {['alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta', 'theta', 'iota', 'kappa', 'lambda', 'mu'][family]}",
                        group_id=f"{partition}-{family}",
                        partition=partition,
                        model=model,
                        quality=quality,
                        cost_micros=0,
                        latency_ms=10 if model.endswith("weak") else 20,
                    )
                )
    return rows


def test_calibrated_router_meets_feasible_floor_without_online_fit(monkeypatch):
    payload, metadata = intelligence.train(observations())
    assert payload["schema"] == 2
    assert metadata["test"]["adaptive"]["coverage"] == 1
    intelligence.validate(payload, intelligence.sign(payload))
    monkeypatch.setattr(
        intelligence.Ridge, "fit", lambda *a, **k: pytest.fail("No online fit")
    )
    name, details = intelligence.select_model(payload, "Calculate total", minimum=0.7)
    assert name == "ollama/strong" and details["selected"]["quality_lower"] >= 0.7
    with pytest.raises(ValueError):
        intelligence.select_model(payload, "Calculate total", minimum=0.9999)


def test_test_labels_do_not_change_artifact_or_calibration():
    rows = observations()
    first, _ = calibration.train(rows)
    changed = copy.deepcopy(rows)
    for row in changed:
        if row["partition"] == "test":
            row["quality"] = 1 - row["quality"]
            row["latency_ms"] = 1e6
    second, _ = calibration.train(changed)
    assert first == second


def test_effective_sample_size_is_prompt_family_not_duplicate_rows():
    rows = observations()
    first, _ = calibration.train(rows)
    duplicated = []
    for row in rows:
        duplicated.extend([row] * 4)
    second, _ = calibration.train(duplicated)
    for model in first["models"]:
        assert (
            first["models"][model]["quality_buckets"]
            == second["models"][model]["quality_buckets"]
        )


def test_partition_and_corrupted_bound_rejection():
    rows = observations()
    rows[-1]["group_id"] = rows[0]["group_id"]
    with pytest.raises(ValueError, match="family crosses"):
        calibration.train(rows)
    payload, _ = calibration.train(observations())
    payload["models"]["ollama/strong"]["quality_default"]["quality_lower"] = 2
    with pytest.raises(ValueError):
        intelligence.validate(payload, intelligence.sign(payload))


def test_separate_calibration_detects_optimism():
    rows = observations()
    for row in rows:
        if row["partition"] == "calibration":
            row["quality"] = 0
    payload, _ = calibration.train(rows)
    assert payload["models"]["ollama/strong"]["calibration_bias"] > 0.8
    with pytest.raises(ValueError):
        intelligence.select_model(payload, "Calculate total", minimum=0.7)


def test_four_partition_dataset_worker_activation_and_preview(
    client, workspace, monkeypatch
):
    rows = observations()
    for row in rows:
        row["model"] = (
            "ollama/first" if row["model"].endswith("strong") else "ollama/second"
        )
    base = f"/api/workspaces/{workspace}"
    dataset = client.post(
        base + "/datasets", json={"name": "Calibrated contract dataset", "rows": rows}
    )
    assert dataset.status_code == 201, dataset.text
    queued = client.post(base + f"/datasets/{dataset.json()['id']}/train")
    assert queued.status_code == 202
    version = queued.json()["id"]
    assert client.post(base + f"/routing/{version}/activate").status_code == 200
    monkeypatch.setattr(
        intelligence.Ridge,
        "fit",
        lambda *a, **kw: pytest.fail("Inference must not fit"),
    )
    preview = client.post(base + "/routing/preview", json={"prompt": "Calculate total"})
    assert preview.status_code == 200, preview.text
    assert preview.json()["model"] == "ollama/first"
    assert preview.json()["explanation"]["artifact_version"] == version
    assert (
        client.patch(base + "/routing", json={"minimum_quality": 0.9999}).status_code
        == 200
    )
    assert (
        client.post(
            base + "/routing/preview", json={"prompt": "Calculate total"}
        ).status_code
        == 422
    )

    blocked = client.post(
        base + "/routing/preview",
        json={"prompt": "Calculate total", "explain_abstention": True},
    )
    assert blocked.status_code == 200 and blocked.json()["model"] is None
    assert all(s["reasons"] for s in blocked.json()["explanation"]["candidates"])


def test_incomplete_and_duplicate_partitions_fail_closed():
    rows = observations()
    with pytest.raises(ValueError, match="All four"):
        calibration.train([r for r in rows if r["partition"] != "calibration"])
    invalid = copy.deepcopy(rows)
    invalid[0]["partition"] = "unknown"
    with pytest.raises(ValueError, match="Every observation"):
        calibration.train(invalid)
    duplicate = copy.deepcopy(rows)
    duplicate[-1]["prompt"] = duplicate[0]["prompt"]
    with pytest.raises(ValueError, match="Normalized duplicate"):
        calibration.train(duplicate)
    insufficient = [r for r in rows if r["partition"] != "train"] + rows[:2]
    with pytest.raises(ValueError, match="Insufficient"):
        calibration.train(insufficient)


def test_task_classifier_and_unsupported_feature_version():
    examples = {
        "debugging": "Identify the Python exception",
        "programming": "Read this Python program",
        "json": "Output JSON only",
        "summarization": "Summarize this report",
        "extraction": "Extract the name",
        "classification": "Classify the sentiment",
        "math": "Find the remainder of 9 divided by 4",
        "reasoning": "Answer yes or no",
        "instruction": "Output exactly these letters",
        "knowledge": "Name the capital of France",
    }
    assert {calibration.task_type(p) for p in examples.values()} == set(examples)
    payload, _ = calibration.train(observations())
    payload["feature_version"] = "unknown"
    with pytest.raises(ValueError, match="Unsupported"):
        intelligence.validate(payload, intelligence.sign(payload))


def test_corroborated_family_gate():
    rows = observations()
    payload, _ = calibration.train(rows)
    head = payload["models"]["ollama/strong"]["quality_buckets"]["math"]
    assert head["method"] == "pooled-family-jeffreys"
    assert head["independent_families"] == 24
    for r in rows:
        if r["partition"] == "calibration":
            r["quality"] = 0
    payload, _ = calibration.train(rows)
    assert "method" not in payload["models"]["ollama/strong"]["quality_buckets"]["math"]
