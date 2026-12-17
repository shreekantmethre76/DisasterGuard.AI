
import json

from unittest.mock import Mock, patch

from backend.services.national.national_cyclone_service import (
    NationalCycloneService
)


def create_event(
    event_id=1001,
    latitude=15.0,
    longitude=85.0,
    current=True
):

    return {

        "event_id": event_id,

        "episode_id": 1,

        "name": "SIMULATED-CYCLONE",

        "latitude": latitude,

        "longitude": longitude,

        "is_current": current,

        "alert_level": "Green",

        "maximum_wind_kmh": 100

    }


def create_service():

    cyclone = Mock()

    track = Mock()

    locations = Mock()

    cache = Mock()

    cache.get.return_value = None

    cyclone.calculate_distance.return_value = 80.0

    cyclone.get_recent_cyclones.return_value = [

        create_event()

    ]

    def add_geometry(event):

        event["track_data"] = {

            "track_line_count": 1,

            "wind_polygon_count": 1,

            "forecast_cone_count": 1

        }

        return None

    cyclone.fetch_event_geometry.side_effect = (
        add_geometry
    )

    track.analyze_cyclone.return_value = {

        "status": "completed",

        "summary": {

            "minimum_track_distance_km": 50.0,

            "minimum_wind_polygon_distance_km": 0.0,

            "inside_any_wind_polygon": True,

            "inside_forecast_cone": True,

            "geometry_records_skipped": 0,

            "geometry_records_repaired": 0

        }

    }

    locations.get_locations_by_disaster.return_value = [

        {

            "location_id": "TEST001",

            "location_name": "Test District One",

            "state": "Odisha",

            "latitude": 19.0,

            "longitude": 85.0

        },

        {

            "location_id": "TEST002",

            "location_name": "Test District Two",

            "state": "Andhra Pradesh",

            "latitude": 17.0,

            "longitude": 83.0

        }

    ]

    return NationalCycloneService(

        cyclone_service=cyclone,

        track_service=track,

        location_service=locations,

        cache=cache

    )


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - NATIONAL CYCLONE TEST")

    print("=" * 65)

    service = create_service()

    # Test 1: Regional filtering

    assert service.is_regional_cyclone(
        create_event()
    )

    print("\n[1] Regional cyclone filtering: PASSED")

    # Test 2: Outside-region filtering

    assert not service.is_regional_cyclone(

        create_event(
            latitude=-21.4,
            longitude=67.92
        )

    )

    print("[2] Outside-region filtering: PASSED")

    # Test 3: Current cyclone selection

    service.cyclone_service.get_recent_cyclones.return_value = [

        create_event(1001),

        create_event(1002, current=False),

        create_event(1003, -21.4, 67.92)

    ]

    data = service.fetch_national_cyclones()

    assert data["recent_global_records"] == 3

    assert data["current_global_cyclones"] == 2

    assert len(data["regional_cyclones"]) == 1

    assert len(data["outside_region_cyclones"]) == 1

    print("[3] Current cyclone selection: PASSED")

    # Test 4: Geometry retrieved once per event

    service.cyclone_service.fetch_event_geometry.assert_called_once()

    print("[4] Single geometry retrieval: PASSED")

    # Test 5: District analysis

    location = (
        service.location_service
        .get_locations_by_disaster("cyclone")[0]
    )

    event = data["regional_cyclones"][0]

    result = service.analyze_district(

        event,

        location,

        {}

    )

    assert result["location_id"] == "TEST001"

    assert result["centroid_distance_km"] == 80.0

    print("[5] District geometry analysis: PASSED")

    # Test 6: Exposure detection

    assert result["potential_exposure"] is True

    assert result["confirmed_impact"] is False

    assert len(result["exposure_reasons"]) == 3

    print("[6] Potential exposure detection: PASSED")

    # Test 7: Existing service compatibility

    arguments = (
        service.track_service
        .analyze_cyclone.call_args.args
    )

    assert arguments[0]["centroid_distance_km"] == 80.0

    print("[7] Track service compatibility: PASSED")

    # Test 8: Weather integration

    weather_lookup = {

        "TEST001": {

            "summary": {

                "maximum_daily_rainfall_mm": 90.0,

                "maximum_wind_gusts_kmh": 75.0

            }

        }

    }

    result = service.analyze_district(

        event,

        location,

        weather_lookup

    )

    assert result["weather_available"] is True

    assert (
        result["weather_summary"]
        ["maximum_daily_rainfall_mm"] == 90.0
    )

    print("[8] District weather integration: PASSED")

    # Test 9: Full national assessment

    service = create_service()

    result = service.assess_national_cyclones(

        allow_live_fetch=True

    )

    assert result["status"] == "success"

    assert result["summary"][
        "current_regional_cyclones"
    ] == 1

    assert result["summary"][
        "potentially_exposed_districts"
    ] == 2

    service.cyclone_service.get_recent_cyclones.assert_called_once()

    service.cyclone_service.fetch_event_geometry.assert_called_once()

    assert service.track_service.analyze_cyclone.call_count == 2

    print("[9] Full national assessment: PASSED")

    # Test 10: JSON compatibility

    json.dumps(result, allow_nan=False)

    print("[10] JSON compatibility: PASSED")

    # Test 11: No regional cyclones

    service = create_service()

    service.cyclone_service.get_recent_cyclones.return_value = [

        create_event(
            latitude=-21.4,
            longitude=67.92
        )

    ]

    result = service.assess_national_cyclones(

        allow_live_fetch=True

    )

    assert result["status"] == "no_regional_cyclones"

    assert result["summary"][
        "current_regional_cyclones"
    ] == 0

    service.cyclone_service.fetch_event_geometry.assert_not_called()

    print("[11] No regional cyclone handling: PASSED")

    # Test 12: Missing geometry

    service = create_service()

    service.cyclone_service.fetch_event_geometry.side_effect = None

    service.cyclone_service.fetch_event_geometry.return_value = {

        "event_id": 1001,

        "error": "Geometry unavailable"

    }

    service.track_service.analyze_cyclone.return_value = {

        "status": "geometry_unavailable"

    }

    result = service.assess_national_cyclones(

        allow_live_fetch=True

    )

    assert result["status"] == "partial"

    assert result["summary"][
        "geometry_unavailable_pairs"
    ] == 2

    print("[12] Missing geometry handling: PASSED")

    # Test 13: Provider failure

    service = create_service()

    service.cyclone_service.get_recent_cyclones.side_effect = (

        RuntimeError("Simulated GDACS failure")

    )

    result = service.assess_national_cyclones(

        allow_live_fetch=True

    )

    assert result["status"] == "unavailable"

    assert result["summary"] is None

    print("[13] Provider failure handling: PASSED")

    # Test 14: Cache-only protection

    service = create_service()

    result = service.assess_national_cyclones(

        allow_live_fetch=False

    )

    assert result["status"] == "unavailable"

    service.cyclone_service.get_recent_cyclones.assert_not_called()

    print("[14] Cache-only protection: PASSED")

    # Test 15: Cache reuse

    service = create_service()

    data = service.fetch_national_cyclones()

    service.cache.get.return_value = {

        "data": data

    }

    with patch.object(

        service,

        "fetch_national_cyclones"

    ) as fetch:

        result = service.assess_national_cyclones(

            allow_live_fetch=False

        )

        fetch.assert_not_called()

    assert result["retrieval_status"] == "cached"

    assert result["status"] == "success"

    print("[15] Cache reuse: PASSED")

    # Test 16: Unsupported ML protection

    assert result["ml_used"] is False

    assert result["ml_prediction"]["available"] is False

    print("[16] Unsupported ML protection: PASSED")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 16")

    print("Passed: 16")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL NATIONAL CYCLONE TESTS PASSED")


if __name__ == "__main__":

    run_tests()
