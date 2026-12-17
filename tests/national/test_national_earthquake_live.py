
import json
import time

from unittest.mock import patch

from backend.services.model_loader import model_loader

from backend.services.national.national_earthquake_service import (
    national_earthquake_service
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - LIVE NATIONAL EARTHQUAKE TEST")
    print("=" * 65)

    started = time.monotonic()

    service = national_earthquake_service

    # Test 1: Load actual trained models

    model_loader.load_all_models()

    print("\n[1] Trained models loaded: PASSED")

    # Retrieve actual earthquake records

    print("\nRetrieving national earthquake records...")

    result = service.assess_national_earthquakes(
        allow_live_fetch=True
    )

    if result["status"] == "unavailable":

        print("\nLIVE EARTHQUAKE DATA UNAVAILABLE")

        print(
            "Error:",
            result.get("provider_error")
        )

        return

    # Test 2: National assessment

    assert result["status"] in (
        "success",
        "partial"
    )

    print("\n[2] National assessment: PASSED")

    # Test 3: Data source

    assert result["source"] == "USGS Earthquake Catalog"

    print("[3] USGS data source: PASSED")

    summary = result["summary"]

    events = result["earthquakes"]

    ml_analysis = result["ml_analysis"]

    # Test 4: Event accounting

    assert summary["events_returned"] == (
        summary["events_analyzed"]
        + summary["events_skipped"]
    )

    assert len(events) == summary["events_analyzed"]

    print("[4] Earthquake event accounting: PASSED")

    # Test 5: Geographic validation

    for event in events:

        assert 6 <= event["latitude"] <= 38

        assert 68 <= event["longitude"] <= 98

    print("[5] Geographic validation: PASSED")

    # Test 6: Magnitude distribution

    assert sum(
        summary["magnitude_distribution"].values()
    ) == len(events)

    print("[6] Magnitude distribution: PASSED")

    # Test 7: Recent activity

    assert (
        0
        <= summary["events_last_24_hours"]
        <= summary["events_last_7_days"]
        <= len(events)
    )

    print("[7] Recent activity accounting: PASSED")

    # Test 8: Strongest earthquake

    if events:

        assert summary["maximum_magnitude"] == max(
            event["magnitude"]
            for event in events
        )

        print("[8] Strongest earthquake: PASSED")

    else:

        assert summary["maximum_magnitude"] is None

        print("[8] Empty earthquake handling: PASSED")

    # Test 9: Actual model integration

    assert (
        ml_analysis["predictions_generated"]
        + ml_analysis["prediction_errors"]
        == len(events)
    )

    model_verified = (
        len(events) > 0
        and ml_analysis["prediction_errors"] == 0
        and ml_analysis["predictions_generated"] == len(events)
    )

    if model_verified:

        print("[9] Actual XGBoost integration: PASSED")

    elif not events:

        print("[9] Actual XGBoost integration: NOT TESTED")

    else:

        print("[9] Actual XGBoost integration: PARTIAL")

    # Test 10: Future prediction protection

    assert result["future_prediction_available"] is False

    print("[10] Future prediction protection: PASSED")

    # Test 11: JSON compatibility

    json.dumps(result, allow_nan=False)

    print("[11] JSON compatibility: PASSED")

    # Test 12: Cache reuse

    cache_started = time.monotonic()

    with patch.object(
        service,
        "fetch_earthquakes",
        side_effect=AssertionError(
            "Unexpected external API request."
        )
    ) as fetch:

        cached_result = (
            service.assess_national_earthquakes(
                allow_live_fetch=False
            )
        )

        fetch.assert_not_called()

    assert cached_result["retrieval_status"] == "cached"

    assert (
        cached_result["summary"]["events_analyzed"]
        == len(events)
    )

    cache_duration = time.monotonic() - cache_started

    print("[12] Cache reuse: PASSED")

    # Print actual national earthquake information

    print("\n" + "=" * 65)
    print("NATIONAL EARTHQUAKE SUMMARY")
    print("=" * 65)

    print("Assessment status:", result["status"])

    print("Monitoring area:", result["monitoring_area"])

    print("Data source:", result["source"])

    print("Retrieved at:", result["fetched_at"])

    print("Retrieval status:", result["retrieval_status"])

    print("Monitoring period:", service.past_days, "days")

    print("Minimum magnitude:", service.min_magnitude)

    print("Events returned:", summary["events_returned"])

    print("Events analyzed:", summary["events_analyzed"])

    print("Events skipped:", summary["events_skipped"])

    print("Last 24 hours:", summary["events_last_24_hours"])

    print("Last 7 days:", summary["events_last_7_days"])

    print("Magnitude 5+:", summary["events_magnitude_5_plus"])

    print("Magnitude 6+:", summary["events_magnitude_6_plus"])

    print("Maximum magnitude:", summary["maximum_magnitude"])

    print("Average magnitude:", summary["average_magnitude"])

    print("Average depth:", summary["average_depth_km"], "km")

    print("Event limit reached:", summary["event_limit_reached"])

    print("\nMAGNITUDE DISTRIBUTION:")

    print(json.dumps(
        summary["magnitude_distribution"],
        indent=4
    ))

    print("\nSTRONGEST EARTHQUAKE:")

    print(json.dumps(
        summary["strongest_earthquake"],
        indent=4
    ))

    print("\nLATEST EARTHQUAKE:")

    print(json.dumps(
        summary["latest_earthquake"],
        indent=4
    ))

    # Display latest recorded earthquakes

    print("\n" + "=" * 65)
    print("LATEST 10 RECORDED EARTHQUAKES")
    print("=" * 65)

    for index, event in enumerate(events[:10], start=1):

        print(f"\n[{index}] {event['place']}")

        print("Magnitude:", event["magnitude"])

        print("Depth:", event["depth_km"], "km")

        print("Latitude:", event["latitude"])

        print("Longitude:", event["longitude"])

        print("Event time:", event["event_time"])

        print("Magnitude category:", event["magnitude_label"])

    # Display actual model outputs

    print("\n" + "=" * 65)
    print("XGBOOST MODEL ANALYSIS")
    print("=" * 65)

    print("Model:", ml_analysis["model"])

    print("Analysis type:", ml_analysis["analysis_type"])

    print(
        "Predictions generated:",
        ml_analysis["predictions_generated"]
    )

    print(
        "Prediction errors:",
        ml_analysis["prediction_errors"]
    )

    print("\nFIRST FIVE MODEL PREDICTIONS:")

    print(json.dumps(
        ml_analysis["predictions"][:5],
        indent=4
    ))

    if ml_analysis["errors"]:

        print("\nMODEL ERRORS:")

        print(json.dumps(
            ml_analysis["errors"][:5],
            indent=4
        ))

    # Final summary

    print("\n" + "=" * 65)
    print("FINAL LIVE VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total checks: 12")

    print("Passed:", 12 if model_verified else 11)

    print("Model integration verified:", model_verified)

    print("Assessment status:", result["status"])

    print("Earthquake records analyzed:", len(events))

    print(
        "Actual ML predictions:",
        ml_analysis["predictions_generated"]
    )

    print("Cached retrieval verified: True")

    print(
        "Initial retrieval:",
        result["retrieval_status"]
    )

    print(
        "Cache cycle duration:",
        round(cache_duration, 3),
        "seconds"
    )

    print(
        "Total execution time:",
        round(time.monotonic() - started, 2),
        "seconds"
    )

    if (
        model_verified
        and result["status"] == "success"
    ):

        print("\nALL LIVE EARTHQUAKE VERIFICATIONS PASSED")

    else:

        print("\nLIVE EARTHQUAKE VERIFICATION PARTIAL")

    print(
        "\nNote: Recorded-event classification is not "
        "future earthquake prediction."
    )


if __name__ == "__main__":

    run_tests()
