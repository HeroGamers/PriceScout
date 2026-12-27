from datetime import date, timedelta

from patterns import episodes, insights

DAY = date(2026, 12, 27)


def fixture(gaps=(14, 14, 14, 14, 14, 14, 14)):
    day = DAY - timedelta(days=sum(gaps) + 7)
    values = [(day - timedelta(days=5), 2000)]
    for gap in [0, *gaps]:
        day += timedelta(days=gap)
        values.extend(
            [
                (day, 1200),
                (day + timedelta(days=1), 1000),
                (day + timedelta(days=5), 2000),
            ]
        )
    return {
        "price": 2000,
        "h": [[t.strftime("%Y%m%d"), p] for t, p in reversed(values)],
        "sourceDay": DAY.isoformat(),
    }


def test_drop_and_recovery_only_complete_drops():
    history = [
        ["20261220", 2000],
        ["20261218", 1000],
        ["20261217", 1300],
        ["20261210", 2000],
    ]
    done, active = episodes(history, DAY.toordinal())
    assert len(done) == 1 and done[0]["low"] == 1000 and not active
    assert episodes(history[1:], DAY.toordinal())[0] == []
    assert not episodes(
        [["20261225", 2000], ["20261101", 1200], ["20261027", 2000]], DAY.toordinal()
    )[0]
    assert not episodes(
        [["20261225", 2000], ["20261215", 1800], ["20261205", 2000]], DAY.toordinal()
    )[0]


def test_forecast_suppressed_for_weak_or_ineligible_series():
    day = DAY.isoformat()
    row = fixture()
    data = insights(row, day, details=True)
    assert (
        data
        and data["typical_low"] == 1000
        and data["count"] == 8
        and len(data["episodes"]) == 8
    )
    assert (
        data["estimate"]["from"] == "2026-12-31"
        and data["estimate"]["through"] == "2027-01-06"
    )
    assert insights(fixture((14, 14, 14)), day) is None
    for extra in [
        {"price": 900},
        {"sourceDay": "2026-12-10"},
        {"sale": True},
        {"future": [{"day": "2027-01-08"}]},
    ]:
        assert "estimate" not in (insights({**row, **extra}, day) or {})
    assert "estimate" not in (insights(fixture((7, 21, 35, 28, 21, 14, 21)), day) or {})
    assert "estimate" not in (insights(fixture((14, 14, 14, 14)), day) or {})
    for key in ["sizeConflict", "flyer", "upcoming", "groupOffer"]:
        assert insights({**row, key: True}, day) is None


def test_prior_estimate_does_not_consume_future_data():
    row = fixture()
    prior = insights(row, DAY.isoformat(), details=True)
    assert prior
    assert prior == insights(
        {**row, "h": [["20270102", 700], *row["h"]]}, DAY.isoformat(), details=True
    )


def repeated(months=24):
    points = []
    for offset in range(months):
        year, month = divmod(2024 * 12 + 10 + offset, 12)
        # One paired drop per quarter. January has no observation.
        if month == 0:
            continue
        t = date(year, month + 1, 1)
        points.append((t, 2000))
        if (month + 1) % 3 == 0:
            points.extend(
                [(t + timedelta(days=2), 1100), (t + timedelta(days=4), 1900)]
            )
    return {"h": [[t.strftime("%Y%m%d"), p] for t, p in reversed(points)]}


def test_complete_months_preserve_gaps_and_ignore_date_window_bias():
    from patterns import monthly_drops

    row = repeated()
    data = monthly_drops(row, "2026-12-27")
    assert data and data["count"] == 8 and data["repeated_months"] == [3, 6, 9, 12]
    assert data["from"] == "2024-11" and data["through"] == "2026-10"
    assert data["months"][1]["starts"] == [{"day": "2024-12-03", "low": 1100}]
    assert data["months"][2] == {"month": "2025-01", "starts": [], "records": 0}
    assert data["months"][3] == {"month": "2025-02", "starts": [], "records": 1}
    assert not monthly_drops(repeated(13), "2026-12-27")
    for flag in ("flyer", "groupOffer", "upcoming", "sizeConflict"):
        assert not monthly_drops({**row, flag: True}, "2026-12-27")
    # November has the full 35-day follow-up window only from 4 January.
    a = monthly_drops(row, "2027-01-03")
    b = monthly_drops(row, "2027-01-04")
    assert a and b and a["through"] == "2026-10" and b["through"] == "2026-11"


def test_recovery_in_another_month_is_attributed_to_the_fall():
    from patterns import monthly_drops

    row = repeated()
    row["h"] = [["20261215", 1000], ["20261103", 2000], ["20261031", 900], *row["h"]]
    result = monthly_drops(row, "2026-12-27")
    assert result and result["count"] == 9
    assert result["months"][-1]["starts"] == [{"day": "2026-10-31", "low": 900}]
    assert result["months"][0]["records"] == 1
    assert 10 not in result["repeated_months"]
