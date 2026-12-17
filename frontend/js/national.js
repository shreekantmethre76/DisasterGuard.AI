
// DisasterGuard AI - National Monitoring Dashboard

const NationalService = {

    initialized: false,

    loading: false,

    refreshing: false,


    statusData: null,

    assessmentData: null,

    stateData: [],


    pollTimer: null,

    // ==========================================
    // INITIALIZATION
    // ==========================================

    initialize() {

        if (this.initialized) return;

        this.initialized = true;

        document
            .getElementById("national-refresh")
            .addEventListener("click", () => {

                this.refresh();

            });



        document
            .getElementById("national-state-search")
            .addEventListener("input", event => {

                this.renderStates(event.target.value);

            });

        this.load();

        // Poll saved backend information only.
        // This does not request external weather data.

        this.pollTimer = setInterval(() => {

            if (
                !document.hidden &&
                !this.refreshing
            ) {

                this.load();

            }

        }, CONFIG.NATIONAL_POLL_INTERVAL);

    },

    // ==========================================
    // DISPLAY HELPERS
    // ==========================================

    setText(id, value) {

        const element = document.getElementById(id);

        if (element) {

            element.textContent =
                value === null ||
                value === undefined
                    ? "--"
                    : String(value);

        }

    },

    formatNumber(value, suffix = "") {

        if (
            value === null ||
            value === undefined ||
            !Number.isFinite(Number(value))
        ) {

            return "--";

        }

        return Number(value).toLocaleString("en-IN") +
            suffix;

    },

    formatDate(value) {

        if (!value) return "--";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {

            return "--";

        }

        return date.toLocaleString("en-IN", {

            day: "numeric",

            month: "short",

            year: "numeric",

            hour: "2-digit",

            minute: "2-digit",

            timeZone: "Asia/Kolkata"

        }) + " IST";

    },

    formatStatus(status) {

        const labels = {

            success: "Available",

            partial: "Partial",

            unavailable: "Unavailable",

            failed: "Failed",

            busy: "Processing",

            fresh: "Fresh snapshot",

            stale: "Stale snapshot",

            missing: "No snapshot",

            no_screening_candidates:
                "No screening candidates",

            no_regional_cyclones:
                "No regional cyclones reported"

        };

        return labels[status] ||
            status ||
            "Unavailable";

    },

    setStatus(status) {

        const element =
            document.getElementById("national-status");

        element.textContent =
            this.formatStatus(status);

        element.dataset.status = status;

    },

    setButtonLoading(id, loading, label) {

        const button = document.getElementById(id);

        button.disabled = loading;

        button.replaceChildren();

        const icon = document.createElement("i");

        icon.setAttribute(
            "data-lucide",
            loading ? "loader-circle" : "refresh-cw"
        );

        if (loading) {

            icon.classList.add("national-spinning");

        }

        button.append(
            icon,
            document.createTextNode(label)
        );

        if (window.lucide) {

            lucide.createIcons();

        }

    },


    // ==========================================
    // LOAD SAVED NATIONAL DATA
    // ==========================================

    async load() {

        if (this.loading) return;

        this.loading = true;

        try {

            const results = await Promise.allSettled([

                API.getNationalStatus(),

                API.getNationalAssessment(),

                API.getNationalStates()

            ]);

            const [
                statusResult,
                assessmentResult,
                statesResult
            ] = results;

            if (statusResult.status === "fulfilled") {

                this.statusData = statusResult.value;

                this.renderStatus(this.statusData);

            } else {

                this.setText(
                    "national-next-update",
                    "Unavailable"
                );

            }

            if (
                assessmentResult.status === "fulfilled"
            ) {

                this.assessmentData =
                    assessmentResult.value;

                this.renderAssessment(
                    this.assessmentData
                );

            } else {

                this.assessmentData = null;

                this.setStatus("unavailable");

                this.setText(
                    "national-message",
                    "Unable to retrieve national assessment. " +
                    "Previously displayed information may be outdated."
                );

            }

            if (statesResult.status === "fulfilled") {

                this.stateData =
                    statesResult.value.states || [];

                this.renderStates(

                    document.getElementById(
                        "national-state-search"
                    ).value

                );

            } else {

                this.stateData = [];

                this.renderStates();

            }


        } catch (error) {

            this.assessmentData = null;

            this.setStatus("unavailable");

            this.setText(
                "national-message",
                error.message
            );


        } finally {

            this.loading = false;

        }

    },

    // ==========================================
    // SCHEDULER AND CONFIGURATION
    // ==========================================

    renderStatus(data) {

        const configuration =
            data.configuration || {};

        const scheduler =
            data.scheduler || {};

        const refresh =
            data.refresh || {};

        this.setText(
            "national-total-points",
            this.formatNumber(
                configuration.configured_monitoring_points
            )
        );

        this.setText(
            "national-total-states",
            this.formatNumber(
                configuration.configured_states_and_territories
            )
        );

        this.setText(
            "national-next-update",

            !scheduler.enabled
                ? "Automatic refresh disabled"
                : scheduler.next_run_at
                    ? this.formatDate(
                        scheduler.next_run_at
                    )
                    : "Not scheduled"
        );

        this.setText(
            "national-forecast-days",
            this.formatNumber(
                refresh.forecast_days,
                " days"
            )
        );

    },

    // ==========================================
    // NATIONAL ASSESSMENT
    // ==========================================

    renderAssessment(data) {

        const assessment = data.assessment || {};

        const summary = assessment.summary || {};

        const services = assessment.services || {};

        const serviceStatus =
            assessment.service_status || {};


        this.setText(
            "national-last-update",
            this.formatDate(data.cached_at)
        );

        this.setText(
            "national-snapshot-status",
            this.formatStatus(data.snapshot_status)
        );

        this.setStatus(

            !data.snapshot_available &&
            this.statusData?.refresh?.refresh_in_progress
                ? "busy"
                : data.is_stale
                    ? "stale"
                    : data.status || "unavailable"

        );

        if (!data.snapshot_available) {

            this.setText(
                "national-message",
                this.statusData?.refresh?.refresh_in_progress
                    ? "Collecting national weather and disaster data. "
                      + "The dashboard will update automatically."
                    : "Waiting for the first automatic national assessment."
            );

        } else if (data.is_stale) {

            this.setText(
                "national-message",
                "This saved assessment has expired. " +
                "Displayed counts are historical snapshot values, " +
                "not verified current conditions."
            );

        } else if (data.status === "partial") {

            const incomplete = (
                assessment.incomplete_services || []
            ).join(", ");

            this.setText(
                "national-message",
                "Partial assessment. Incomplete services: " +
                (incomplete || "See individual service status") +
                ". Snapshot freshness does not guarantee " +
                "all provider data is current."
            );

        } else {

            this.setText(
                "national-message",
                "Saved national assessment available. " +
                "Provider freshness and forecast accuracy " +
                "are not independently verified."
            );

        }

        this.setText(
            "national-coverage",
            this.formatNumber(
                summary.weather_coverage_percentage,
                "%"
            )
        );

        this.setText(
            "national-coverage-detail",
            `${this.formatNumber(
                summary.districts_with_weather
            )} of ${this.formatNumber(
                summary.configured_districts
            )} configured points`
        );

        if (assessment.forecast_days != null) {

            this.setText(
                "national-forecast-days",
                `${assessment.forecast_days} days`
            );

        }

        const disasters = [

            ["flood", "flood_associated_locations"],

            ["earthquake", "earthquakes_recorded"],

            ["cyclone", "current_regional_cyclones"],

            ["landslide", "landslide_associated_locations"]

        ];

        for (const [name, field] of disasters) {

            this.setText(
                `national-${name}-count`,
                this.formatNumber(summary[field])
            );

            this.setText(
                `national-${name}-status`,
                this.formatStatus(serviceStatus[name])
            );

        }

        const floodSummary =
            services.flood?.summary || {};

        this.setText(
            "national-flood-detail",

            `Screened candidates: ${
                this.formatNumber(
                    summary.flood_screening_candidates
                )
            } | Assessed: ${
                this.formatNumber(
                    summary.flood_locations_assessed
                )
            } | Daily predictions: ${
                this.formatNumber(
                    floodSummary.daily_predictions_generated
                )
            }`
        );

        this.setText(
            "national-earthquake-detail",

            `Last 24 hours at assessment: ${
                this.formatNumber(
                    summary.earthquakes_last_24_hours
                )
            } | Maximum magnitude: ${
                this.formatNumber(
                    summary.maximum_recorded_magnitude
                )
            }. No future prediction.`
        );

        this.setText(
            "national-cyclone-detail",

            `Potentially exposed district points: ${
                this.formatNumber(
                    summary.cyclone_potentially_exposed_districts
                )
            }`
        );

        this.setText(
            "national-landslide-detail",

            `Screened candidates: ${
                this.formatNumber(
                    summary.landslide_screening_candidates
                )
            } | Assessed: ${
                this.formatNumber(
                    summary.landslide_locations_assessed
                )
            }`
        );

        this.setText(
            "national-wind-count",
            this.formatNumber(
                summary.strong_wind_candidates
            )
        );

        this.setText(
            "national-map-info",

            `${this.formatNumber(
                this.statusData?.configuration
                    ?.configured_monitoring_points
            )} configured monitoring points | ${
                this.formatNumber(
                    assessment.map_point_count
                )
            } disaster and weather markers`
        );

        document.dispatchEvent(

            new CustomEvent(
                "nationalAssessmentLoaded",
                {
                    detail: data
                }
            )

        );

    },

    // ==========================================
    // STATE-WISE COVERAGE
    // ==========================================

    renderStates(search = "") {

        const tbody =
            document.getElementById(
                "national-state-table"
            );

        tbody.replaceChildren();

        const query =
            search.trim().toLowerCase();

        const records = this.stateData.filter(

            item => String(item.state)
                .toLowerCase()
                .includes(query)

        );

        if (!records.length) {

            const row = document.createElement("tr");

            const cell = document.createElement("td");

            cell.colSpan = 4;

            cell.textContent = this.stateData.length
                ? "No matching states."
                : "State coverage unavailable.";

            row.append(cell);

            tbody.append(row);

            return;

        }

        for (const record of records) {

            const row = document.createElement("tr");

            const values = [

                record.state,

                this.formatNumber(
                    record.configured_monitoring_points
                ),

                this.formatNumber(
                    record.points_with_weather
                ),

                this.formatNumber(
                    record.weather_coverage_percentage,
                    "%"
                )

            ];

            for (const value of values) {

                const cell =
                    document.createElement("td");

                cell.textContent = value;

                row.append(cell);

            }

            tbody.append(row);

        }

    },

    // ==========================================
    // MANUAL REFRESH
    // ==========================================

    async refresh() {

        if (this.refreshing || this.loading) return;

        this.refreshing = true;

        this.setButtonLoading(
            "national-refresh",
            true,
            "Loading latest data..."
        );

        try {

            await this.load();

        } catch (error) {

            this.setText(
                "national-message",
                "Unable to load national data. Please try again."
            );

        } finally {

            this.refreshing = false;

            this.setButtonLoading(
                "national-refresh",
                false,
                "Refresh National Data"
            );

        }

    }

};
