
# Initialize RAG environment settings before
# importing numerical and ML libraries.

import backend.rag

from backend.rag.rag_service import (
    rag_service
)

from backend.services.model_loader import (
    model_loader
)

from backend.services.disaster_assessment_service import (
    disaster_assessment_service
)


class IntelligentDisasterService:

    def prepare_context(self, result):

        disaster_type = result["disaster_type"]

        assessment = result["assessment"]

        # Common assessment information.

        context = {

            "disaster_type":
                disaster_type,

            "assessment_type":
                result["assessment_type"],

            "location":
                result["location"],

            "generated_at":
                result["generated_at"],

            "forecast_days":
                result["forecast_days"],

            "ml_used":
                result["ml_used"],

            "summary":
                result["summary"],

            "data_sources":
                result["data_sources"],

            "disclaimer":
                result["disclaimer"]

        }

        # FLOOD CONTEXT

        if disaster_type == "flood":

            context["forecast_start_date"] = (
                assessment["forecast_start_date"]
            )

            context["forecast_end_date"] = (
                assessment["forecast_end_date"]
            )

            context["daily_predictions"] = [

                {
                    key: value

                    for key, value in day.items()

                    if key != "input_features"
                }

                for day in assessment[
                    "daily_predictions"
                ]

            ]

            context["skipped_dates"] = (
                assessment.get(
                    "skipped_dates", []
                )
            )

            context["river_grid_location"] = (
                assessment.get(
                    "river_grid_location"
                )
            )

            context[
                "forecast_accuracy_validated"
            ] = False

        # LANDSLIDE CONTEXT

        elif disaster_type == "landslide":

            context["forecast_start_date"] = (
                assessment["forecast_start_date"]
            )

            context["forecast_end_date"] = (
                assessment["forecast_end_date"]
            )

            context["terrain_features"] = (
                assessment["terrain_features"]
            )

            context["daily_predictions"] = [

                {
                    key: value

                    for key, value in day.items()

                    if key != "input_features"
                }

                for day in assessment[
                    "daily_predictions"
                ]

            ]

            context["soil_moisture_method"] = (
                assessment.get(
                    "soil_moisture_method"
                )
            )

            context[
                "source_compatibility_validated"
            ] = assessment.get(
                "source_compatibility_validated",
                False
            )

            context[
                "forecast_accuracy_validated"
            ] = assessment.get(
                "forecast_accuracy_validated",
                False
            )

        # CYCLONE CONTEXT

        elif disaster_type == "cyclone":

            weather = assessment[
                "local_weather_forecast"
            ]

            context["forecast_start_date"] = (
                weather["forecast_start_date"]
            )

            context["forecast_end_date"] = (
                weather["forecast_end_date"]
            )

            context["weather_summary"] = (
                weather["summary"]
            )

            context["daily_weather"] = (
                weather["daily_forecast"]
            )

            context["search_radius_km"] = (
                assessment["search_radius_km"]
            )

            # Exclude raw geometry coordinates.

            context["nearby_cyclones"] = [

                {
                    key: value

                    for key, value in event.items()

                    if key != "track_data"
                }

                for event in assessment[
                    "nearby_cyclones"
                ]

            ]

            context["cyclone_track_analysis"] = [

                {

                    "event_id":
                        event["event_id"],

                    "name":
                        event["name"],

                    "status":
                        event["status"],

                    "summary":
                        event.get("summary"),

                    "closest_track_record":
                        event.get(
                            "closest_track_record"
                        ),

                    "closest_wind_polygon":
                        event.get(
                            "closest_wind_polygon"
                        ),

                    "wind_intersections":
                        event.get(
                            "wind_intersections", []
                        ),

                    "cone_intersections":
                        event.get(
                            "cone_intersections", []
                        )

                }

                for event in assessment[
                    "track_analysis"
                ]

            ]

            context["geometry_errors"] = (
                assessment.get(
                    "geometry_errors", []
                )
            )

            context["ml_prediction"] = (
                assessment["ml_prediction"]
            )

            context[
                "track_analysis_disclaimer"
            ] = assessment[
                "track_analysis_disclaimer"
            ]

        # EARTHQUAKE CONTEXT

        elif disaster_type == "earthquake":

            context["search_parameters"] = (
                assessment["search_parameters"]
            )

            context["magnitude_distribution"] = (
                assessment["magnitude_distribution"]
            )

            context["nearest_earthquake"] = (
                assessment["nearest_earthquake"]
            )

            context["strongest_earthquake"] = (
                assessment["strongest_earthquake"]
            )

            context["latest_earthquake"] = (
                assessment["latest_earthquake"]
            )

            context["nearest_events"] = (
                assessment["earthquakes"][:5]
            )

            ml = assessment["ml_analysis"]

            context["ml_analysis"] = {

                "model":
                    ml["model"],

                "analysis_type":
                    ml["analysis_type"],

                "predictions_generated":
                    ml["predictions_generated"],

                "predictions_evaluated":
                    ml["predictions_evaluated"],

                "correct_classifications":
                    ml["correct_classifications"],

                "sample_accuracy":
                    ml["sample_accuracy"],

                "future_prediction_available":
                    False,

                "error_count":
                    len(ml.get("errors", []))

            }

        return context

    def ask(
        self,
        question,
        disaster_type,
        latitude,
        longitude,
        location_name=None,
        forecast_days=7,
        conversation_history=None
    ):

        question = question.strip()

        if not question:

            raise ValueError(
                "Question cannot be empty."
            )

        if len(question) > 2000:

            raise ValueError(
                "Question is too long."
            )

        disaster_type = (
            disaster_type.strip().lower()
        )

        # Step 1: Retrieve real-world assessment.

        result = (
            disaster_assessment_service
            .assess_disaster(

                disaster_type=disaster_type,

                latitude=latitude,

                longitude=longitude,

                location_name=location_name,

                forecast_days=forecast_days

            )
        )

        # Step 2: Prepare compact context.

        context = self.prepare_context(
            result
        )

        # Include coordinates in the location label.

        location_label = (
            f"{location_name or 'Selected location'} "
            f"({latitude}, {longitude})"
        )

        # Step 3: Retrieve documents and generate answer.

        rag_result = rag_service.ask(
             question=question,
            disaster_type=disaster_type,
            location=location_label,
            prediction_context=context,
            conversation_history=conversation_history
        )

        # Step 4: Return unified intelligent response.

        return {

            "status":
                rag_result["status"],

            "question":
                question,

            "disaster_type":
                disaster_type,

            "location":
                result["location"],

            "generated_at":
                result["generated_at"],

            "assessment_type":
                result["assessment_type"],

            "forecast_days":
                result["forecast_days"],

            "ml_used":
                result["ml_used"],

            "summary":
                result["summary"],

            "answer":
                rag_result["answer"],

             "sources":
                rag_result["sources"],

            "citation_validation":
                rag_result.get("citation_validation"),
            
            "assessment_context":
                context,

            "assessment":
                result["assessment"],

            "llm_model":
                rag_result.get("model"),

            "retrieved_passages":
                rag_result.get(
                    "retrieved_passages", 0
                ),

            "disclaimer":
                rag_result.get(
                    "disclaimer"
                )

        }


intelligent_disaster_service = (
    IntelligentDisasterService()
)


if __name__ == "__main__":

    model_loader.load_all_models()

    print("=" * 70)

    print(
        "DISASTERGUARD AI - INTELLIGENT DISASTER ASSISTANT"
    )

    print("=" * 70)

    result = intelligent_disaster_service.ask(

        question=(
            "What are the flood-related conditions "
            "in Srirangapatna for the next seven days? "
            "Explain the forecast, river discharge, "
            "ML assessment and necessary precautions."
        ),

        disaster_type="flood",

        latitude=12.4213,

        longitude=76.6931,

        location_name="Srirangapatna, Karnataka",

        forecast_days=7

    )

    print("\nSTATUS:", result["status"])

    print("\nLOCATION:", result["location"])

    print("\nDISASTER:", result["disaster_type"])

    print("\nML USED:", result["ml_used"])

    print("\nLLM MODEL:", result["llm_model"])

    print(
        "\nRETRIEVED PASSAGES:",
        result["retrieved_passages"]
    )

    print("\nQUESTION")

    print("-" * 70)

    print(result["question"])

    print("\nINTELLIGENT ASSESSMENT")

    print("-" * 70)

    print(result["answer"])

    print("\nASSESSMENT SUMMARY")

    print("-" * 70)

    for key, value in result[
        "summary"
    ].items():

        print(f"{key}: {value}")

    print("\nCITATION VALIDATION")

    print("-" * 70)

    print(result["citation_validation"])

    print("\nSOURCES")

    print("-" * 70)

    for source in result["sources"]:

        print(source)

    print("\nDISCLAIMER")

    print("-" * 70)

    print(result["disclaimer"])

    assert result["status"] == "success"

    assert result["answer"].strip()

    assert result["sources"]
    assert result["citation_validation"] is not None

    assert result["citation_validation"]["valid"], (
        "Invalid citations detected."
    )

    assert any(

        source["source_id"] == "D1"

        for source in result["sources"]

    )

    print(
        "\nINTELLIGENT DISASTER ASSISTANT WORKING!"
    )
