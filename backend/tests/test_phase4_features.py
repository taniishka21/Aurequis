from app.ml.features.engineering import (
    CORE_EQUITY_FEATURES,
    OPTIONS_FEATURES,
    compute_point_in_time_features,
    verify_no_future_leakage,
)
from app.ml.preprocessing.sample_generator import generate_sample_datasets


def test_feature_engineering_and_no_future_leakage():
    ohlcv_csv, options_csv, _ = generate_sample_datasets(seed=42)
    res = compute_point_in_time_features(ohlcv_csv, symbol="TECH_ALPHA", options_csv_text=options_csv)

    assert res.options_included is True
    assert res.warmup_rows_dropped >= 59
    assert len(res.df) > 350
    for col in CORE_EQUITY_FEATURES + OPTIONS_FEATURES:
        assert col in res.feature_columns
        assert res.df[col].isna().sum() == 0

    # Latest `horizon_days` rows must have NaN target_class because future close isn't observed
    assert res.df["target_class"].iloc[-1] != res.df["target_class"].iloc[-1]  # NaN check
    assert verify_no_future_leakage(ohlcv_csv, symbol="TECH_ALPHA", options_csv_text=options_csv) is True
