
// DisasterGuard AI - Disaster Assessment Service

const AssessmentService = {

    requestVersion: 0,


    // Format numerical values

    format(value, unit = "", decimals = 1) {

        if (
            typeof value !== "number" ||
            !Number.isFinite(value)
        ) {
            return "--";
        }

        return `${value.toFixed(decimals)}${unit}`;

    },


    // Select disaster type

    selectDisaster(disaster) {

        if (!CONFIG.DISASTERS[disaster]) {
            return;
        }

        if (AppState.disaster === disaster) {
            return;
        }

        AppState.disaster = disaster;

        AppState.assessment = null;

        AppState.conversationHistory = [];

        document.querySelectorAll(
            ".disaster-card"
        ).forEach(card => {

            const active =
                card.dataset.disaster === disaster;

            card.classList.toggle("active", active);

            card.setAttribute(
                "aria-pressed",
                String(active)
            );

        });

        document.getElementById(
            "assessment-title"
        ).textContent =
            CONFIG.DISASTERS[disaster].name +
            " Assessment";

        const subtitles = {

            flood:
                "Experimental rainfall and river discharge assessment",

            earthquake:
                "Recorded regional seismic activity, not future prediction",

            cyclone:
                "Active cyclone systems and local weather outlook",

            landslide:
                "Experimental rainfall, soil moisture and terrain assessment"

        };

        document.getElementById(
            "assessment-subtitle"
        ).textContent = subtitles[disaster];

        this.reset();

        this.updateChatContext();

        document.dispatchEvent(
            new CustomEvent("disasterChanged")
        );

    },


    // Update chatbot context

    updateChatContext() {

        const location = AppState.location;

        document.getElementById(
            "chat-context"
        ).textContent = location

            ? `${location.name} | ` +
              CONFIG.DISASTERS[AppState.disaster].name

            : "Select a location to begin";

    },


    // Reset previous assessment

    reset() {

        this.requestVersion++;

        AppState.assessment = null;

        document.getElementById(
            "assessment-summary"
        ).replaceChildren();

        document.getElementById(
            "assessment-metrics"
        ).replaceChildren();

        document.getElementById(
            "assessment-daily"
        ).replaceChildren();

        document.getElementById(
            "assessment-updated"
        ).textContent = "";

        document.getElementById(
            "assessment-loading"
        ).hidden = true;

        document.getElementById(
            "assessment-error"
        ).hidden = true;

        document.getElementById(
            "analyze-button"
        ).disabled = false;

        const message = document.createElement("p");

        message.className = "empty-state";

        message.textContent =
            "Select a location and click Analyze to view results.";

        document.getElementById(
            "assessment-summary"
        ).appendChild(message);

        AssessmentCharts.clear();

    },


    // Display assessment summary

    renderSummary(result) {

        const container = document.getElementById(
            "assessment-summary"
        );

        container.replaceChildren();

        const notice = document.createElement("div");

        notice.className = "assessment-notice";

        const title = document.createElement("h4");

        title.textContent = result.ml_used

            ? "Experimental ML Assessment"

            : "Data-Based Assessment";

        const summary = document.createElement("p");

        summary.textContent =

            result.summary?.overall_assessment ||

            result.assessment?.summary?.overall_assessment ||

            "Assessment completed using available provider data.";

        const disclaimer = document.createElement("p");

        disclaimer.className = "assessment-disclaimer";

        disclaimer.textContent =

            result.disclaimer ||

            "This assessment is not an official disaster warning.";

        notice.append(
            title,
            summary,
            disclaimer
        );

        container.appendChild(notice);

    },


    // Create assessment metric cards

    renderMetrics(metrics) {

        const container = document.getElementById(
            "assessment-metrics"
        );

        container.replaceChildren();

        metrics.forEach(metric => {

            const card = document.createElement("article");

            card.className = "assessment-metric";

            const label = document.createElement("p");

            label.textContent = metric.label;

            const value = document.createElement("h3");

            value.textContent = metric.value ?? "--";

            card.append(label, value);

            container.appendChild(card);

        });

    },


    // Create data table

    renderTable(headers, rows) {

        const container = document.getElementById(
            "assessment-daily"
        );

        container.replaceChildren();

        if (!rows.length) {

            const message = document.createElement("p");

            message.className = "empty-state";

            message.textContent =
                "No matching records are available.";

            container.appendChild(message);

            return;

        }

        const table = document.createElement("table");

        const thead = document.createElement("thead");

        const headerRow = document.createElement("tr");

        headers.forEach(header => {

            const th = document.createElement("th");

            th.textContent = header;

            headerRow.appendChild(th);

        });

        thead.appendChild(headerRow);

        const tbody = document.createElement("tbody");

        rows.forEach(row => {

            const tr = document.createElement("tr");

            row.forEach(value => {

                const td = document.createElement("td");

                td.textContent = value ?? "--";

                tr.appendChild(td);

            });

            tbody.appendChild(tr);

        });

        table.append(thead, tbody);

        container.appendChild(table);

    },


    // FLOOD ASSESSMENT

    renderFlood(data) {

        const summary = data.summary || {};

        const days = data.daily_predictions || [];

        this.renderMetrics([

            {
                label: "Total Forecast Rainfall",
                value: this.format(
                    summary.total_forecast_rainfall_mm,
                    " mm"
                )
            },

            {
                label: "Peak River Discharge",
                value: this.format(
                    summary.peak_river_discharge_m3s,
                    " m³/s", 2
                )
            },

            {
                label: "Flood-Associated Days",
                value:
                    `${summary.flood_associated_days ?? "--"}` +
                    ` / ${summary.forecast_days_analyzed ?? "--"}`
            }

        ]);

        this.renderTable(

            [
                "Date",
                "Rainfall (mm)",
                "Discharge (m³/s)",
                "Experimental Classification"
            ],

            days.map(day => [

                day.date,

                this.format(day.rainfall_mm),

                this.format(day.river_discharge_m3s, "", 2),

                day.prediction_label

            ])

        );

        AssessmentCharts.renderFlood(days);

    },


    // EARTHQUAKE ASSESSMENT

    renderEarthquake(data) {

        const summary = data.summary || {};

        const events = data.earthquakes || [];

        this.renderMetrics([

            {
                label: "Recorded Earthquakes",
                value: summary.events_analyzed
            },

            {
                label: "Maximum Magnitude",
                value: this.format(
                    summary.maximum_magnitude
                )
            },

            {
                label: "Nearest Recorded Event",
                value: this.format(
                    summary.nearest_distance_km,
                    " km"
                )
            },

            {
                label: "Events Within 100 km",
                value: summary.events_within_100_km
            },

            {
                label: "Magnitude 5+ Events",
                value: summary.events_magnitude_5_plus
            },

            {
                label: "Average Depth",
                value: this.format(
                    summary.average_depth_km,
                    " km"
                )
            }

        ]);

        this.renderTable(

            [
                "Location",
                "Magnitude",
                "Depth (km)",
                "Distance (km)",
                "Event Time"
            ],

            events.slice(0, 15).map(event => [

                event.place,

                this.format(event.magnitude),

                this.format(event.depth_km),

                this.format(event.distance_km),

                event.event_time

            ])

        );

        AssessmentCharts.renderEarthquake(
            data.magnitude_distribution || {}
        );

    },


    // CYCLONE ASSESSMENT

    renderCyclone(data) {

        const summary = data.summary || {};

        const weather =
            data.local_weather_forecast || {};

        const weatherSummary =
            weather.summary || {};

        const days = weather.daily_forecast || [];

        this.renderMetrics([

            {
                label: "Current Cyclones Within Search Radius",
                value:
                    summary.current_cyclones_within_radius
            },

            {
                label: "Nearest Cyclone Centroid",
                value: this.format(
                    summary.nearest_centroid_distance_km,
                    " km"
                )
            },

            {
                label: "Maximum Local Wind Gust",
                value: this.format(
                    weatherSummary.maximum_wind_gusts_kmh,
                    " km/h"
                )
            },

            {
                label: "Maximum Local Wind Speed",
                value: this.format(
                    weatherSummary.maximum_wind_speed_kmh,
                    " km/h"
                )
            },

            {
                label: "Total Forecast Rainfall",
                value: this.format(
                    weatherSummary.total_rainfall_mm,
                    " mm"
                )
            },

            {
                label: "Live Cyclone ML",
                value: "Unavailable"
            }

        ]);

        this.renderTable(

            [
                "Date",
                "Rainfall (mm)",
                "Wind (km/h)",
                "Gusts (km/h)"
            ],

            days.map(day => [

                day.date,

                this.format(day.rainfall_mm),

                this.format(day.max_wind_speed_kmh),

                this.format(day.max_wind_gusts_kmh)

            ])

        );

        AssessmentCharts.renderCyclone(days);

    },


    // LANDSLIDE ASSESSMENT

    renderLandslide(data) {

        const summary = data.summary || {};

        const terrain = data.terrain_features || {};

        const days = data.daily_predictions || [];

        this.renderMetrics([

            {
                label: "Landslide-Associated Days",
                value:
                    `${summary.landslide_associated_days ?? "--"}` +
                    ` / ${summary.forecast_days_analyzed ?? "--"}`
            },

            {
                label: "Initial 15-Day Rainfall",
                value: this.format(
                    summary.initial_rolling_rainfall_15d_mm,
                    " mm"
                )
            },

            {
                label: "Final 15-Day Rainfall",
                value: this.format(
                    summary.final_rolling_rainfall_15d_mm,
                    " mm"
                )
            },

            {
                label: "Elevation",
                value: this.format(
                    terrain.elevation_m,
                    " m", 0
                )
            },

            {
                label: "Estimated Terrain Slope",
                value: this.format(
                    terrain.slope_degree,
                    "°"
                )
            },

            {
                label: "Final Estimated Soil Moisture",
                value: this.format(
                    summary.final_estimated_soil_moisture_7d,
                    " m³/m³", 3
                )
            }

        ]);

        this.renderTable(

            [
                "Assessment Date",
                "Previous 7-Day Rainfall (mm)",
                "Previous 15-Day Rainfall (mm)",
                "Estimated Soil Moisture (m³/m³)",
                "Experimental Classification"
            ],

            days.map(day => [

                day.assessment_date,

                this.format(day.rainfall_7d_mm),

                this.format(day.rainfall_15d_mm),

                this.format(
                    day.estimated_soil_moisture_7d,
                    "", 3
                ),

                day.prediction_label

            ])

        );

        AssessmentCharts.renderLandslide(days);

    },


    // Render selected disaster assessment

    renderAssessment(result) {

        const data = result.assessment;

        if (!data) {

            throw new Error(
                "Assessment data is unavailable."
            );

        }

        this.renderSummary(result);

        switch (result.disaster_type) {

            case "flood":
                this.renderFlood(data);
                break;

            case "earthquake":
                this.renderEarthquake(data);
                break;

            case "cyclone":
                this.renderCyclone(data);
                break;

            case "landslide":
                this.renderLandslide(data);
                break;

        }

        const fetched = new Date(result.generated_at);

        const timestamp = Number.isNaN(fetched.getTime())

            ? "Unavailable"

            : fetched.toLocaleString("en-IN", {
                timeZone: "Asia/Kolkata"
            }) + " IST";

        document.getElementById(
            "assessment-updated"
        ).textContent =
            `Assessment generated: ${timestamp}`;

    },


    // Request assessment from FastAPI

    async loadAssessment() {

        if (!AppState.location) {

            this.showError(
                "Please select a location first."
            );

            return;

        }

        this.reset();

        const version = this.requestVersion;

        const payload = {

            disaster_type: AppState.disaster,

            latitude: AppState.location.latitude,

            longitude: AppState.location.longitude,

            location_name: AppState.location.name,

            forecast_days: AppState.forecastDays

        };

        const button = document.getElementById(
            "analyze-button"
        );

        const loading = document.getElementById(
            "assessment-loading"
        );

        document.getElementById(
            "assessment-summary"
        ).replaceChildren();

        button.disabled = true;

        loading.hidden = false;

        try {

            const result = await API.getAssessment(
                payload
            );

            // Ignore results from outdated requests

            if (version !== this.requestVersion) {
                return;
            }

            if (result.status !== "success") {

                throw new Error(
                    "Assessment could not be completed."
                );

            }

            this.renderAssessment(result);

            AppState.assessment = result;

            document.dispatchEvent(

                new CustomEvent("assessmentLoaded", {

                    detail: result

                })

            );

            console.log(
                "Disaster assessment loaded:",
                result
            );

        } catch (error) {

            if (version !== this.requestVersion) {
                return;
            }

            this.reset();

            this.showError(error.message);

            console.error("Assessment error:", error);

        } finally {

            if (version === this.requestVersion) {

                button.disabled = false;

                loading.hidden = true;

            }

        }

    },


    // Display errors

    showError(message) {

        const element = document.getElementById(
            "assessment-error"
        );

        element.textContent = message;

        element.hidden = false;

    },


    // Initialize disaster controls

    initialize() {

        document.querySelectorAll(
            ".disaster-card"
        ).forEach(card => {

            card.addEventListener("click", () => {

                this.selectDisaster(
                    card.dataset.disaster
                );

            });

        });

        document.getElementById(
            "analyze-button"
        ).addEventListener("click", () => {

            this.loadAssessment();

        });

        document.addEventListener(
            "locationChanged",
            () => {

                this.reset();

                this.updateChatContext();

            }
        );

        document.addEventListener(
            "forecastChanged",
            () => this.reset()
        );

        console.log(
            "Assessment service initialized."
        );

    }

};