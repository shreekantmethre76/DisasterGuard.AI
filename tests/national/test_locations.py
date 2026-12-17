
import json

from backend.services.national.location_service import (
    national_location_service
)


def run_tests():

    print("=" * 60)

    print("DISASTERGUARD AI - NATIONAL LOCATION TEST")

    print("=" * 60)

    service = national_location_service

    # Test 1: Load monitoring locations

    locations = service.get_all_locations()

    assert len(locations) == 50

    print("\n[1] Dataset loading: PASSED")

    # Test 2: Unique location IDs

    ids = [

        location["location_id"]

        for location in locations

    ]

    assert len(ids) == len(set(ids))

    print("[2] Unique location IDs: PASSED")

    # Test 3: Flood monitoring

    flood_locations = service.get_locations_by_disaster(
        "flood"
    )

    assert len(flood_locations) > 0

    assert all(

        location["monitor_flood"] == 1

        for location in flood_locations

    )

    print("[3] Flood monitoring locations: PASSED")

    # Test 4: Landslide monitoring

    landslide_locations = service.get_locations_by_disaster(
        "landslide"
    )

    assert len(landslide_locations) > 0

    assert all(

        location["monitor_landslide"] == 1

        for location in landslide_locations

    )

    print("[4] Landslide monitoring locations: PASSED")

    # Test 5: Cyclone monitoring

    cyclone_locations = service.get_locations_by_disaster(
        "cyclone"
    )

    assert len(cyclone_locations) > 0

    assert all(

        location["monitor_cyclone"] == 1

        for location in cyclone_locations

    )

    print("[5] Cyclone monitoring locations: PASSED")

    # Test 6: Region filtering

    south_locations = service.get_locations_by_region(
        "South"
    )

    assert len(south_locations) == 10

    print("[6] Region filtering: PASSED")

    # Test 7: Individual location lookup

    location = service.get_location("IND048")

    assert location["location_name"] == "Mangaluru"

    print("[7] Location lookup: PASSED")

    # Test 8: Invalid disaster protection

    try:

        service.get_locations_by_disaster("invalid")

    except ValueError:

        print("[8] Invalid disaster protection: PASSED")

    else:

        raise AssertionError(
            "Invalid disaster was accepted."
        )

    # Test 9: Coordinate validation

    assert all(

        6 <= location["latitude"] <= 38

        and 68 <= location["longitude"] <= 98

        for location in locations

    )

    print("[9] Coordinate validation: PASSED")

    # Test 10: Monitoring summary

    summary = service.get_monitoring_summary()

    assert summary["total_monitoring_locations"] == 50

    assert summary["total_regions"] == 6

    assert summary["nationwide_complete_coverage"] is False

    print("[10] Monitoring summary: PASSED")

    print("\nNATIONAL MONITORING SUMMARY:")

    print(json.dumps(summary, indent=4))

    print("\n" + "=" * 60)

    print("TEST SUMMARY")

    print("=" * 60)

    print("Total tests: 10")

    print("Passed: 10")

    print("Failed: 0")

    print("\nALL NATIONAL LOCATION TESTS PASSED")


if __name__ == "__main__":

    run_tests()
