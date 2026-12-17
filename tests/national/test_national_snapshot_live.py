
# Configure native thread settings first.

import backend.rag

import json
import argparse

from unittest.mock import patch

from backend.services.model_loader import (
    model_loader
)

from backend.services.national.national_refresh_service import (
    national_refresh_service
)

from backend.services.national.api_budget import (
    national_api_budget
)


def run_test(allow_live_fetch=False):

    print("=" * 65)
    print("DISASTERGUARD AI - NATIONAL SNAPSHOT TEST")
    print("=" * 65)

    print(
        "\nMode:",
        "LIVE" if allow_live_fetch else "CACHE ONLY"
    )

    model_loader.load_all_models()

    print(
        "\nModels loaded:",
        len(model_loader.models)
    )

    # Check configured monitoring points.

    points = (
        national_refresh_service
        .get_monitoring_points()
    )

    print(
        "\nConfigured monitoring points:",
        points["configured_monitoring_points"]
    )

    print(
        "States and union territories:",
        points["configured_states_and_territories"]
    )

    # Check weather API budget before refresh.

    budget_before = (
        national_api_budget.get_usage()
    )

    print(
        "\nWeather budget before refresh:",
        budget_before["locations_used"]
    )

    # Generate combined national assessment.

    result = national_refresh_service.refresh(

        allow_live_fetch=allow_live_fetch,

        force=True

    )

    print("\n" + "=" * 65)
    print("NATIONAL REFRESH RESULT")
    print("=" * 65)

    print(
        "Refresh status:",
        result["status"]
    )

    print(
        "Refresh performed:",
        result.get("refresh_performed")
    )

    print(
        "Retrieval status:",
        result.get("retrieval_status")
    )

    print(
        "Execution time:",
        result.get("execution_time_seconds"),
        "seconds"
    )

    snapshot = (
        result.get("snapshot") or {}
    )

    print(
        "\nSnapshot available:",
        snapshot.get("snapshot_available")
    )

    print(
        "Snapshot status:",
        snapshot.get("snapshot_status")
    )

    print(
        "Cached at:",
        snapshot.get("cached_at")
    )

    assessment = snapshot.get("assessment")

    if assessment:

        print("\n" + "=" * 65)
        print("NATIONAL DISASTER SUMMARY")
        print("=" * 65)

        print(

            json.dumps(

                assessment.get("summary", {}),

                indent=4,

                allow_nan=False

            )

        )

        print("\nIndividual service status:")

        print(

            json.dumps(

                assessment.get("service_status", {}),

                indent=4

            )

        )

        print(
            "\nMap points:",
            assessment.get("map_point_count")
        )

        # Verify JSON compatibility.

        json.dumps(
            assessment,
            allow_nan=False
        )

        print("\nJSON compatibility: PASSED")

    else:

        print(
            "\nNo usable national assessment "
            "is currently available."
        )

        print(
            "Reason:",
            result.get("error")
        )

    # Verify saved snapshot.

    saved_snapshot = (
        national_refresh_service.get_snapshot(
            allow_stale=True
        )
    )

    assert (

        saved_snapshot["snapshot_available"]

        == snapshot.get(
            "snapshot_available", False
        )

    )

    print(
        "\nSnapshot storage verification: PASSED"
    )

    # Check API usage after refresh.

    budget_after = (
        national_api_budget.get_usage()
    )

    additional_usage = (

        budget_after["locations_used"]

        - budget_before["locations_used"]

    )

    if not allow_live_fetch:

        assert additional_usage == 0

        print(
            "Cache-only API protection: PASSED"
        )

    print("\n" + "=" * 65)
    print("FINAL TEST SUMMARY")
    print("=" * 65)

    print(
        "Configured monitoring points:",
        points["configured_monitoring_points"]
    )

    print(
        "States and union territories:",
        points["configured_states_and_territories"]
    )

    print(
        "Refresh status:",
        result["status"]
    )

    print(
        "Snapshot available:",
        saved_snapshot["snapshot_available"]
    )

    print(
        "Additional weather budget usage:",
        additional_usage
    )

    print(
        "Remaining weather budget:",
        budget_after["remaining_locations"]
    )

    print(
        "\nNATIONAL SNAPSHOT VERIFICATION COMPLETED"
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--live",
        action="store_true"
    )

    args = parser.parse_args()

    if args.live:

        run_test(
            allow_live_fetch=True
        )

    else:

        with patch(

            "requests.sessions.Session.request",

            side_effect=AssertionError(
                "Unexpected external API request."
            )

        ):

            run_test(
                allow_live_fetch=False
            )
