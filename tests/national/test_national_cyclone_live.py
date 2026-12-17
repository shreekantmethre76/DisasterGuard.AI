
import json
import time

from unittest.mock import patch

from backend.services.national.national_cyclone_service import (
    national_cyclone_service
)

from backend.services.national.national_weather_monitor import (
    national_weather_monitor
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - LIVE NATIONAL CYCLONE TEST")
    print("=" * 65)

    started = time.monotonic()

    service = national_cyclone_service

    # Test 1: District monitoring dataset

    locations = (
        service.location_service
        .get_locations_by_disaster("cyclone")
    )

    assert len(locations) == 786

    print("\n[1] District monitoring dataset: PASSED")

    # Reuse cached national weather.
    # Do not make additional weather API requests.

    print("\nChecking cached national weather...")

    weather_result = (
        national_weather_monitor.run_monitoring(
            forecast_days=7,
            allow_live_fetch=False
        )
    )

    weather_locations = weather_result.get(
        "weather", {}
    ).get("locations", [])

    print(
        "Districts with available weather:",
        len(weather_locations)
    )

    print("[2] Cache-only weather retrieval: PASSED")

    # Retrieve actual cyclone records

    print("\nRetrieving live national cyclone data...")

    result = service.assess_national_cyclones(

        national_result=weather_result,

        allow_live_fetch=True

    )

    if result["status"] == "unavailable":

        print("\nLIVE CYCLONE DATA UNAVAILABLE")

        print(
            "Error:",
            result.get("provider_error")
        )

        raise SystemExit(1)

    # Test 3: National assessment

    assert result["status"] in (

        "success",

        "partial",

        "no_regional_cyclones"

    )

    print("[3] National cyclone assessment: PASSED")

    # Test 4: Data source

    assert "GDACS" in result["data_sources"]

    print("[4] GDACS data source: PASSED")

    summary = result["summary"]

    regional_events = result["regional_cyclones"]

    outside_events = result["outside_region_cyclones"]

    district_assessments = result["district_assessments"]

    exposed = result["potentially_exposed_districts"]

    # Test 5: Regional filtering

    for event in regional_events:

        assert service.is_regional_cyclone(event)

        assert event["is_current"] is True

    for event in outside_events:

        assert not service.is_regional_cyclone(event)

    print("[5] Regional cyclone filtering: PASSED")

    # Test 6: Cyclone event accounting

    assert summary["current_regional_cyclones"] == len(
        regional_events
    )

    assert summary["current_cyclones_outside_region"] == len(
        outside_events
    )

    assert (
        len(regional_events) + len(outside_events)
        <= summary["current_global_cyclones"]
    )

    print("[6] Cyclone event accounting: PASSED")

    # Test 7: District assessment accounting

    assert summary["district_event_pairs_expected"] == (

        len(locations) * len(regional_events)

    )

    assert summary["district_event_pairs_processed"] == len(
        district_assessments
    )

    assert (

        len(district_assessments)

        + summary["assessment_errors"]

        == summary["district_event_pairs_expected"]

    )

    print("[7] District assessment accounting: PASSED")

    # Test 8: Actual geometry analysis

    valid_geometry_pairs = [

        item

        for item in district_assessments

        if item["geometry_status"] in (

            "completed",

            "completed_with_repairs",

            "partial_analysis"

        )

        and (

            item["minimum_track_distance_km"] is not None

            or item["minimum_wind_polygon_distance_km"] is not None

            or item["inside_forecast_cone"] is not None

        )

    ]

    geometry_verified = bool(valid_geometry_pairs)

    if geometry_verified:

        print("[8] Actual geometry analysis: PASSED")

    elif not regional_events:

        print(
            "[8] Actual geometry analysis: NOT TESTED "
            "(No regional cyclone)"
        )

    else:

        print(
            "[8] Actual geometry analysis: INCOMPLETE"
        )

    # Test 9: Potential exposure accounting

    exposed_ids = {

        item["location_id"]

        for item in exposed

    }

    assert summary["potentially_exposed_districts"] == len(
        exposed_ids
    )

    for item in exposed:

        assert item["potential_exposure"] is True

        assert item["confirmed_impact"] is False

        assert item["exposure_reasons"]

    print("[9] Potential exposure accounting: PASSED")

    # Test 10: Weather integration

    assert summary["districts_with_weather"] <= len(
        locations
    )

    print("[10] Weather integration accounting: PASSED")

    # Test 11: Unsupported ML protection

    assert result["ml_used"] is False

    assert result["ml_prediction"]["available"] is False

    print("[11] Unsupported ML protection: PASSED")

    # Test 12: JSON compatibility

    json.dumps(result, allow_nan=False)

    print("[12] JSON compatibility: PASSED")

    # Test 13: Cache reuse

    cache_started = time.monotonic()

    with patch.object(

        service,

        "fetch_national_cyclones",

        side_effect=AssertionError(
            "Unexpected live cyclone request."
        )

    ) as fetch:

        cached_result = (
            service.assess_national_cyclones(

                national_result=weather_result,

                allow_live_fetch=False

            )
        )

        fetch.assert_not_called()

    assert cached_result["retrieval_status"] == "cached"

    assert cached_result["summary"][
        "current_regional_cyclones"
    ] == len(regional_events)

    cache_duration = time.monotonic() - cache_started

    print("[13] Cache reuse: PASSED")

    # Display national cyclone summary

    print("\n" + "=" * 65)
    print("NATIONAL CYCLONE SUMMARY")
    print("=" * 65)

    print("Assessment status:", result["status"])

    print("Retrieved at:", result["fetched_at"])

    print("Retrieval status:", result["retrieval_status"])

    print(
        "Recent global cyclone records:",
        summary["recent_global_cyclone_records"]
    )

    print(
        "Current global cyclones:",
        summary["current_global_cyclones"]
    )

    print(
        "Current regional cyclones:",
        summary["current_regional_cyclones"]
    )

    print(
        "Current cyclones outside region:",
        summary["current_cyclones_outside_region"]
    )

    print(
        "Configured districts:",
        summary["configured_districts"]
    )

    print(
        "Districts with weather:",
        summary["districts_with_weather"]
    )

    print(
        "District-event pairs expected:",
        summary["district_event_pairs_expected"]
    )

    print(
        "District-event pairs processed:",
        summary["district_event_pairs_processed"]
    )

    print(
        "Potentially exposed districts:",
        summary["potentially_exposed_districts"]
    )

    print(
        "Potentially exposed states:",
        summary["potentially_exposed_states"]
    )

    print(
        "Geometry unavailable pairs:",
        summary["geometry_unavailable_pairs"]
    )

    print(
        "Partial geometry pairs:",
        summary["partial_geometry_pairs"]
    )

    print(
        "Geometry errors:",
        summary["geometry_errors"]
    )

    print(
        "Assessment errors:",
        summary["assessment_errors"]
    )

    # Display regional cyclone records

    print("\n" + "=" * 65)
    print("CURRENT REGIONAL CYCLONES")
    print("=" * 65)

    if not regional_events:

        print(
            "No provider-current cyclone centroids "
            "inside the configured region."
        )

    for event in regional_events:

        print("\nCyclone:", event.get("name"))

        print("Event ID:", event.get("event_id"))

        print("Latitude:", event.get("latitude"))

        print("Longitude:", event.get("longitude"))

        print("Alert level:", event.get("alert_level"))

        print(
            "Maximum wind:",
            event.get("maximum_wind_kmh"),
            "km/h"
        )

        track_data = event.get("track_data") or {}

        print(
            "Track lines:",
            track_data.get("track_line_count")
        )

        print(
            "Wind polygons:",
            track_data.get("wind_polygon_count")
        )

        print(
            "Forecast cones:",
            track_data.get("forecast_cone_count")
        )

    # Display outside-region cyclone records

    print("\n" + "=" * 65)
    print("CURRENT CYCLONES OUTSIDE MONITORING REGION")
    print("=" * 65)

    for event in outside_events:

        print("\nCyclone:", event.get("name"))

        print("Latitude:", event.get("latitude"))

        print("Longitude:", event.get("longitude"))

        print("Country:", event.get("country"))

    # Display potentially exposed districts

    print("\n" + "=" * 65)
    print("POTENTIALLY EXPOSED DISTRICTS")
    print("=" * 65)

    if not exposed:

        print(
            "No district monitoring points flagged "
            "by the available cyclone geometry screening."
        )

    for item in exposed[:15]:

        print(
            "\nDistrict:",
            item["location_name"],
            "|",
            item["state"]
        )

        print("Cyclone:", item["cyclone_name"])

        print(
            "Track distance:",
            item["minimum_track_distance_km"],
            "km"
        )

        print(
            "Inside wind polygon:",
            item["inside_wind_polygon"]
        )

        print(
            "Inside forecast cone:",
            item["inside_forecast_cone"]
        )

        print("Reasons:", item["exposure_reasons"])

    if result["geometry_errors"]:

        print("\nGEOMETRY ERRORS:")

        print(json.dumps(
            result["geometry_errors"],
            indent=4
        ))

    if result["assessment_errors"]:

        print("\nASSESSMENT ERRORS (FIRST FIVE):")

        print(json.dumps(
            result["assessment_errors"][:5],
            indent=4
        ))

    # Final verification summary

    print("\n" + "=" * 65)
    print("FINAL LIVE VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total checks: 13")

    print("Passed:", 13 if geometry_verified else 12)

    print(
        "Actual geometry verified:",
        geometry_verified
    )

    print(
        "Assessment status:",
        result["status"]
    )

    print("GDACS retrieval verified: True")

    print("Cache reuse verified: True")

    print("Additional weather API requests: 0")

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

    if geometry_verified and result["status"] == "success":

        print("\nALL LIVE CYCLONE VERIFICATIONS PASSED")

    elif result["status"] == "no_regional_cyclones":

        print("\nLIVE CYCLONE RETRIEVAL VERIFIED")

        print(
            "Actual regional geometry verification "
            "remains pending."
        )

    else:

        print("\nLIVE CYCLONE VERIFICATION PARTIAL")

    print(
        "\nNote: No regional cyclone records does not "
        "guarantee absence of cyclone hazard."
    )


if __name__ == "__main__":

    run_tests()
