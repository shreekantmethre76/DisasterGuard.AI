
from datetime import datetime, timezone

from backend.services.model_loader import (
    model_loader
)

from backend.services.flood_forecast_service import (
    flood_forecast_service
)

from backend.services.landslide_forecast_prediction import (
    landslide_forecast_prediction
)

from backend.services.cyclone_track_analysis import (
    cyclone_track_analysis
)

from backend.services.earthquake_regional_service import (
    earthquake_regional_service
)


class DisasterAssessmentService:

    SUPPORTED_DISASTERS = [
        "flood",
        "landslide",
        "cyclone",
        "earthquake"
    ]

    def validate_inputs(
        self,
        disaster_type,
        latitude,
        longitude,
        forecast_days
    ):

        if disaster_type not in self.SUPPORTED_DISASTERS:

            raise ValueError(
                "Unsupported disaster type."
            )

        if not -90 <= latitude <= 90:

            raise ValueError(
                "Invalid latitude."
            )

        if not -180 <= longitude <= 180:

            raise ValueError(
                "Invalid longitude."
            )

        if not 1 <= forecast_days <= 7:

            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

    def assess_disaster(
        self,
        disaster_type,
        latitude,
        longitude,
        location_name=None,
        forecast_days=7
    ):

        disaster_type = (
            disaster_type.strip().lower()
        )

        self.validate_inputs(
            disaster_type,
            latitude,
            longitude,
            forecast_days
        )

        # FLOOD FORECAST

        if disaster_type == "flood":

            assessment = (
                flood_forecast_service
                .predict_flood_forecast(
                    latitude=latitude,
                    longitude=longitude,
                    forecast_days=forecast_days
                )
            )

            assessment_type = (
                "Experimental flood forecast classification"
            )

            ml_used = True

        # LANDSLIDE FORECAST

        elif disaster_type == "landslide":

            assessment = (
                landslide_forecast_prediction
                .predict_landslide_forecast(
                    latitude=latitude,
                    longitude=longitude,
                    forecast_days=forecast_days
                )
            )

            assessment_type = (
                "Experimental landslide forecast classification"
            )

            ml_used = True

        # CYCLONE ASSESSMENT

        elif disaster_type == "cyclone":

            assessment = (
                cyclone_track_analysis.assess_location(
                    latitude=latitude,
                    longitude=longitude,
                    forecast_days=forecast_days,
                    search_radius_km=2000
                )
            )

            assessment_type = (
                "Provider cyclone track and local weather assessment"
            )

            ml_used = assessment[
                "ml_prediction"
            ]["available"]

        # EARTHQUAKE ASSESSMENT

        else:

            assessment = (
                earthquake_regional_service
                .assess_location(
                    latitude=latitude,
                    longitude=longitude,
                    radius_km=1000,
                    past_days=30,
                    min_magnitude=2.5,
                    limit=100
                )
            )

            assessment_type = (
                "Regional recorded seismic activity assessment"
            )

            ml_used = (
                assessment["ml_analysis"][
                    "predictions_generated"
                ] > 0
            )

        return {

            "status": "success",

            "disaster_type": disaster_type,

            "assessment_type": assessment_type,

            "location": {

                "name": location_name,

                "latitude": latitude,

                "longitude": longitude

            },

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "forecast_days": (

                forecast_days

                if disaster_type != "earthquake"

                else None

            ),

            "ml_used": ml_used,

            "summary": assessment["summary"],

            "assessment": assessment,

            "data_sources": assessment.get(
                "data_sources", []
            ),

            "disclaimer": assessment.get(
                "disclaimer",
                "Experimental disaster assessment."
            )

        }


# Shared service instance.

disaster_assessment_service = (
    DisasterAssessmentService()
)


if __name__ == "__main__":

    model_loader.load_all_models()

    print("=" * 70)
    print("DISASTERGUARD AI - UNIFIED DISASTER ASSESSMENT")
    print("=" * 70)

    test_locations = [

        {
            "disaster_type": "flood",
            "location_name": "Srirangapatna, Karnataka",
            "latitude": 12.4213,
            "longitude": 76.6931
        },

        {
            "disaster_type": "landslide",
            "location_name": "Ooty, Tamil Nadu",
            "latitude": 11.4102,
            "longitude": 76.6950
        },

        {
            "disaster_type": "cyclone",
            "location_name": "Kanyakumari, Tamil Nadu",
            "latitude": 8.0883,
            "longitude": 77.5385
        },

        {
            "disaster_type": "earthquake",
            "location_name": "Dehradun, Uttarakhand",
            "latitude": 30.3165,
            "longitude": 78.0322
        }

    ]

    passed = 0
    failed = 0

    for test in test_locations:

        print("\n" + "=" * 70)

        print(
            "DISASTER:",
            test["disaster_type"].upper()
        )

        print(
            "LOCATION:",
            test["location_name"]
        )

        print("=" * 70)

        try:

            result = (
                disaster_assessment_service
                .assess_disaster(
                    **test,
                    forecast_days=7
                )
            )

            print(
                "\nStatus:",
                result["status"]
            )

            print(
                "Assessment type:",
                result["assessment_type"]
            )

            print(
                "ML used:",
                result["ml_used"]
            )

            print(
                "Forecast days:",
                result["forecast_days"]
            )

            print("\nASSESSMENT SUMMARY")

            print("-" * 70)

            for key, value in result[
                "summary"
            ].items():

                print(f"{key}: {value}")

            print("\nDATA SOURCES")

            for source in result["data_sources"]:

                print(source)

            print(
                "\nDisclaimer:",
                result["disclaimer"]
            )

            # Basic integration validation.

            assert result["status"] == "success"

            assert result["disaster_type"] == (
                test["disaster_type"]
            )

            assert isinstance(
                result["summary"],
                dict
            )

            assert result["data_sources"]

            if test["disaster_type"] == "earthquake":

                assert result["forecast_days"] is None

            else:

                assert result["forecast_days"] == 7

            passed += 1

            print("\nTEST PASSED")

        except Exception as error:

            failed += 1

            print("\nTEST FAILED")

            print(
                type(error).__name__,
                str(error)
            )

    print("\n" + "=" * 70)

    print("UNIFIED ASSESSMENT TEST SUMMARY")

    print("=" * 70)

    print("Total tests:", len(test_locations))

    print("Passed:", passed)

    print("Failed:", failed)

    if failed == 0:

        print(
            "\nALL DISASTER ASSESSMENT SERVICES WORKING!"
        )

    else:

        print(
            "\nSOME SERVICES REQUIRE CORRECTION."
        )
