
import json

from backend.services.national.location_service import (

    NationalLocationService,

    national_location_service,

    district_location_service

)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - EXPANDED LOCATION TEST")
    print("=" * 65)

    service = district_location_service

    # Test 1: Existing testing mode

    testing_locations = (
        national_location_service.get_all_locations()
    )

    assert len(testing_locations) == 50

    print("\n[1] Existing testing mode: PASSED")

    # Test 2: District monitoring mode

    district_locations = service.get_all_locations()

    assert len(district_locations) == 786

    print("[2] District monitoring mode: PASSED")

    # Test 3: State and UT coverage

    states = service.get_states()

    assert len(states) == 36

    print("[3] State and UT coverage: PASSED")

    # Test 4: Karnataka filtering

    karnataka = service.get_locations_by_state(
        "Karnataka"
    )

    assert len(karnataka) == 31

    print("[4] Karnataka filtering: PASSED")

    # Test 5: Kerala filtering

    kerala = service.get_locations_by_state(
        "Kerala"
    )

    assert len(kerala) == 14

    print("[5] Kerala filtering: PASSED")

    # Test 6: District search

    search = service.search_locations("Udupi")

    assert any(

        item["location_name"].lower() == "udupi"

        for item in search

    )

    print("[6] District search: PASSED")

    # Test 7: Disaster filtering

    for disaster in [

        "flood",
        "landslide",
        "cyclone",
        "earthquake"

    ]:

        locations = (
            service.get_locations_by_disaster(disaster)
        )

        assert len(locations) == 786

    print("[7] Disaster filtering: PASSED")

    # Test 8: Individual location lookup

    sample = district_locations[0]

    retrieved = service.get_location(

        sample["location_id"]

    )

    assert (

        retrieved["location_name"]

        == sample["location_name"]

    )

    print("[8] District lookup: PASSED")

    # Test 9: Explicit mode selection

    assert len(

        service.get_all_locations(
            mode="testing"
        )

    ) == 50

    assert len(

        service.get_all_locations(
            mode="district"
        )

    ) == 786

    print("[9] Mode selection: PASSED")

    # Test 10: Missing LGD code handling

    missing_codes = [

        location

        for location in district_locations

        if location["district_lgd_code"] is None

    ]

    assert len(missing_codes) == 2

    print("[10] Missing LGD handling: PASSED")

    # Test 11: Invalid mode protection

    try:

        NationalLocationService(
            mode="invalid"
        )

    except ValueError:

        print("[11] Invalid mode protection: PASSED")

    else:

        raise AssertionError(
            "Invalid mode accepted."
        )

    # Test 12: JSON compatibility

    json.dumps(

        district_locations,

        allow_nan=False

    )

    print("[12] JSON compatibility: PASSED")

    # Test 13: National summary

    summary = service.get_monitoring_summary()

    assert summary[
        "total_monitoring_locations"
    ] == 786

    assert summary[
        "states_and_territories"
    ] == 36

    assert summary[
        "nationwide_complete_coverage"
    ] is False

    print("[13] National summary: PASSED")

    # Test 14: Cache isolation

    copy = service.load_locations()

    copy.loc[0, "location_name"] = "Modified"

    original = service.load_locations()

    assert original.loc[
        0, "location_name"
    ] != "Modified"

    print("[14] Cache isolation: PASSED")

    print("\nNATIONAL MONITORING SUMMARY:")

    print(json.dumps(summary, indent=4))

    print("\nKARNATAKA DISTRICTS:")

    for location in karnataka:

        print(

            location["location_name"],

            "|",

            location["latitude"],

            "|",

            location["longitude"]

        )

    print("\n" + "=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print("Total tests: 14")
    print("Passed: 14")
    print("Failed: 0")

    print("\nALL EXPANDED LOCATION TESTS PASSED")

    print("External API requests: 0")


if __name__ == "__main__":

    run_tests()
