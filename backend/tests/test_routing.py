import pytest
from app.routing import fit, choose, evaluate


def observations():
    # Synthetic fixtures test mechanics; never published as model benchmarks.
    return [
        {
            "prompt": f"Explain topic {i} in detail",
            "model": model,
            "quality": quality,
            "cost_micros": cost,
            "latency_ms": latency,
        }
        for i in range(20)
        for model, quality, cost, latency in [
            ("cheap", 0.75, 1, 200),
            ("quality", 0.95, 5, 500),
        ]
    ]


def test_quality_constraint_and_abstention():
    predictors = fit(observations())
    assert choose(predictors, "Explain a topic", 0.7)[0] == "cheap"
    assert choose(predictors, "Explain a topic", 0.9)[0] == "quality"
    with pytest.raises(ValueError, match="No model"):
        choose(predictors, "Explain a topic", 0.99)


def test_reproducible_heldout_comparison():
    result = evaluate(observations())
    assert result == evaluate(observations())
    assert len(result["strategies"]) == 6
    assert result["train_rows"] + result["test_rows"] == 40
    assert result["strategies"]["adaptive"]["quality"] >= 0.7


def test_dataset_validation_and_experiment(client, workspace):
    rows = observations()
    body = {"name": "Synthetic test fixture", "rows": rows}
    response = client.post(f"/api/workspaces/{workspace}/datasets", json=body)
    assert response.status_code == 201
    dataset = response.json()["id"]
    assert (
        client.post(
            f"/api/workspaces/{workspace}/datasets/{dataset}/experiments"
        ).status_code
        == 202
    )
    experiments = client.get(f"/api/workspaces/{workspace}/experiments").json()
    assert experiments[0]["status"] == "completed"
    assert "strategies" in experiments[0]["result"]
    body["rows"] = [rows[0], rows[0]]
    assert (
        client.post(f"/api/workspaces/{workspace}/datasets", json=body).status_code
        == 422
    )
