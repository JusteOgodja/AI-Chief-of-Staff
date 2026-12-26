from backend.agents.esim_guard import EsimGuardedExtractor
from backend.config.paths import BENCHMARKS_DIR
from scripts.evaluate_esim_review_holdout import GoldOracle, MeteredProvider, evaluate, load_frozen_fixture


def test_frozen_fixture_hashes_and_existing_oracle_regression(tmp_path):
    fixture = BENCHMARKS_DIR / "esim-review-holdout"
    gold, inbound, gold_hash, inbox_hash = load_frozen_fixture(fixture)
    oracle = GoldOracle()
    meter = MeteredProvider(oracle)
    result = evaluate(
        gold, inbound, EsimGuardedExtractor(meter), tmp_path / "regression",
        "oracle-plumbing-only", gold_hash, inbox_hash, meter, oracle, fixture,
    )
    assert result["uses_gold_supplied_fake_extractor"]
    assert result["state_correct"] == result["files"] == 12
    assert result["accepted_facts_correct"] == result["accepted_facts_expected"] == 12
    assert result["accepted_facts_observed"] == 12
    assert result["pending_correct"] == result["pending_expected"] == 4
    assert result["pending_observed"] == 4
    assert result["transitions_correct"] == result["transitions_expected"] == 5
    assert result["transitions_observed"] == 5
    assert result["transitions_correct_previous_source"] == 5
    assert result["retained_correct"] == result["retained_expected"] == 6
    assert result["replay_counts"] == {}
    _, cases, gold_hash, inbox_hash = load_frozen_fixture(BENCHMARKS_DIR / "esim-validation-v2")
    assert len(cases) == 18
    assert gold_hash == "72f404e3cc23efb183277282f4bf655d6e9f2b2d0f4aa6ad47a694a195114d6a"
    assert inbox_hash == "0fb6e2d72b23611f68775a2b5d02f2730400cb7cf170af6d4d6a8bfac19d0911"
