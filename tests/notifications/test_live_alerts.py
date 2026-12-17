
import json
import time
import traceback

from backend.services.model_loader import model_loader

from backend.services.disaster_assessment_service import (
    disaster_assessment_service
)

from backend.notifications.alert_rules import alert_rules


TEST_LOCATIONS = [

    {
        "disaster_type": "flood",
        "location_name": "Srirangapatna",
        "latitude": 12.4213,
        "longitude": 76.6931
    },

    {
        "disaster_type": "earthquake",
        "location_name": "Dehradun",
        "latitude": 30.3165,
        "longitude": 78.0322
    },

    {
        "disaster_type": "cyclone",
        "location_name": "Kanyakumari",
        "latitude": 8.0883,
        "longitude": 77.5385
    },

    {
        "disaster_type": "landslide",
        "location_name": "Ooty",
        "latitude": 11.4102,
        "longitude": 76.6950
    }

]


def check_disaster(test_case):

    start_time = time.time()

    disaster_type = test_case["disaster_type"]

    location_name = test_case["location_name"]

    print("\n" + "=" * 60)

    print(f"DISASTER: {disaster_type.upper()}")

    print(f"LOCATION: {location_name}")

    print("=" * 60)

    try:

        # Step 1: Get actual disaster assessment

        print("\nFetching disaster assessment...")

        result = disaster_assessment_service.assess_disaster(

            disaster_type=disaster_type,

            latitude=test_case["latitude"],

            longitude=test_case["longitude"],

            location_name=location_name,

            forecast_days=7

        )

        assert result["status"] == "success"

        assert result["disaster_type"] == disaster_type

        print("Assessment request: SUCCESS")

        print(
            "Assessment type:",
            result.get("assessment_type")
        )

        print(
            "ML used:",
            result.get("ml_used")
        )

        # Step 2: Display assessment summary

        print("\nAssessment Summary:")

        print(json.dumps(

            result.get("summary", {}),

            indent=4,

            default=str

        ))

        assessment = result["assessment"]

        coverage_warnings = []

        # Step 3: Check forecast coverage

        if disaster_type in {"flood", "landslide"}:

            predictions = assessment.get(
                "daily_predictions", []
            )

            print(
                "\nForecast days requested:",
                7
            )

            print(
                "Forecast days analyzed:",
                len(predictions)
            )

            if len(predictions) < 7:

                coverage_warnings.append(
                    "Incomplete forecast coverage."
                )

            if not predictions:

                raise ValueError(
                    "No forecast predictions available."
                )

        # Step 4: Verify earthquake response fields

        if disaster_type == "earthquake":

            events = assessment.get("earthquakes", [])

            print(
                "\nRecorded earthquake events:",
                len(events)
            )

            if events:

                print("\nSample earthquake record:")

                print(json.dumps(

                    events[0],

                    indent=4,

                    default=str

                ))

                required_fields = {
                    "event_id",
                    "magnitude",
                    "event_time"
                }

                for event in events:

                    missing = required_fields - set(event)

                    if missing:

                        raise ValueError(
                            f"Missing earthquake fields: "
                            f"{missing}"
                        )

            if assessment.get("summary", {}).get(
                "event_limit_reached"
            ):

                coverage_warnings.append(
                    "Earthquake event limit reached."
                )

        
        # Step 5: Verify cyclone response fields

        if disaster_type == "cyclone":

            summary = assessment.get("summary", {})

            records = assessment.get("track_analysis", [])

            print(
                "\nGDACS available:",
                summary.get("gdacs_available")
            )

            print(
                "Geometry retrieved:",
                summary.get("geometry_complete")
            )

            print(
                "Nearest cyclone:",
                summary.get("nearest_cyclone")
            )

            print(
                "Cyclone records analyzed:",
                len(records)
            )

            if summary.get("gdacs_available") is not True:

                coverage_warnings.append(
                    "GDACS provider unavailable."
                )

            elif summary.get("geometry_complete") is False:

                coverage_warnings.append(
                    "Cyclone geometry retrieval incomplete."
                )

            count = summary.get(
                "current_cyclones_within_radius"
            )

            if isinstance(count, (int, float)) and count > 0:

                if len(records) < count:

                    coverage_warnings.append(
                        "Some cyclone records are missing."
                    )

            for cyclone in records:

                event_id = cyclone.get("event_id")

                name = cyclone.get("name")

                distance = cyclone.get(
                    "centroid_distance_km"
                )

                status = cyclone.get("status")

                skipped = cyclone.get(
                    "summary", {}
                ).get("geometry_records_skipped", 0)

                print("\nCyclone:", name)

                print("Event ID:", event_id)

                print("Centroid distance:", distance)

                print("Analysis status:", status)

                print("Geometry records skipped:", skipped)

                if not event_id:

                    coverage_warnings.append(
                        f"{name}: Missing stable event ID."
                    )

                if not alert_rules.valid_number(distance):

                    coverage_warnings.append(
                        f"{name}: Invalid centroid distance."
                    )

                if status == "partial_analysis" or skipped > 0:

                    coverage_warnings.append(
                        f"{name}: Incomplete geometry analysis."
                    )



        # Step 6: Generate notification candidates

        print("\nEvaluating notification rules...")

        alerts = alert_rules.evaluate(result)

        print(
            "Notification candidates:",
            len(alerts)
        )

        # Step 7: Validate generated notifications

        required_fields = {

            "disaster_type",

            "alert_key",

            "subject",

            "message",

            "location",

            "details",

            "experimental"

        }

        for index, alert in enumerate(alerts, start=1):

            missing_fields = (
                required_fields - set(alert)
            )

            assert not missing_fields, (
                f"Missing alert fields: {missing_fields}"
            )

            assert alert["experimental"] is True

            assert alert["disaster_type"] == disaster_type

            print(f"\nNotification Candidate {index}")

            print("-" * 45)

            print("Alert key:", alert["alert_key"])

            print("Subject:", alert["subject"])

            print("\nMessage:")

            print(alert["message"])

        # Step 8: Verify stable alert keys

        repeated_alerts = alert_rules.evaluate(result)

        original_keys = sorted(

            alert["alert_key"]

            for alert in alerts

        )

        repeated_keys = sorted(

            alert["alert_key"]

            for alert in repeated_alerts

        )

        assert original_keys == repeated_keys

        print("\nStable alert keys: PASSED")

        if coverage_warnings:

            print("\nCoverage Warnings:")

            for warning in coverage_warnings:

                print("-", warning)

        if not alerts:

            print(
                "\nNo notification conditions matched "
                "the available data."
            )

            print(
                "This does not establish that "
                "the location is safe."
            )

        execution_time = round(
            time.time() - start_time,
            2
        )

        status = (
            "PARTIAL"
            if coverage_warnings
            else "PASSED"
        )

        print(
            f"\nExecution time: {execution_time} seconds"
        )

        print(f"TEST STATUS: {status}")

        return {

            "disaster": disaster_type,

            "location": location_name,

            "status": status,

            "alerts_generated": len(alerts),

            "coverage_warnings": coverage_warnings,

            "execution_time": execution_time

        }

    except Exception as error:

        print("\nTEST FAILED")

        print("Error:", str(error))

        traceback.print_exc()

        return {

            "disaster": disaster_type,

            "location": location_name,

            "status": "FAILED",

            "error": str(error),

            "alerts_generated": 0

        }


def run_tests():

    print("=" * 60)

    print("DISASTERGUARD AI - LIVE NOTIFICATION TEST")

    print("=" * 60)

    print("\nLoading ML models...")

    model_loader.load_all_models()

    print("ML models loaded successfully.")

    results = []

    for test_case in TEST_LOCATIONS:

        result = check_disaster(test_case)

        results.append(result)

    passed = sum(

        result["status"] == "PASSED"

        for result in results

    )

    partial = sum(

        result["status"] == "PARTIAL"

        for result in results

    )

    failed = sum(

        result["status"] == "FAILED"

        for result in results

    )

    total_alerts = sum(

        result["alerts_generated"]

        for result in results

    )

    print("\n" + "=" * 60)

    print("FINAL TEST SUMMARY")

    print("=" * 60)

    for result in results:

        print(

            f'{result["disaster"].upper():12} | '

            f'{result["location"]:16} | '

            f'{result["status"]:8} | '

            f'Alerts: {result["alerts_generated"]}'

        )

    print("\nTotal tests:", len(results))

    print("Passed:", passed)

    print("Partial:", partial)

    print("Failed:", failed)

    print("Total notification candidates:", total_alerts)

    print("\nReal emails sent: 0")

    print("Real SMS sent: 0")

    if failed == 0 and partial == 0:

        print("\nALL LIVE INTEGRATION TESTS PASSED")

    elif failed == 0:

        print("\nINTEGRATION COMPLETED WITH COVERAGE WARNINGS")

    else:

        print("\nSOME INTEGRATION TESTS FAILED")

    return failed == 0 and partial == 0


if __name__ == "__main__":

    success = run_tests()

    raise SystemExit(0 if success else 1)
