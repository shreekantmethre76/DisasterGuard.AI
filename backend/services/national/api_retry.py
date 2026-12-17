
import os
import time
import math

import requests


class NationalAPIRetry:

    RETRYABLE_STATUS_CODES = {

        500, 502, 503, 504

    }

    def __init__(
        self,
        max_retries=None,
        retry_delay=None,
        sleep_function=None
    ):

        self.max_retries = int(

            max_retries

            if max_retries is not None

            else os.getenv(
                "NATIONAL_WEATHER_MAX_RETRIES",
                "2"
            )

        )

        self.retry_delay = float(

            retry_delay

            if retry_delay is not None

            else os.getenv(
                "NATIONAL_WEATHER_RETRY_DELAY_SECONDS",
                "30"
            )

        )

        self.sleep = sleep_function or time.sleep

        if not 0 <= self.max_retries <= 3:

            raise ValueError(
                "Maximum retries must be between 0 and 3."
            )

        if (

            not math.isfinite(self.retry_delay)

            or self.retry_delay < 0

        ):

            raise ValueError(
                "Invalid retry delay."
            )

    @staticmethod
    def get_status_code(error):

        response = getattr(
            error,
            "response",
            None
        )

        if response is None:

            return None

        return response.status_code

    def is_retryable(self, error):

        status_code = self.get_status_code(error)

        if status_code is not None:

            return (
                status_code
                in self.RETRYABLE_STATUS_CODES
            )

        return isinstance(

            error,

            (
                requests.exceptions.Timeout,

                requests.exceptions.ConnectionError

            )

        )

    def execute(
        self,
        operation,
        reserve_retry,
        progress=None
    ):

        def log(message):

            if progress is not None:

                progress(message)

        for attempt in range(
            self.max_retries + 1
        ):

            try:

                return operation()

            except Exception as error:

                status_code = self.get_status_code(
                    error
                )

                # Never automatically retry
                # provider rate-limit responses.

                if status_code == 429:

                    log(
                        "Rate limit reached. "
                        "Stopping live retrieval."
                    )

                    raise

                if not self.is_retryable(error):

                    raise

                if attempt >= self.max_retries:

                    log(
                        "Maximum retry attempts reached."
                    )

                    raise

                delay = (

                    self.retry_delay

                    * (2 ** attempt)

                )

                log(

                    f"Temporary API failure. "
                    f"Retry {attempt + 1}/"
                    f"{self.max_retries} "
                    f"in {delay:.0f} seconds."

                )

                self.sleep(delay)

                # The first attempt is already reserved
                # by DistrictWeatherService.
                # Every additional attempt needs
                # a separate reservation.

                reservation = reserve_retry()

                if not reservation["allowed"]:

                    log(
                        "Retry cancelled: "
                        "insufficient API budget."
                    )

                    raise RuntimeError(

                        "Insufficient location budget "
                        "for API retry."

                    ) from error


national_api_retry = NationalAPIRetry()
