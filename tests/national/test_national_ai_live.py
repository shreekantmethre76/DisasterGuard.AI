
# Configure native thread settings first.

import backend.rag

import json
import time

from backend.services.model_loader import (
    model_loader
)

from backend.services.national.national_refresh_service import (
    national_refresh_service
)

from backend.services.national.national_ai_service import (
    national_ai_service
)

from backend.services.national.api_budget import (
    national_api_budget
)


def run_test():

    print("=" * 65)

    print(
        "DISASTERGUARD AI - LIVE NATIONAL AI TEST"
    )

    print("=" * 65)

    started = time.monotonic()

    # Step 1: Load trained models.

    model_loader.load_all_models()

    print(
        "\nModels loaded:",
        len(model_loader.models)
    )

    # Step 2: Check existing API budget.

    budget_before = (
        national_api_budget.get_usage()
    )

    print(
        "\nWeather budget before:",
        budget_before["locations_used"]
    )

    # Step 3: Retrieve existing national snapshot.

    snapshot = (
        national_refresh_service.get_snapshot(
            allow_stale=True
        )
    )

    print(
        "\nSnapshot available:",
        snapshot["snapshot_available"]
    )

    print(
        "Snapshot status:",
        snapshot["snapshot_status"]
    )

    # Step 4: Refresh only when required.
    # Existing provider caches will be reused.

    if (

        not snapshot["snapshot_available"]

        or snapshot["is_stale"]

    ):

        print(
            "\nRefreshing national assessment..."
        )

        refresh_result = (
            national_refresh_service.refresh(

                allow_live_fetch=True,

                force=True

            )
        )

        print(

            "Refresh status:",

            refresh_result["status"]

        )

        if refresh_result["status"] not in (
            "success",
            "partial"
        ):

            raise RuntimeError(
                "Unable to refresh national assessment."
            )

        snapshot = (
            national_refresh_service.get_snapshot(
                allow_stale=False
            )
        )

    if not snapshot["snapshot_available"]:

        raise RuntimeError(
            "No fresh national snapshot available."
        )

    assessment = snapshot["assessment"]

    print("\n" + "=" * 65)

    print("ACTUAL NATIONAL ASSESSMENT")

    print("=" * 65)

    print(

        json.dumps(

            assessment["summary"],

            indent=4,

            allow_nan=False

        )

    )

    print("\nService status:")

    print(

        json.dumps(

            assessment["service_status"],

            indent=4

        )

    )

    # Step 5: Prepare Gemini context.

    context = (
        national_ai_service.prepare_context(
            snapshot
        )
    )

    context_json = json.dumps(
        context,
        allow_nan=False
    )

    print("\n" + "=" * 65)

    print("GEMINI CONTEXT VERIFICATION")

    print("=" * 65)

    print(

        "Context size:",

        len(context_json),

        "characters"

    )

    print(

        "Included map points:",

        context["included_map_points"]

    )

    print(

        "Total map points:",

        context["total_map_points"]

    )

    print(

        "Flood locations:",

        len(context["flood_locations"])

    )

    print(

        "Landslide locations:",

        len(context["landslide_locations"])

    )

    print(

        "Recent earthquake records:",

        len(context["recent_earthquakes"])

    )

    print(

        "Strong wind locations:",

        len(context["strong_wind_locations"])

    )

    # Step 6: Generate real Gemini summary.

    print("\nGenerating Gemini national summary...")

    ai_started = time.monotonic()

    result = (
        national_ai_service.generate_summary(
            force=True
        )
    )

    ai_execution_time = round(

        time.monotonic() - ai_started,

        2

    )

    print("\n" + "=" * 65)

    print("GEMINI NATIONAL DISASTER SUMMARY")

    print("=" * 65)

    print(
        "\nStatus:",
        result["status"]
    )

    if result["status"] != "success":

        print(
            "Message:",
            result.get("message")
        )

        raise RuntimeError(
            "Gemini summary generation failed."
        )

    print(
        "Model:",
        result["model"]
    )

    print(
        "Execution time:",
        ai_execution_time,
        "seconds"
    )

    print("\n" + result["answer"])

    # Step 7: Verify generated response structure.

    assert result["answer"].strip()

    assert result["assessment_status"] == (
        assessment["status"]
    )

    assert result["summary"] == (
        assessment["summary"]
    )

    assert result["snapshot_cached_at"] == (
        snapshot["cached_at"]
    )

    assert result[
        "ai_factual_accuracy_validated"
    ] is False

    json.dumps(
        result,
        allow_nan=False
    )

    print("\nResponse structure: PASSED")

    print("JSON compatibility: PASSED")

    print("Assessment linkage: PASSED")

    # Step 8: Verify cached Gemini response.

    cached_started = time.monotonic()

    cached_result = (
        national_ai_service.generate_summary(
            force=False
        )
    )

    cached_execution_time = round(

        time.monotonic() - cached_started,

        3

    )

    assert cached_result["status"] == "success"

    assert cached_result[
        "retrieval_status"
    ] == "cached"

    assert cached_result["answer"] == (
        result["answer"]
    )

    print("\nAI summary cache reuse: PASSED")

    print(

        "Cached response time:",

        cached_execution_time,

        "seconds"

    )

    # Step 9: Check weather API usage.

    budget_after = (
        national_api_budget.get_usage()
    )

    additional_usage = (

        budget_after["locations_used"]

        - budget_before["locations_used"]

    )

    print("\n" + "=" * 65)

    print("FINAL TEST SUMMARY")

    print("=" * 65)

    print(
        "Models loaded:",
        len(model_loader.models)
    )

    print(
        "National assessment:",
        assessment["status"]
    )

    print(

        "Configured monitoring points:",

        assessment["summary"].get(
            "configured_districts"
        )

    )

    print(

        "Weather coverage:",

        assessment["summary"].get(
            "weather_coverage_percentage"
        ),

        "%"

    )

    print(
        "Gemini model:",
        result["model"]
    )

    print("Gemini generation: PASSED")

    print("AI cache reuse: PASSED")

    print("JSON compatibility: PASSED")

    print("Assessment linkage: PASSED")

    print(

        "Additional weather budget usage:",

        additional_usage

    )

    print(

        "Remaining weather budget:",

        budget_after["remaining_locations"]

    )

    print(

        "AI generation time:",

        ai_execution_time,

        "seconds"

    )

    print(

        "Total execution time:",

        round(time.monotonic() - started, 2),

        "seconds"

    )

    print(

        "AI factual accuracy: "

        "Requires manual verification"

    )

    print(

        "\nLIVE NATIONAL AI INTEGRATION TEST PASSED"

    )


if __name__ == "__main__":

    run_test()
