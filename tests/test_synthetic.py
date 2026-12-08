import pandas as pd

from analyst import synthetic


def _dates(df):
    return pd.to_datetime(df["Date"], format="%m/%d/%Y")


def test_same_seed_gives_same_data():
    a = synthetic.generate(seed=7)
    b = synthetic.generate(seed=7)
    pd.testing.assert_frame_equal(a, b)


def test_muffin_stockout_is_planted(raw_pos):
    d = _dates(raw_pos)
    hit = raw_pos[(raw_pos.Item == "Blueberry Muffin") & (raw_pos.Store == "Downtown")
                  & d.between("2025-06-10", "2025-06-16")]
    assert hit.empty


def test_riverside_renovation_is_planted(raw_pos):
    d = _dates(raw_pos)
    assert raw_pos[(raw_pos.Store == "Riverside") & d.between("2025-08-04", "2025-08-10")].empty


def test_pumpkin_spice_only_in_season(raw_pos):
    d = _dates(raw_pos[raw_pos.Item == "Pumpkin Spice Latte"])
    assert d.min() >= pd.Timestamp("2025-09-01")
    assert d.max() <= pd.Timestamp("2025-11-30")


def test_latte_price_change(raw_pos):
    latte = raw_pos[(raw_pos.Item == "Latte") & (raw_pos.Price.astype(float) > 0)]
    d = _dates(latte)
    assert set(latte[d < "2025-03-01"].Price.astype(float)) == {4.75}
    assert set(latte[d >= "2025-03-01"].Price.astype(float)) == {5.30}
