import backend.rag

import time
import json

from backend.services.model_loader import (
    model_loader
)

from backend.services.intelligent_disaster_service import (
    intelligent_disaster_service
)


TEST_CASES = [

    {
        "disaster_type": "flood",
        "latitude": 12.4213,
        "longitude": 76.6931,
        "location_name": "Srirangapatna, Karnataka",
        "forecast_days": 7,
        "question": (
            "What are the flood-related conditions "
            "for the next seven days? Explain rainfall, "
            "river discharge, ML results and precautions."
        )
    },

    {
        "disaster_type": "landslide",
        "latitude": 11.4102,
        "longitude": 76.6950,
        "location_name": "Ooty, Tamil Nadu",
        "forecast_days": 7,
        "question": (
            "Assess landslide-related conditions for "
            "the next seven days. Explain rainfall, "
            "soil moisture, terrain, ML results "
            "and necessary precautions."
        )
    },

    {
        "disaster_type": "cyclone",
        "latitude": 8.0883,
        "longitude": 77.5385,
        "location_name": "Kanyakumari, Tamil Nadu",
        "forecast_days": 7,
        "question": (
            "Are there any nearby active cyclones? "
            "Explain cyclone tracks, forecast cones, "
            "wind coverage, local wind gust forecasts "
            "and necessary precautions."
        )
    },

    {
        "disaster_type": "earthquake",
        "latitude": 30.3165,
        "longitude": 78.0322,
        "location_name": "Dehradun, Uttarakhand",
        "forecast_days": 7,
        "question": (
            "Explain recent earthquake activity, "
            "the nearest and strongest earthquakes, "
            "ML classification results and precautions. "
            "Can earthquakes be predicted for "
            "the next seven days?"
        )
    }

]


def run_tests():

    model_loader.load_all_models()

    test_results = []

    print("\n" + "=" * 70)

    print("DISASTERGUARD AI - INTELLIGENT ASSISTANT TESTS")

    print("=" * 70)

    for test in TEST_CASES:

        disaster = test["disaster_type"]

        start_time = time.perf_counter()

        print("\n" + "=" * 70)

        print(f"TESTING: {disaster.upper()}")

        print("=" * 70)

        try:

            result = intelligent_disaster_service.ask(
                **test
            )

            elapsed = round(
                time.perf_counter() - start_time,
                2
            )

            print("\nLOCATION:", result["location"])

            print("\nQUESTION:", result["question"])

            print("\nGENERATED ANSWER")

            print("-" * 70)

            print(result["answer"])

            print("\nVALIDATION DETAILS")

            print("-" * 70)

            print("Status:", result["status"])

            print("ML used:", result["ml_used"])

            print("LLM model:", result["llm_model"])

            print(
                "Retrieved passages:",
                result["retrieved_passages"]
            )

            print(
                "Response time:",
                elapsed,
                "seconds"
            )

            validation = result.get(
                "citation_validation"
            )

            print("\nCitation validation:")

            print(
                json.dumps(
                    validation,
                    indent=2
                )
            )

            print("\nSOURCES")

            for source in result["sources"]:

                print(source)

            # Common validation.

            assert result["status"] == "success"

            assert result["answer"].strip()

            assert result["disaster_type"] == disaster

            assert result["sources"]

            assert result["retrieved_passages"] > 0

            assert any(
                source["source_id"] == "D1"
                for source in result["sources"]
            )

            assert validation is not None

            assert validation["valid"], (
                "Invalid citation identifiers detected."
            )

            generated_ids = validation[
                "generated_source_ids"
            ]

            assert "D1" in generated_ids, (
                "Assessment citation missing."
            )

            assert any(
                source_id.startswith("S")
                for source_id in generated_ids
            ), "Document citation missing."

            # Disaster-specific validation.

            if disaster == "earthquake":

                assert result["forecast_days"] is None

                assert (
                    result["assessment_context"]
                    ["ml_analysis"]
                    ["future_prediction_available"]
                    is False
                )

            elif disaster == "cyclone":

                assert result["ml_used"] is False

                assert result["forecast_days"] == 7

            else:

                assert result["ml_used"] is True

                assert result["forecast_days"] == 7

            test_results.append({

                "disaster": disaster,

                "status": "PASSED",

                "response_time_seconds": elapsed,

                "ml_used": result["ml_used"],

                "retrieved_passages":
                    result["retrieved_passages"],

                "citations_valid": validation["valid"]

            })

            print(
                f"\n{disaster.upper()} TEST PASSED!"
            )

        except Exception as error:

            test_results.append({

                "disaster": disaster,

                "status": "FAILED",

                "error": str(error)

            })

            print(
                f"\n{disaster.upper()} TEST FAILED!"
            )

            print("Error:", error)

    passed = sum(
        result["status"] == "PASSED"
        for result in test_results
    )

    failed = len(test_results) - passed

    print("\n" + "=" * 70)

    print("FINAL INTELLIGENT ASSISTANT TEST SUMMARY")

    print("=" * 70)

    print("Total tests:", len(test_results))

    print("Passed:", passed)

    print("Failed:", failed)

    print("\nDETAILED RESULTS")

    print(
        json.dumps(
            test_results,
            indent=2
        )
    )

    if failed:

        raise SystemExit(1)

    print(
        "\nALL INTELLIGENT DISASTER ASSISTANTS "
        "PASSED!"
    )


if __name__ == "__main__":

    run_tests()