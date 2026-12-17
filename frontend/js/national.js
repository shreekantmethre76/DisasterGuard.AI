
// DisasterGuard AI - National Monitoring Dashboard

const NationalService = {

    initialized: false,

    loading: false,

    refreshing: false,

    generatingAI: false,

    statusData: null,

    assessmentData: null,

    stateData: [],

    snapshotKey: null,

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
            .getElementById("national-ai-button")
            .addEventListener("click", () => {

                this.generateAI();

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
                !this.refreshing &&
                !this.generatingAI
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
            loading ? "loader-circle" :
                id === "national-ai-button"
                    ? "sparkles"
                    : "refresh-cw"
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

    updateAIButton() {

        document.getElementById(
            "national-ai-button"
        ).disabled = (

            this.generatingAI ||

            this.refreshing ||

            !this.assessmentData?.snapshot_available ||

            this.assessmentData?.is_stale === true

        );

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

            this.updateAIButton();

        } catch (error) {

            this.assessmentData = null;

            this.setStatus("unavailable");

            this.setText(
                "national-message",
                error.message
            );

            this.updateAIButton();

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

        const newKey = data.cached_at || null;

        if (
            this.snapshotKey !== newKey ||
            data.is_stale ||
            !data.snapshot_available
        ) {

            this.clearAI(
                data.is_stale
                    ? "Refresh the expired snapshot before generating an AI summary."
                    : "Generate an AI summary of the available national assessment."
            );

        }

        this.snapshotKey = newKey;

        this.setText(
            "national-last-update",
            this.formatDate(data.cached_at)
        );

        this.setText(
            "national-snapshot-status",
            this.formatStatus(data.snapshot_status)
        );

        this.setStatus(

            data.is_stale
                ? "stale"
                : data.status || "unavailable"

        );

        if (!data.snapshot_available) {

            this.setText(
                "national-message",
                "No saved national assessment is available. " +
                "Use Refresh National Data to retrieve information."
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

        if (
            this.refreshing ||
            this.loading ||
            this.generatingAI
        ) return;

        const confirmed = window.confirm(

            "Refresh national disaster information?\n\n" +

            "This may contact weather and disaster APIs " +

            "and take several minutes. Existing cached " +

            "data will be reused where possible."

        );

        if (!confirmed) return;

        this.refreshing = true;

        this.updateAIButton();

        this.setButtonLoading(

            "national-refresh",

            true,

            "Refreshing national data..."

        );

        this.setStatus("busy");

        this.setText(
            "national-message",
            "National refresh in progress. " +
            "Please wait while the backend processes the assessment."
        );

        try {

            const result =
                await API.refreshNational(
                    true,
                    true
                );

            await this.load();

            if (
                result.status === "failed" ||
                result.status === "unavailable"
            ) {

                this.setText(
                    "national-message",
                    result.message ||
                    "Refresh failed. Saved information may be outdated."
                );

            } else if (result.status === "busy") {

                this.setText(
                    "national-message",
                    "A national refresh is already running."
                );

            }

        } catch (error) {

            this.setText(
                "national-message",
                error.message
            );

        } finally {

            this.refreshing = false;

            this.setButtonLoading(

                "national-refresh",

                false,

                "Refresh National Data"

            );

            this.updateAIButton();

        }

    },

    // ==========================================
    // SAFE AI MARKDOWN DISPLAY
    // ==========================================

    appendFormattedText(element, text) {

        const parts = String(text).split(
            /(\*\*[^*]+\*\*)/g
        );

        for (const part of parts) {

            if (
                part.startsWith("**") &&
                part.endsWith("**")
            ) {

                const strong =
                    document.createElement("strong");

                strong.textContent =
                    part.slice(2, -2);

                element.append(strong);

            } else {

                element.append(
                    document.createTextNode(part)
                );

            }

        }

    },

    renderAIAnswer(answer) {

        const container =
            document.getElementById(
                "national-ai-answer"
            );

        container.replaceChildren();

        let list = null;

        for (const rawLine of answer.split("\n")) {

            const line = rawLine.trim();

            if (!line) {

                list = null;

                continue;

            }

            if (/^#{1,6}\s/.test(line)) {

                list = null;

                const heading =
                    document.createElement("h4");

                this.appendFormattedText(
                    heading,
                    line.replace(/^#{1,6}\s+/, "")
                );

                container.append(heading);

            } else if (/^[-*]\s/.test(line)) {

                if (!list) {

                    list = document.createElement("ul");

                    container.append(list);

                }

                const item =
                    document.createElement("li");

                this.appendFormattedText(
                    item,
                    line.replace(/^[-*]\s+/, "")
                );

                list.append(item);

            } else {

                list = null;

                const paragraph =
                    document.createElement("p");

                this.appendFormattedText(
                    paragraph,
                    line
                );

                container.append(paragraph);

            }

        }

    },

    clearAI(message) {

        this.setText(
            "national-ai-answer",
            message
        );

        this.setText(
            "national-ai-meta",
            ""
        );

    },

    // ==========================================
    // GEMINI NATIONAL SUMMARY
    // ==========================================

    async generateAI() {

        if (
            this.generatingAI ||
            this.refreshing ||
            !this.assessmentData?.snapshot_available ||
            this.assessmentData?.is_stale
        ) return;

        this.generatingAI = true;

        const expectedSnapshot = this.snapshotKey;

        this.setButtonLoading(

            "national-ai-button",

            true,

            "Generating AI summary..."

        );

        this.clearAI(
            "Gemini is analyzing the saved national assessment..."
        );

        try {

            const result =
                await API.generateNationalAI(false);

            if (result.status !== "success") {

                throw new Error(

                    result.message ||
                    "AI summary is unavailable."

                );

            }

            const latest =
                await API.getNationalAssessment();

            this.assessmentData = latest;

            if (

                latest.is_stale ||

                latest.cached_at !== expectedSnapshot ||

                result.snapshot_cached_at !== latest.cached_at

            ) {

                this.renderAssessment(latest);

                throw new Error(

                    "The national snapshot changed or expired. " +

                    "Generate the summary again."

                );

            }

            this.renderAIAnswer(result.answer);

            this.setText(
                "national-ai-meta",

                `Model: ${result.model} | ${
                    result.retrieval_status === "cached"
                        ? "Cached summary"
                        : "Generated summary"
                } | ${
                    this.formatDate(result.generated_at)
                }`
            );

        } catch (error) {

            this.clearAI(error.message);

        } finally {

            this.generatingAI = false;

            this.setButtonLoading(

                "national-ai-button",

                false,

                "Generate AI Summary"

            );

            this.updateAIButton();

        }

    }

};
