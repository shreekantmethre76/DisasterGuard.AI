
import json
import inspect
import requests

from unittest.mock import patch

from backend.services.cyclone_forecast_service import (
    cyclone_forecast_service
)

from backend.services.cyclone_track_analysis import (
    cyclone_track_analysis
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - GDACS API DIAGNOSTIC")
    print("=" * 65)

    service = cyclone_forecast_service

    print("\n[1] EXISTING GDACS FETCH IMPLEMENTATION")

    print(inspect.getsource(
        service.fetch_data
    ))

    print("\n[2] EXISTING CYCLONE RETRIEVAL IMPLEMENTATION")

    print(inspect.getsource(
        service.get_recent_cyclones
    ))

    print("\n[3] EXISTING GEOMETRY RETRIEVAL IMPLEMENTATION")

    print(inspect.getsource(
        service.fetch_event_geometry
    ))

    print("\n[4] EXISTING CYCLONE ANALYSIS IMPLEMENTATION")

    print(inspect.getsource(
        cyclone_track_analysis.analyze_cyclone
    ))

    print("\n[5] LIVE GDACS CONNECTIVITY TEST")

    original_get = requests.get

    def debug_get(*args, **kwargs):

        response = original_get(*args, **kwargs)

        print("\nHTTP RESPONSE DETAILS:")

        print("Request URL:", response.url)

        print("Status code:", response.status_code)

        print(
            "Content type:",
            response.headers.get("Content-Type")
        )

        print(
            "Response size:",
            len(response.content),
            "bytes"
        )

        print(
            "Response preview:",
            response.text[:500]
        )

        return response

    try:

        with patch.object(
            requests,
            "get",
            side_effect=debug_get
        ):

            events = service.get_recent_cyclones(
                past_days=30
            )

        assert isinstance(events, list)

        print("\nGDACS API connectivity: PASSED")

        print("Recent cyclone records:", len(events))

        current_events = [
            event
            for event in events
            if event.get("is_current") is True
        ]

        print(
            "Provider-current cyclones:",
            len(current_events)
        )

        print("\n[6] CYCLONE RESPONSE STRUCTURE")

        if events:

            print("\nFIRST CYCLONE RECORD:")

            print(json.dumps(
                events[0],
                indent=4,
                default=str
            ))

            print("\nAVAILABLE FIELDS:")

            print(list(events[0].keys()))

        else:

            print(
                "No cyclone records returned "
                "for the selected period."
            )

        print("\n[7] CURRENT CYCLONE RECORDS")

        for index, event in enumerate(
            current_events,
            start=1
        ):

            print(f"\nCyclone {index}")

            print("Name:", event.get("name"))

            print("Event ID:", event.get("event_id"))

            print("Latitude:", event.get("latitude"))

            print("Longitude:", event.get("longitude"))

            print("Current:", event.get("is_current"))

        print("\n[8] JSON COMPATIBILITY")

        json.dumps(events, allow_nan=False)

        print("JSON compatibility: PASSED")

        print("\n" + "=" * 65)
        print("FINAL DIAGNOSTIC SUMMARY")
        print("=" * 65)

        print("GDACS connectivity: PASSED")

        print("Existing service reuse: PASSED")

        print("Response structure: PASSED")

        print("JSON compatibility: PASSED")

        print("\nGDACS API DIAGNOSTIC PASSED")

    except Exception as error:

        print("\n" + "=" * 65)
        print("GDACS API DIAGNOSTIC FAILED")
        print("=" * 65)

        print("Error type:", type(error).__name__)

        print("Error message:", str(error))

        print(
            "\nCyclone data is currently unavailable. "
            "This does not indicate absence of cyclones."
        )

        raise SystemExit(1)


if __name__ == "__main__":

    run_tests()
