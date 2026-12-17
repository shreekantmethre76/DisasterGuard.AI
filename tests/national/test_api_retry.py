
import requests

from unittest.mock import Mock

from backend.services.national.api_retry import (
    NationalAPIRetry
)


def create_http_error(status_code):

    response = requests.Response()

    response.status_code = status_code

    return requests.exceptions.HTTPError(

        f"HTTP {status_code}",

        response=response

    )


def run_tests():

    print("=" * 65)

    print("DISASTERGUARD AI - NATIONAL API RETRY TEST")

    print("=" * 65)

    sleep = Mock()

    retry = NationalAPIRetry(

        max_retries=2,

        retry_delay=30,

        sleep_function=sleep

    )

    reserve = Mock(

        return_value={"allowed": True}

    )

    # Test 1: Successful first attempt

    operation = Mock(
        return_value={"status": "success"}
    )

    result = retry.execute(
        operation,
        reserve
    )

    assert result["status"] == "success"

    assert operation.call_count == 1

    assert reserve.call_count == 0

    print("\n[1] First attempt success: PASSED")

    # Test 2: Temporary server failure

    reserve.reset_mock()

    sleep.reset_mock()

    operation = Mock(

        side_effect=[

            create_http_error(503),

            {"status": "success"}

        ]

    )

    result = retry.execute(
        operation,
        reserve
    )

    assert result["status"] == "success"

    assert operation.call_count == 2

    assert reserve.call_count == 1

    sleep.assert_called_once_with(30)

    print("[2] Temporary failure recovery: PASSED")

    # Test 3: Exponential backoff

    reserve.reset_mock()

    sleep.reset_mock()

    operation = Mock(

        side_effect=[

            create_http_error(503),

            create_http_error(502),

            {"status": "success"}

        ]

    )

    retry.execute(
        operation,
        reserve
    )

    delays = [

        call.args[0]

        for call in sleep.call_args_list

    ]

    assert delays == [30, 60]

    assert reserve.call_count == 2

    assert operation.call_count == 3

    print("[3] Exponential backoff: PASSED")

    # Test 4: Maximum retry protection

    reserve.reset_mock()

    operation = Mock(

        side_effect=create_http_error(503)

    )

    try:

        retry.execute(
            operation,
            reserve
        )

    except requests.exceptions.HTTPError:

        pass

    else:

        raise AssertionError(
            "Persistent failure was not raised."
        )

    assert operation.call_count == 3

    assert reserve.call_count == 2

    print("[4] Maximum retry protection: PASSED")

    # Test 5: Rate-limit protection

    reserve.reset_mock()

    operation = Mock(

        side_effect=create_http_error(429)

    )

    try:

        retry.execute(
            operation,
            reserve
        )

    except requests.exceptions.HTTPError:

        pass

    else:

        raise AssertionError(
            "Rate-limit error was not raised."
        )

    assert operation.call_count == 1

    assert reserve.call_count == 0

    print("[5] HTTP 429 protection: PASSED")

    # Test 6: Invalid request protection

    reserve.reset_mock()

    operation = Mock(

        side_effect=create_http_error(400)

    )

    try:

        retry.execute(
            operation,
            reserve
        )

    except requests.exceptions.HTTPError:

        pass

    else:

        raise AssertionError(
            "Invalid request was not rejected."
        )

    assert operation.call_count == 1

    assert reserve.call_count == 0

    print("[6] Invalid request protection: PASSED")

    # Test 7: Timeout recovery

    reserve.reset_mock()

    operation = Mock(

        side_effect=[

            requests.exceptions.Timeout(),

            {"status": "success"}

        ]

    )

    result = retry.execute(
        operation,
        reserve
    )

    assert result["status"] == "success"

    assert operation.call_count == 2

    assert reserve.call_count == 1

    print("[7] Timeout recovery: PASSED")

    # Test 8: Retry budget protection

    operation = Mock(

        side_effect=create_http_error(503)

    )

    rejected_budget = Mock(

        return_value={"allowed": False}

    )

    try:

        retry.execute(

            operation,

            rejected_budget

        )

    except RuntimeError:

        pass

    else:

        raise AssertionError(
            "Retry exceeded available budget."
        )

    assert operation.call_count == 1

    assert rejected_budget.call_count == 1

    print("[8] Retry budget protection: PASSED")

    # Test 9: Connection error recovery

    reserve.reset_mock()

    operation = Mock(

        side_effect=[

            requests.exceptions.ConnectionError(),

            {"status": "success"}

        ]

    )

    result = retry.execute(
        operation,
        reserve
    )

    assert result["status"] == "success"

    assert operation.call_count == 2

    assert reserve.call_count == 1

    print("[9] Connection recovery: PASSED")

    # Test 10: Non-network error protection

    reserve.reset_mock()

    operation = Mock(

        side_effect=ValueError(
            "Invalid weather response"
        )

    )

    try:

        retry.execute(
            operation,
            reserve
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Invalid response was accepted."
        )

    assert operation.call_count == 1

    assert reserve.call_count == 0

    print("[10] Non-network error protection: PASSED")

    print("\n" + "=" * 65)

    print("TEST SUMMARY")

    print("=" * 65)

    print("Total tests: 10")

    print("Passed: 10")

    print("Failed: 0")

    print("External API requests: 0")

    print("\nALL API RETRY TESTS PASSED")


if __name__ == "__main__":

    run_tests()
