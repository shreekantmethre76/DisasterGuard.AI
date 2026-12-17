
from datetime import datetime, timezone, timedelta

from backend.notifications.alert_rules import alert_rules


LOCATION = {

    "name": "Test Location",

    "latitude": 12.9716,

    "longitude": 77.5946

}


def create_result(disaster_type, assessment):

    return {

        "status": "success",

        "disaster_type": disaster_type,

        "location": LOCATION,

        "assessment": assessment

    }


def run_tests():

    print("=" * 55)
    print("DISASTERGUARD AI - ALERT RULES TEST")
    print("=" * 55)

    # TEST 1: Flood notification

    flood = create_result("flood", {

        "daily_predictions": [

            {

                "date": "2026-12-15",

                "predicted_class": 1,

                "rainfall_mm": 150.0,

                "river_discharge_m3s": 800.0

            }

        ]

    })

    alerts = alert_rules.evaluate(flood)

    assert len(alerts) == 1

    assert alerts[0]["disaster_type"] == "flood"

    print("\n[1] Flood notification: PASSED")

    # TEST 2: No flood condition

    flood["assessment"]["daily_predictions"][0][
        "predicted_class"
    ] = 0

    assert len(alert_rules.evaluate(flood)) == 0

    print("[2] No flood notification: PASSED")

    # TEST 3: Landslide notification

    landslide = create_result("landslide", {

        "daily_predictions": [

            {

                "assessment_date": "2026-12-15",

                "predicted_class": 1,

                "rainfall_3d_mm": 120.0,

                "rainfall_7d_mm": 250.0,

                "rainfall_15d_mm": 400.0

            }

        ]

    })

    alerts = alert_rules.evaluate(landslide)

    assert len(alerts) == 1

    assert alerts[0]["disaster_type"] == "landslide"

    print("[3] Landslide notification: PASSED")

    # TEST 4: No landslide condition

    landslide["assessment"]["daily_predictions"][0][
        "predicted_class"
    ] = 0

    assert len(alert_rules.evaluate(landslide)) == 0

    print("[4] No landslide notification: PASSED")

    # TEST 5: Recent recorded earthquake

    earthquake = create_result("earthquake", {

        "earthquakes": [

            {

                "event_id": "test-earthquake-001",

                "magnitude": 5.2,

                "distance_km": 80.0,

                "place": "Simulated earthquake location",

                "event_time": datetime.now(
                    timezone.utc
                ).isoformat()

            }

        ]

    })

    alerts = alert_rules.evaluate(earthquake)

    assert len(alerts) == 1

    assert alerts[0]["disaster_type"] == "earthquake"

    print("[5] Earthquake notification: PASSED")

    # TEST 6: Distant earthquake

    earthquake["assessment"]["earthquakes"][0][
        "distance_km"
    ] = 500

    assert len(alert_rules.evaluate(earthquake)) == 0

    print("[6] Distant earthquake protection: PASSED")

    # TEST 7: Old earthquake

    earthquake["assessment"]["earthquakes"][0][
        "distance_km"
    ] = 80

    earthquake["assessment"]["earthquakes"][0][
        "event_time"
    ] = (

        datetime.now(timezone.utc)
        - timedelta(days=3)

    ).isoformat()

    assert len(alert_rules.evaluate(earthquake)) == 0

    print("[7] Old earthquake protection: PASSED")

   
    # TEST 8: Nearby cyclone

    cyclone = create_result("cyclone", {

        "summary": {

            "gdacs_available": True,

            "geometry_complete": True,

            "current_cyclones_within_radius": 1,

            "nearest_centroid_distance_km": 250.0,

            "nearest_cyclone": "Simulated Cyclone"

        },

        "track_analysis": [

            {

                "event_id": 1001355,

                "name": "Simulated Cyclone",

                "centroid_distance_km": 250.0,

                "status": "partial_analysis",

                "summary": {

                    "minimum_track_distance_km": 180.0,

                    "minimum_wind_polygon_distance_km": 100.0,

                    "geometry_records_skipped": 2

                }

            }

        ]

    })

    alerts = alert_rules.evaluate(cyclone)

    assert len(alerts) == 1

    assert alerts[0]["disaster_type"] == "cyclone"

    assert alerts[0]["details"]["event_id"] == "1001355"

    assert "incomplete" in alerts[0]["message"]

    print("[8] Cyclone notification: PASSED")

    # TEST 9: Distant cyclone

    cyclone["assessment"]["track_analysis"][0][
        "centroid_distance_km"
    ] = 1500

    assert len(alert_rules.evaluate(cyclone)) == 0

    print("[9] Distant cyclone protection: PASSED")

    # TEST 10: Cyclone provider unavailable

    cyclone["assessment"]["track_analysis"][0][
        "centroid_distance_km"
    ] = 250

    cyclone["assessment"]["summary"][
        "gdacs_available"
    ] = False

    assert len(alert_rules.evaluate(cyclone)) == 0

    print("[10] Provider failure protection: PASSED")

    # TEST 11: Stable duplicate prevention key

    cyclone["assessment"]["summary"][
        "gdacs_available"
    ] = True

    first = alert_rules.evaluate(cyclone)

    second = alert_rules.evaluate(cyclone)

    assert first[0]["alert_key"] == second[0]["alert_key"]

    print("[11] Stable alert key: PASSED")



    # TEST 12: Failed assessment protection

    failed = {

        "status": "failed",

        "disaster_type": "flood"

    }

    try:

        alert_rules.evaluate(failed)

    except ValueError:

        print("[12] Failed assessment protection: PASSED")

    else:

        raise AssertionError(
            "Failed assessment was accepted."
        )

    print("\n" + "=" * 55)
    print("TEST SUMMARY")
    print("=" * 55)

    print("Total tests: 12")
    print("Passed: 12")
    print("Failed: 0")

    print("\nALL ALERT RULES TESTS PASSED")

    print("No real notifications were sent.")


if __name__ == "__main__":

    run_tests()
