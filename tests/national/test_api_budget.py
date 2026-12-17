
import json

from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date, timedelta
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from backend.services.national.api_budget import (
    NationalAPIBudget
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - API BUDGET TEST")
    print("=" * 65)

    with TemporaryDirectory() as directory:

        db_path = (
            Path(directory) / "test_budget.db"
        )

        budget = NationalAPIBudget(
            db_path=db_path,
            daily_limit=1600
        )

        # Test 1: Initialization

        budget.initialize_database()

        assert db_path.exists()

        print("\n[1] Database initialization: PASSED")

        # Test 2: Initial budget

        usage = budget.get_usage()

        assert usage["locations_used"] == 0

        assert usage["remaining_locations"] == 1600

        print("[2] Initial budget: PASSED")

        # Test 3: First national refresh

        first = budget.reserve_request(786)

        assert first["allowed"] is True

        assert first["remaining_locations"] == 814

        print("[3] First national refresh: PASSED")

        # Test 4: Second national refresh

        second = budget.reserve_request(786)

        assert second["allowed"] is True

        assert second["locations_used"] == 1572

        assert second["remaining_locations"] == 28

        print("[4] Second national refresh: PASSED")

        # Test 5: Excess request protection

        rejected = budget.reserve_request(50)

        assert rejected["allowed"] is False

        assert rejected["locations_used"] == 1572

        print("[5] Excess request protection: PASSED")

        # Test 6: Budget checking

        assert budget.can_request(28)

        assert not budget.can_request(29)

        print("[6] Budget checking: PASSED")

        # Test 7: Persistent budget

        new_budget = NationalAPIBudget(
            db_path=db_path,
            daily_limit=1600
        )

        assert new_budget.get_usage()[
            "locations_used"
        ] == 1572

        print("[7] Persistent budget: PASSED")

        # Test 8: Exact budget exhaustion

        final = budget.reserve_request(28)

        assert final["allowed"] is True

        assert budget.get_usage()[
            "budget_exhausted"
        ] is True

        assert not budget.reserve_request(1)[
            "allowed"
        ]

        print("[8] Budget exhaustion: PASSED")

        # Test 9: Invalid request protection

        for count in [0, -1, 2.5, True]:

            try:

                budget.reserve_request(count)

            except ValueError:

                pass

            else:

                raise AssertionError(
                    "Invalid count accepted."
                )

        print("[9] Invalid request protection: PASSED")

        # Test 10: Daily budget reset

        tomorrow = (

            date.fromisoformat(
                budget.current_date()
            )

            + timedelta(days=1)

        ).isoformat()

        with patch.object(
            budget,
            "current_date",
            return_value=tomorrow
        ):

            usage = budget.get_usage()

            assert usage["locations_used"] == 0

            assert usage[
                "remaining_locations"
            ] == 1600

        print("[10] Daily budget reset: PASSED")

        # Test 11: Provider isolation

        other = budget.get_usage(
            provider="test_provider"
        )

        assert other["locations_used"] == 0

        print("[11] Provider isolation: PASSED")

        # Test 12: Concurrent request protection

        concurrent_budget = NationalAPIBudget(

            db_path=(
                Path(directory)
                / "concurrent_budget.db"
            ),

            daily_limit=100

        )

        concurrent_budget.initialize_database()

        with ThreadPoolExecutor(
            max_workers=5
        ) as executor:

            results = list(

                executor.map(

                    concurrent_budget.reserve_request,

                    [30] * 5

                )

            )

        allowed = sum(

            result["allowed"]

            for result in results

        )

        assert allowed == 3

        assert concurrent_budget.get_usage()[
            "locations_used"
        ] == 90

        print(
            "[12] Concurrent request protection: PASSED"
        )

        print("\nFINAL SIMULATED BUDGET:")

        print(json.dumps(
            budget.get_usage(),
            indent=4
        ))

    print("\n" + "=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print("Total tests: 12")
    print("Passed: 12")
    print("Failed: 0")
    print("External API requests: 0")

    print("\nALL API BUDGET TESTS PASSED")


if __name__ == "__main__":

    run_tests()
