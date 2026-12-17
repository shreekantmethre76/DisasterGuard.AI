
import math

from datetime import datetime, timezone, timedelta


class AlertRules:

    EARTHQUAKE_MIN_MAGNITUDE = 4.5

    EARTHQUAKE_MAX_DISTANCE_KM = 200

    EARTHQUAKE_MAX_AGE_HOURS = 24

    CYCLONE_MAX_DISTANCE_KM = 500

    DISCLAIMER = (
        "This is an experimental DisasterGuard AI notification, "
        "not an official emergency warning. "
        "Follow instructions from local authorities."
    )

    @staticmethod
    def valid_number(value):

        try:

            return math.isfinite(float(value))

        except (TypeError, ValueError):

            return False

    @staticmethod
    def location_key(location):

        latitude = float(location["latitude"])

        longitude = float(location["longitude"])

        return f"{latitude:.5f}:{longitude:.5f}"

    @staticmethod
    def location_name(location):

        return location.get("name") or (
            f'{location["latitude"]}, '
            f'{location["longitude"]}'
        )

    @staticmethod
    def distance_km(lat1, lon1, lat2, lon2):

        radius = 6371

        lat1, lon1, lat2, lon2 = map(
            math.radians,
            [lat1, lon1, lat2, lon2]
        )

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin(dlon / 2) ** 2
        )

        a = min(1, max(0, a))

        return 2 * radius * math.asin(math.sqrt(a))

    def create_alert(
        self,
        disaster_type,
        alert_key,
        subject,
        message,
        location,
        details
    ):

        return {

            "disaster_type": disaster_type,

            "alert_key": alert_key,

            "subject": subject,

            "message": (
                message
                + "\n\n"
                + self.DISCLAIMER
            ),

            "location": location,

            "details": details,

            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "experimental": True

        }

    def evaluate_flood(self, result):

        location = result["location"]

        name = self.location_name(location)

        key = self.location_key(location)

        assessment = result["assessment"]

        alerts = []

        for day in assessment["daily_predictions"]:

            if day["predicted_class"] != 1:

                continue

            date = day["date"]

            rainfall = day["rainfall_mm"]

            discharge = day["river_discharge_m3s"]

            message = (
                f"Location: {name}\n"
                f"Forecast date: {date}\n\n"
                "The experimental flood model identified "
                "flood-associated forecast conditions.\n\n"
                f"Forecast rainfall: {rainfall:.2f} mm\n"
                f"Forecast river discharge: "
                f"{discharge:.2f} m3/s\n\n"
                "Precautions:\n"
                "- Monitor official flood and weather updates.\n"
                "- Avoid flooded roads and riverbanks.\n"
                "- Follow local evacuation instructions "
                "if issued."
            )

            alerts.append(self.create_alert(

                disaster_type="flood",

                alert_key=f"flood:{key}:{date}",

                subject=(
                    f"DisasterGuard AI - Flood Outlook "
                    f"for {name}"
                ),

                message=message,

                location=location,

                details={

                    "forecast_date": date,

                    "rainfall_mm": rainfall,

                    "river_discharge_m3s": discharge,

                    "predicted_class": 1

                }

            ))

        return alerts

    def evaluate_landslide(self, result):

        location = result["location"]

        name = self.location_name(location)

        key = self.location_key(location)

        assessment = result["assessment"]

        alerts = []

        for day in assessment["daily_predictions"]:

            if day["predicted_class"] != 1:

                continue

            date = day["assessment_date"]

            rainfall_3d = day["rainfall_3d_mm"]

            rainfall_7d = day["rainfall_7d_mm"]

            rainfall_15d = day["rainfall_15d_mm"]

            message = (
                f"Location: {name}\n"
                f"Assessment date: {date}\n\n"
                "The experimental landslide model identified "
                "landslide-associated environmental conditions.\n\n"
                f"Rolling 3-day rainfall: "
                f"{rainfall_3d:.2f} mm\n"
                f"Rolling 7-day rainfall: "
                f"{rainfall_7d:.2f} mm\n"
                f"Rolling 15-day rainfall: "
                f"{rainfall_15d:.2f} mm\n\n"
                "Precautions:\n"
                "- Monitor official landslide advisories.\n"
                "- Avoid unstable slopes during heavy rain.\n"
                "- Report new ground cracks or unusual "
                "slope movement.\n\n"
                "The model uses estimated forecast soil moisture "
                "and has not been validated for future forecasting."
            )

            alerts.append(self.create_alert(

                disaster_type="landslide",

                alert_key=f"landslide:{key}:{date}",

                subject=(
                    f"DisasterGuard AI - Landslide Outlook "
                    f"for {name}"
                ),

                message=message,

                location=location,

                details={

                    "assessment_date": date,

                    "rainfall_3d_mm": rainfall_3d,

                    "rainfall_7d_mm": rainfall_7d,

                    "rainfall_15d_mm": rainfall_15d,

                    "predicted_class": 1

                }

            ))

        return alerts

    def evaluate_earthquake(self, result):

        location = result["location"]

        name = self.location_name(location)

        assessment = result["assessment"]

        alerts = []

        now = datetime.now(timezone.utc)

        for event in assessment["earthquakes"]:

            magnitude = event.get("magnitude")

            if not self.valid_number(magnitude):

                continue

            magnitude = float(magnitude)

            if magnitude < self.EARTHQUAKE_MIN_MAGNITUDE:

                continue

            event_id = event.get("event_id")

            event_time = event.get("event_time")

            if not event_id or not event_time:

                continue

            try:

                recorded_time = datetime.fromisoformat(
                    event_time.replace("Z", "+00:00")
                )

                if recorded_time.tzinfo is None:

                    continue

            except (ValueError, TypeError, AttributeError):

                continue

            age = now - recorded_time

            if age < timedelta(0):

                continue

            if age > timedelta(
                hours=self.EARTHQUAKE_MAX_AGE_HOURS
            ):

                continue

            distance = event.get("distance_km")

            if not self.valid_number(distance):

                coordinates = event.get("location") or event

                lat = coordinates.get("latitude")

                lon = coordinates.get("longitude")

                if not (
                    self.valid_number(lat)
                    and self.valid_number(lon)
                ):

                    continue

                distance = self.distance_km(

                    float(location["latitude"]),

                    float(location["longitude"]),

                    float(lat),

                    float(lon)

                )

            distance = float(distance)

            if not 0 <= distance <= (
                self.EARTHQUAKE_MAX_DISTANCE_KM
            ):

                continue

            place = event.get("place", "Unknown location")

            message = (
                f"Monitored location: {name}\n\n"
                "A recent earthquake has been recorded "
                "by USGS.\n\n"
                f"Magnitude: {magnitude:.1f}\n"
                f"Epicentral distance: {distance:.1f} km\n"
                f"Event location: {place}\n"
                f"Recorded time: {event_time}\n\n"
                "If shaking occurs, Drop, Cover and Hold On.\n"
                "Check official earthquake updates.\n\n"
                "This notification reports an observed event. "
                "It does not predict a future earthquake."
            )

            alerts.append(self.create_alert(

                disaster_type="earthquake",

                alert_key=f"earthquake:{event_id}",

                subject=(
                    f"DisasterGuard AI - Recorded Earthquake "
                    f"near {name}"
                ),

                message=message,

                location=location,

                details={

                    "event_id": event_id,

                    "magnitude": magnitude,

                    "distance_km": round(distance, 2),

                    "event_time": event_time

                }

            ))

        return alerts

    
    def evaluate_cyclone(self, result):

        location = result["location"]
        name = self.location_name(location)
        key = self.location_key(location)

        assessment = result["assessment"]
        summary = assessment.get("summary", {})

        if summary.get("gdacs_available") is not True:
            return []

        cyclone_records = assessment.get(
            "track_analysis", []
        )

        alerts = []
        processed_ids = set()

        for cyclone in cyclone_records:

            event_id = cyclone.get("event_id")

            if not event_id:
                continue

            event_id = str(event_id)

            if event_id in processed_ids:
                continue

            cyclone_name = cyclone.get(
                "name", "Unnamed cyclone"
            )

            distance = cyclone.get(
                "centroid_distance_km"
            )

            if not self.valid_number(distance):
                continue

            distance = float(distance)

            if not 0 <= distance <= (
                self.CYCLONE_MAX_DISTANCE_KM
            ):
                continue

            track_summary = cyclone.get("summary", {})

            analysis_status = cyclone.get(
                "status", "unknown"
            )

            track_distance = track_summary.get(
                "minimum_track_distance_km"
            )

            wind_distance = track_summary.get(
                "minimum_wind_polygon_distance_km"
            )

            skipped = track_summary.get(
                "geometry_records_skipped", 0
            )

            message = (
                f"Monitored location: {name}\n\n"
                f"Active cyclone record: {cyclone_name}\n"
                f"GDACS event ID: {event_id}\n"
                f"Reported centroid distance: "
                f"{distance:.2f} km\n\n"
                "A cyclone record is within the configured "
                "monitoring distance.\n"
            )

            if self.valid_number(track_distance):

                message += (
                    f"Minimum analyzed track distance: "
                    f"{float(track_distance):.2f} km\n"
                )

            if self.valid_number(wind_distance):

                message += (
                    f"Minimum analyzed wind polygon distance: "
                    f"{float(wind_distance):.2f} km\n"
                )

            if (
                analysis_status == "partial_analysis"
                or skipped > 0
            ):

                message += (
                    "\nWarning: Cyclone geometry analysis "
                    "is incomplete. Local impacts cannot "
                    "be ruled out.\n"
                )

            message += (
                "\nPrecautions:\n"
                "- Monitor official IMD cyclone bulletins.\n"
                "- Follow coastal and marine advisories.\n"
                "- Follow evacuation instructions if issued.\n\n"
                "Centroid proximity does not establish "
                "local cyclone impact. Live cyclone ML "
                "prediction is currently unavailable."
            )

            alerts.append(self.create_alert(

                disaster_type="cyclone",

                alert_key=(
                    f"cyclone:{key}:{event_id}"
                ),

                subject=(
                    f"DisasterGuard AI - Cyclone Monitoring "
                    f"for {name}"
                ),

                message=message,

                location=location,

                details={

                    "event_id": event_id,

                    "cyclone_name": cyclone_name,

                    "centroid_distance_km": distance,

                    "minimum_track_distance_km":
                        track_distance,

                    "minimum_wind_polygon_distance_km":
                        wind_distance,

                    "geometry_records_skipped": skipped,

                    "analysis_status": analysis_status

                }

            ))

            processed_ids.add(event_id)

        return alerts


    def evaluate(self, result):

        if result.get("status") != "success":

            raise ValueError(
                "A successful disaster assessment is required."
            )

        disaster_type = result.get("disaster_type")

        evaluators = {

            "flood": self.evaluate_flood,

            "earthquake": self.evaluate_earthquake,

            "cyclone": self.evaluate_cyclone,

            "landslide": self.evaluate_landslide

        }

        if disaster_type not in evaluators:

            raise ValueError("Unsupported disaster type.")

        return evaluators[disaster_type](result)


alert_rules = AlertRules()
