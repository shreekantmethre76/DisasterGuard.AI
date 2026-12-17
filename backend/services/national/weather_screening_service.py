
import math

from datetime import date, datetime, timezone


class WeatherScreeningService:

    FLOOD_DAILY_PRECIPITATION = 64.5

    FLOOD_3DAY_PRECIPITATION = 100.0

    LANDSLIDE_DAILY_RAINFALL = 50.0

    LANDSLIDE_3DAY_RAINFALL = 100.0

    LANDSLIDE_7DAY_RAINFALL = 150.0

    STRONG_WIND_GUST = 62.0

    @staticmethod
    def valid_number(value):

        try:

            return (
                math.isfinite(float(value))
                and float(value) >= 0
            )

        except (TypeError, ValueError):

            return False

    @staticmethod
    def rolling_max(values, window):

        if len(values) < window:

            return None

        return max(

            sum(values[index:index + window])

            for index in range(
                len(values) - window + 1
            )

        )

    @staticmethod
    def create_candidate(
        location,
        disaster_type,
        reasons,
        screening_index,
        flagged_dates,
        metrics
    ):

        return {

            "location_id": location["location_id"],

            "location_name": location["location_name"],

            "state": location["state"],

            "latitude": location["latitude"],

            "longitude": location["longitude"],

            "disaster_type": disaster_type,

            "screening_index": round(
                screening_index,
                3
            ),

            "screening_reasons": reasons,

            "flagged_dates": sorted(
                set(flagged_dates)
            ),

            "weather_metrics": metrics,

            "assessment_status": (
                "Detailed assessment required"
            ),

            "confirmed_disaster": False,

            "ml_prediction_generated": False

        }

    def screen_location(self, location):

        daily = location.get(
            "daily_forecast", []
        )

        if not daily:

            raise ValueError(
                "Daily forecast is missing."
            )

        required_fields = [

            "date",

            "rainfall_mm",

            "precipitation_mm",

            "max_wind_gusts_kmh"

        ]

        for day in daily:

            for field in required_fields:

                if field not in day:

                    raise ValueError(
                        f"Missing weather field: {field}"
                    )

                if field != "date":

                    if not self.valid_number(
                        day[field]
                    ):

                        raise ValueError(
                            f"Invalid weather field: {field}"
                        )

        daily = sorted(
            daily,
            key=lambda item: item["date"]
        )

        dates = [
            item["date"]
            for item in daily
        ]

        parsed_dates = [
            date.fromisoformat(value)
            for value in dates
        ]

        for index in range(
            1, len(parsed_dates)
        ):

            difference = (
                parsed_dates[index]
                - parsed_dates[index - 1]
            ).days

            if difference != 1:

                raise ValueError(
                    "Forecast dates are not consecutive."
                )

        rainfall = [

            float(item["rainfall_mm"])

            for item in daily

        ]

        precipitation = [

            float(item["precipitation_mm"])

            for item in daily

        ]

        wind_gusts = [

            float(item["max_wind_gusts_kmh"])

            for item in daily

        ]

        metrics = {

            "maximum_daily_rainfall_mm": round(
                max(rainfall), 2
            ),

            "maximum_daily_precipitation_mm": round(
                max(precipitation), 2
            ),

            "total_forecast_rainfall_mm": round(
                sum(rainfall), 2
            ),

            "maximum_3day_rainfall_mm":
                self.rolling_max(rainfall, 3),

            "maximum_3day_precipitation_mm":
                self.rolling_max(precipitation, 3),

            "maximum_7day_rainfall_mm":
                self.rolling_max(rainfall, 7),

            "maximum_wind_gusts_kmh": round(
                max(wind_gusts), 2
            )

        }

        candidates = []

        # -------------------------------
        # FLOOD SCREENING
        # -------------------------------

        if location.get("monitor_flood", 1):

            reasons = []

            flagged_dates = []

            scores = []

            for index, value in enumerate(
                precipitation
            ):

                if value >= self.FLOOD_DAILY_PRECIPITATION:

                    flagged_dates.append(
                        dates[index]
                    )

                    scores.append(

                        value
                        / self.FLOOD_DAILY_PRECIPITATION

                    )

            if flagged_dates:

                reasons.append(
                    "Heavy daily precipitation"
                )

            rolling_flag = False

            for index in range(
                len(precipitation) - 2
            ):

                total = sum(
                    precipitation[index:index + 3]
                )

                if total >= self.FLOOD_3DAY_PRECIPITATION:

                    rolling_flag = True

                    flagged_dates.append(
                        dates[index + 2]
                    )

                    scores.append(

                        total
                        / self.FLOOD_3DAY_PRECIPITATION

                    )

            if rolling_flag:

                reasons.append(
                    "High three-day accumulated precipitation"
                )

            if reasons:

                candidates.append(

                    self.create_candidate(

                        location,

                        "flood",

                        reasons,

                        max(scores),

                        flagged_dates,

                        metrics

                    )

                )

        # -------------------------------
        # LANDSLIDE SCREENING
        # -------------------------------

        if location.get("monitor_landslide", 1):

            reasons = []

            flagged_dates = []

            scores = []

            for index, value in enumerate(
                rainfall
            ):

                if value >= self.LANDSLIDE_DAILY_RAINFALL:

                    flagged_dates.append(
                        dates[index]
                    )

                    scores.append(

                        value
                        / self.LANDSLIDE_DAILY_RAINFALL

                    )

            if flagged_dates:

                reasons.append(
                    "Heavy daily rainfall"
                )

            for window, threshold in [

                (3, self.LANDSLIDE_3DAY_RAINFALL),

                (7, self.LANDSLIDE_7DAY_RAINFALL)

            ]:

                rolling_flag = False

                for index in range(
                    len(rainfall) - window + 1
                ):

                    total = sum(

                        rainfall[index:index + window]

                    )

                    if total >= threshold:

                        rolling_flag = True

                        flagged_dates.append(

                            dates[index + window - 1]

                        )

                        scores.append(
                            total / threshold
                        )

                if rolling_flag:

                    reasons.append(

                        f"High {window}-day accumulated rainfall"

                    )

            if reasons:

                candidates.append(

                    self.create_candidate(

                        location,

                        "landslide",

                        reasons,

                        max(scores),

                        flagged_dates,

                        metrics

                    )

                )

        # -------------------------------
        # STRONG WIND SCREENING
        # -------------------------------

        if location.get("monitor_cyclone", 1):

            flagged_dates = [

                dates[index]

                for index, value in enumerate(
                    wind_gusts
                )

                if value >= self.STRONG_WIND_GUST

            ]

            if flagged_dates:

                candidates.append(

                    self.create_candidate(

                        location,

                        "strong_wind",

                        [
                            "Strong forecast wind gusts"
                        ],

                        max(wind_gusts)
                        / self.STRONG_WIND_GUST,

                        flagged_dates,

                        metrics

                    )

                )

        return {

            "location_id": location["location_id"],

            "location_name": location["location_name"],

            "state": location["state"],

            "weather_metrics": metrics,

            "candidate_count": len(candidates),

            "candidates": candidates

        }

    def screen_national_weather(
        self,
        weather_result
    ):

        locations = weather_result.get(
            "locations", []
        )

        requested = weather_result.get(
            "summary", {}
        ).get(
            "locations_requested",
            len(locations)
        )

        results = []

        errors = []

        candidates = {

            "flood": [],

            "landslide": [],

            "strong_wind": []

        }

        for location in locations:

            try:

                result = self.screen_location(
                    location
                )

                results.append(result)

                for candidate in result["candidates"]:

                    disaster = candidate[
                        "disaster_type"
                    ]

                    candidates[disaster].append(
                        candidate
                    )

            except Exception as error:

                errors.append({

                    "location_id": location.get(
                        "location_id"
                    ),

                    "location_name": location.get(
                        "location_name"
                    ),

                    "error": str(error)

                })

        for disaster in candidates:

            candidates[disaster].sort(

                key=lambda item: item[
                    "screening_index"
                ],

                reverse=True

            )

        flagged_locations = {

            result["location_id"]

            for result in results

            if result["candidate_count"] > 0

        }

        status = "success"

        if not results:

            status = "failed"

        elif (

            errors

            or len(results) < requested

            or weather_result.get("status")
            in ["partial", "failed"]

        ):

            status = "partial"

        return {

            "status": status,

            "country": "India",

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "weather_fetched_at": weather_result.get(
                "fetched_at"
            ),

            "forecast_days": weather_result.get(
                "forecast_days"
            ),

            "summary": {

                "locations_requested": requested,

                "locations_received": len(locations),

                "locations_screened": len(results),

                "screening_errors": len(errors),

                "locations_with_candidates": len(
                    flagged_locations
                ),

                "locations_without_screening_flags": (

                    len(results)
                    - len(flagged_locations)

                ),

                "flood_candidates": len(
                    candidates["flood"]
                ),

                "landslide_candidates": len(
                    candidates["landslide"]
                ),

                "strong_wind_candidates": len(
                    candidates["strong_wind"]
                ),

                "coverage_percentage": round(

                    len(results) / requested * 100,

                    2

                ) if requested else 0

            },

            "candidates": candidates,

            "screened_locations": results,

            "errors": errors,

            "weather_errors": weather_result.get(
                "errors", []
            ),

            "thresholds": {

                "flood_daily_precipitation_mm":
                    self.FLOOD_DAILY_PRECIPITATION,

                "flood_3day_precipitation_mm":
                    self.FLOOD_3DAY_PRECIPITATION,

                "landslide_daily_rainfall_mm":
                    self.LANDSLIDE_DAILY_RAINFALL,

                "landslide_3day_rainfall_mm":
                    self.LANDSLIDE_3DAY_RAINFALL,

                "landslide_7day_rainfall_mm":
                    self.LANDSLIDE_7DAY_RAINFALL,

                "strong_wind_gust_kmh":
                    self.STRONG_WIND_GUST

            },

            "screening_method": (
                "Rule-based weather screening"
            ),

            "screening_index_is_probability": False,

            "experimental": True,

            "disclaimer": (

                "Weather screening identifies candidates "
                "for detailed disaster assessment. "
                "It does not confirm disasters or "
                "establish that unflagged locations are safe. "
                "Strong winds alone do not confirm a cyclone. "
                "Earthquakes require independent event monitoring."

            )

        }


weather_screening_service = WeatherScreeningService()
