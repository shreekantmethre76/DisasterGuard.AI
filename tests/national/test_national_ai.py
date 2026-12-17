
import backend.rag

import json

from unittest.mock import Mock, patch

from backend.services.national.national_ai_service import (
    NationalAIService
)


def create_snapshot():

    return {

        "snapshot_available": True,

        "is_stale": False,

        "cached_at":
            "2026-12-17T03:07:23+05:30",

        "assessment": {

            "status": "partial",

            "country": "India",

            "forecast_days": 7,

            "summary": {

                "configured_districts": 786,

                "districts_with_weather": 786,

                "districts_screened": 786,

                "weather_coverage_percentage": 100,

                "flood_associated_locations": 1,

                "earthquakes_recorded": 18,

                "earthquakes_last_24_hours": 0,

                "maximum_recorded_magnitude": 5.7,

                "current_regional_cyclones": 0,

                "landslide_associated_locations": 0,

                "strong_wind_candidates": 8

            },

            "service_status": {

                "weather": "success",

                "flood": "partial",

                "earthquake": "success",

                "cyclone": "no_regional_cyclones",

                "landslide": "no_screening_candidates"

            },

            "incomplete_services": ["flood"],

            "services": {},

            "map_points": []

        }

    }


def create_service():

    refresh = Mock()

    refresh.get_snapshot.return_value = (
        create_snapshot()
    )

    cache = Mock()

    cache.get.return_value = None

    client = Mock()

    client.models.generate_content.return_value.text = (

        "## National Situation\n"

        "The national assessment is partial. "

        "Weather data is available for all 786 "

        "configured monitoring points."

    )

    return NationalAIService(

        refresh_service=refresh,

        cache=cache,

        client=client

    )


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - NATIONAL AI TEST")

    print("=" * 65)

    # Test 1: Context preparation.

    service = create_service()

    context = service.prepare_context(
        create_snapshot()
    )

    assert context["country"] == "India"

    assert context["forecast_days"] == 7

    assert context["summary"][
        "configured_districts"
    ] == 786

    print("[1] Context preparation: PASSED")

    # Test 2: Preserve partial assessment.

    assert context[
        "assessment_status"
    ] == "partial"

    assert "flood" in context[
        "incomplete_services"
    ]

    print("[2] Partial assessment preservation: PASSED")

    # Test 3: Earthquake prediction restriction.

    assert context[
        "future_earthquake_prediction_available"
    ] is False

    print("[3] Earthquake limitation: PASSED")

    # Test 4: Coverage limitation.

    assert context[
        "nationwide_complete_coverage"
    ] is False

    print("[4] Coverage limitation: PASSED")

    # Test 5: Prompt instructions.

    prompt = service.build_prompt(
        context
    )

    assert "Never predict future earthquakes" in prompt

    assert "Zero candidates does not mean" in prompt

    assert "786" in prompt

    print("[5] Prompt safety instructions: PASSED")

    # Test 6: Missing snapshot.

    service = create_service()

    service.refresh_service.get_snapshot.return_value = {

        "snapshot_available": False

    }

    result = service.generate_summary()

    assert result["status"] == "unavailable"

    service.client.models.generate_content\
        .assert_not_called()

    print("[6] Missing snapshot protection: PASSED")

    # Test 7: Stale snapshot.

    service = create_service()

    snapshot = create_snapshot()

    snapshot["is_stale"] = True

    service.refresh_service.get_snapshot.return_value = (
        snapshot
    )

    result = service.generate_summary()

    assert result["status"] == "stale"

    service.client.models.generate_content\
        .assert_not_called()

    print("[7] Stale snapshot protection: PASSED")

    # Test 8: Successful AI generation.

    service = create_service()

    result = service.generate_summary()

    assert result["status"] == "success"

    assert result["retrieval_status"] == "generated"

    assert result["answer"]

    assert result["assessment_status"] == "partial"

    service.client.models.generate_content\
        .assert_called_once()

    print("[8] AI summary generation: PASSED")

    # Test 9: Summary persistence.

    service.cache.set.assert_called_once()

    print("[9] AI summary caching: PASSED")

    # Test 10: Cached summary reuse.

    cached_result = dict(result)

    service = create_service()

    service.cache.get.return_value = {

        "data": cached_result

    }

    result = service.generate_summary()

    assert result["retrieval_status"] == "cached"

    service.client.models.generate_content\
        .assert_not_called()

    print("[10] Cached summary reuse: PASSED")

    # Test 11: Forced AI generation.

    result = service.generate_summary(
        force=True
    )

    assert result["retrieval_status"] == "generated"

    service.client.models.generate_content\
        .assert_called_once()

    print("[11] Forced summary generation: PASSED")

    # Test 12: Gemini provider failure.

    service = create_service()

    service.client.models.generate_content.side_effect = (

        RuntimeError(
            "Simulated Gemini failure"
        )

    )

    result = service.generate_summary()

    assert result["status"] == "failed"

    assert result["answer"] is None

    service.cache.set.assert_not_called()

    print("[12] Provider failure protection: PASSED")

    # Test 13: Empty Gemini response.

    service = create_service()

    service.client.models.generate_content.return_value.text = ""

    result = service.generate_summary()

    assert result["status"] == "failed"

    service.cache.set.assert_not_called()

    print("[13] Empty response protection: PASSED")

    # Test 14: Concurrent request protection.

    service = create_service()

    service.lock.acquire()

    try:

        result = service.generate_summary()

        assert result["status"] == "busy"

    finally:

        service.lock.release()

    print("[14] Concurrent request protection: PASSED")

    # Test 15: Map context size control.

    service = create_service()

    snapshot = create_snapshot()

    snapshot["assessment"]["map_points"] = [

        {"location_name": f"Location {i}"}

        for i in range(100)

    ]

    context = service.prepare_context(
        snapshot
    )

    assert len(context["map_points"]) == 50

    assert context["total_map_points"] == 100

    assert context["map_points_truncated"] is True

    print("[15] Context size control: PASSED")

    # Test 16: Cache key changes with assessment.

    first_key = service.get_cache_key(
        context
    )

    context["summary"][
        "earthquakes_recorded"
    ] = 19

    second_key = service.get_cache_key(
        context
    )

    assert first_key != second_key

    print("[16] Assessment-specific cache key: PASSED")

    # Test 17: JSON compatibility.

    service = create_service()

    result = service.generate_summary()

    json.dumps(
        result,
        allow_nan=False
    )

    print("[17] JSON compatibility: PASSED")

    # Test 18: Snapshot changes during generation.

    service = create_service()

    original = create_snapshot()

    updated = create_snapshot()

    updated["cached_at"] = (
        "2026-12-17T03:15:00+05:30"
    )

    service.refresh_service.get_snapshot.side_effect = [

        original,

        updated

    ]

    result = service.generate_summary()

    assert result["status"] == "stale"

    service.cache.set.assert_not_called()

    print("[18] Snapshot change protection: PASSED")

    print("\n" + "=" * 65)

    print("FINAL TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 18")

    print("Passed: 18")

    print("Failed: 0")

    print("Real Gemini API requests: 0")

    print("\nALL NATIONAL AI TESTS PASSED")


if __name__ == "__main__":

    with patch(

        "requests.sessions.Session.request",

        side_effect=AssertionError(
            "Unexpected external API request."
        )

    ):

        run_tests()
