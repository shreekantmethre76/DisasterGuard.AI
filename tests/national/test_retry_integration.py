
import requests

from unittest.mock import Mock

from backend.services.national.api_retry import (
    NationalAPIRetry
)

from backend.services.national.national_weather_monitor import (
    PacedDistrictWeatherService
)


def http_error(code):

    response = requests.Response()

    response.status_code = code

    return requests.exceptions.HTTPError(
        f"HTTP {code}",
        response=response
    )


def create_service():

    weather = Mock()

    budget = Mock()

    budget.reserve_request.return_value = {
        "allowed": True
    }

    service = PacedDistrictWeatherService(
        weather_service=weather,
        budget=budget
    )

    # Disable waiting only for simulated tests.

    service.minimum_batch_interval = 0

    service.retry_service = NationalAPIRetry(
        max_retries=2,
        retry_delay=30,
        sleep_function=Mock()
    )

    service.progress_enabled = False

    return service, weather, budget


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - RETRY INTEGRATION TEST")

    print("=" * 65)

    locations = [

        {
            "location_id": "TEST001",
            "location_name": "Bengaluru",
            "latitude": 12.97,
            "longitude": 77.59
        }

    ]

    response = [

        {
            "latitude": 12.97,
            "longitude": 77.59
        }

    ]

    # Test 1: Successful request

    service, weather, budget = create_service()

    weather.fetch_weather_batch.return_value = response

    result = service.fetch_weather_batch(locations, 7)

    assert result == response

    assert service.http_attempts == 1

    assert service.retry_attempts == 0

    print("\n[1] Successful request: PASSED")

    # Test 2: HTTP 503 recovery

    service, weather, budget = create_service()

    weather.fetch_weather_batch.side_effect = [

        http_error(503),

        response

    ]

    result = service.fetch_weather_batch(locations, 7)

    assert result == response

    assert service.http_attempts == 2

    assert service.retry_attempts == 1

    assert service.batch_number == 1

    print("[2] HTTP 503 recovery: PASSED")

    # Test 3: Retry budget reservation

    budget.reserve_request.assert_called_once_with(1)

    print("[3] Retry budget accounting: PASSED")

    # Test 4: Persistent provider failure

    service, weather, budget = create_service()

    weather.fetch_weather_batch.side_effect = http_error(503)

    try:

        service.fetch_weather_batch(locations, 7)

    except requests.exceptions.HTTPError:

        pass

    else:

        raise AssertionError(
            "Persistent failure was not raised."
        )

    assert service.http_attempts == 3

    assert service.retry_attempts == 2

    print("[4] Maximum retry protection: PASSED")

    # Test 5: Rate-limit protection

    service, weather, budget = create_service()

    weather.fetch_weather_batch.side_effect = http_error(429)

    try:

        service.fetch_weather_batch(locations, 7)

    except requests.exceptions.HTTPError:

        pass

    else:

        raise AssertionError(
            "Rate-limit error was not raised."
        )

    assert service.http_attempts == 1

    assert service.retry_attempts == 0

    budget.reserve_request.assert_not_called()

    print("[5] Rate-limit protection: PASSED")

    # Test 6: Insufficient retry budget

    service, weather, budget = create_service()

    weather.fetch_weather_batch.side_effect = http_error(503)

    budget.reserve_request.return_value = {
        "allowed": False
    }

    try:

        service.fetch_weather_batch(locations, 7)

    except RuntimeError:

        pass

    else:

        raise AssertionError(
            "Retry budget was exceeded."
        )

    assert service.http_attempts == 1

    assert service.retry_attempts == 0

    print("[6] Insufficient budget protection: PASSED")

    # Test 7: Invalid grid coordinates

    service, weather, budget = create_service()

    weather.fetch_weather_batch.return_value = [

        {
            "latitude": 28.61,
            "longitude": 77.20
        }

    ]

    try:

        service.fetch_weather_batch(locations, 7)

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Incorrect weather grid was accepted."
        )

    assert service.http_attempts == 1

    assert service.retry_attempts == 0

    print("[7] Grid validation: PASSED")

    # Test 8: Progress counter reset

    service.reset_progress()

    assert service.batch_number == 0

    assert service.http_attempts == 0

    assert service.retry_attempts == 0

    assert service.successful_locations == 0

    print("[8] Progress counter reset: PASSED")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 8")

    print("Passed: 8")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL RETRY INTEGRATION TESTS PASSED")


if __name__ == "__main__":

    run_tests()
