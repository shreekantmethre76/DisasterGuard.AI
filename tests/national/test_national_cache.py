
from pathlib import Path
from tempfile import TemporaryDirectory

from unittest.mock import patch

from backend.services.national.national_cache import (
    NationalCache
)


def run_tests():

    print("=" * 65)
    print("DISASTERGUARD AI - NATIONAL CACHE TEST")
    print("=" * 65)

    with TemporaryDirectory() as directory:

        db_path = (
            Path(directory) / "test_cache.db"
        )

        cache = NationalCache(db_path)

        # Test 1: Database initialization

        cache.initialize_database()

        assert db_path.exists()

        print("\n[1] Database initialization: PASSED")

        # Test 2: Save cache

        payload = {

            "status": "success",

            "locations": 786,

            "forecast_days": 7

        }

        assert cache.set(
            "national_weather",
            payload
        )

        print("[2] Cache storage: PASSED")

        # Test 3: Retrieve cache

        result = cache.get(
            "national_weather"
        )

        assert result["data"] == payload

        assert result["is_expired"] is False

        print("[3] Cache retrieval: PASSED")

        # Test 4: Missing key

        assert cache.get(
            "missing_key"
        ) is None

        print("[4] Missing cache handling: PASSED")

        # Test 5: Persistent storage

        new_cache = NationalCache(db_path)

        assert new_cache.get(
            "national_weather"
        )["data"] == payload

        print("[5] Persistent storage: PASSED")

        # Test 6: Cache replacement

        cache.set(
            "national_weather",
            {"locations": 50}
        )

        assert cache.get(
            "national_weather"
        )["data"]["locations"] == 50

        print("[6] Cache replacement: PASSED")

        # Test 7: Expired cache protection

        cache.set(
            "expired_weather",
            payload,
            ttl_hours=1
        )

        future = (
            cache.current_timestamp()
            + 7200
        )

        with patch.object(
            cache,
            "current_timestamp",
            return_value=future
        ):

            assert cache.get(
                "expired_weather"
            ) is None

            print(
                "[7] Expired cache protection: PASSED"
            )

            # Test 8: Stale cache fallback

            stale = cache.get(
                "expired_weather",
                allow_stale=True
            )

            assert stale["is_expired"] is True

            assert stale["cache_status"] == "stale"

            assert stale["data"] == payload

            print(
                "[8] Stale cache fallback: PASSED"
            )

            # Test 9: Cache status

            status = cache.get_status()

            assert status["total_entries"] == 2

            assert status["expired_entries"] == 1

            print("[9] Cache status: PASSED")

        # Test 10: Invalid TTL

        try:

            cache.set(
                "invalid",
                payload,
                ttl_hours=0
            )

        except ValueError:

            print("[10] Invalid TTL protection: PASSED")

        else:

            raise AssertionError(
                "Invalid TTL accepted."
            )

        # Test 11: Cache deletion

        assert cache.delete(
            "expired_weather"
        )

        assert cache.get(
            "expired_weather",
            allow_stale=True
        ) is None

        print("[11] Cache deletion: PASSED")

        # Test 12: Invalid JSON protection

        try:

            cache.set(
                "invalid_json",
                {"value": float("nan")}
            )

        except ValueError:

            print("[12] Invalid JSON protection: PASSED")

        else:

            raise AssertionError(
                "Invalid JSON accepted."
            )

    print("\n" + "=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print("Total tests: 12")
    print("Passed: 12")
    print("Failed: 0")
    print("External API requests: 0")

    print("\nALL NATIONAL CACHE TESTS PASSED")


if __name__ == "__main__":

    run_tests()
