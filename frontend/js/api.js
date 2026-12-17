// DisasterGuard AI - API Service

const API = {

    async request(endpoint, options = {}) {

        const controller = new AbortController();

        const {
            timeoutMs = CONFIG.REQUEST_TIMEOUT,
            ...fetchOptions
        } = options;

        const timeout = setTimeout(
            () => controller.abort(),
            timeoutMs
        );

        try {

            const response = await fetch(
                `${CONFIG.API_BASE_URL}${endpoint}`,
                {
                    ...fetchOptions,

                    headers: {
                        "Content-Type": "application/json",
                        ...fetchOptions.headers
                    },

                    signal: controller.signal
                }
            );

            const data = await response.json().catch(() => ({}));

            if (!response.ok) {

                const message =
                    typeof data.detail === "string"
                        ? data.detail
                        : `Request failed (${response.status})`;

                const error = new Error(message);
                error.status = response.status;
                error.retryAfter = Number(response.headers.get("Retry-After")) || 0;
                throw error;

            }

            return data;

        } catch (error) {

            if (error.name === "AbortError") {

                throw new Error(
                    "Request timed out. The server may still be processing it."
                );

            }

            if (error instanceof TypeError) {

                throw new Error(
                    "Unable to connect to the backend."
                );

            }

            throw error;

        } finally {

            clearTimeout(timeout);

        }

    },

    async getHealth() {

        return this.request(
            CONFIG.ENDPOINTS.HEALTH
        );

    },

    async getModels() {

        return this.request(
            CONFIG.ENDPOINTS.MODELS
        );

    },

    async getWeather(
        latitude,
        longitude,
        forecastDays = 7
    ) {

        const params = new URLSearchParams({

            latitude: latitude,

            longitude: longitude,

            forecast_days: forecastDays

        });

        return this.request(
            `${CONFIG.ENDPOINTS.WEATHER}?${params}`
        );

    },

    async getAssessment(payload) {

        return this.request(
            CONFIG.ENDPOINTS.ASSESSMENT,
            {
                method: "POST",
                body: JSON.stringify(payload)
            }
        );

    },

    async askAssistant(payload) {

        return this.request(
            CONFIG.ENDPOINTS.INTELLIGENT,
            {
                method: "POST",
                body: JSON.stringify(payload)
            }
        );

    },

    async askGeneralQuestion(payload) {

        return this.request(
            CONFIG.ENDPOINTS.RAG,
            {
                method: "POST",
                body: JSON.stringify(payload)
            }
        );

    },

    // ==========================================
    // NATIONAL MONITORING
    // ==========================================

    async getNationalStatus() {

        return this.request(
            CONFIG.ENDPOINTS.NATIONAL_STATUS
        );

    },

    async getNationalLocations(
        state = "",
        search = ""
    ) {

        const params = new URLSearchParams();

        if (state) params.set("state", state);

        if (search) params.set("search", search);

        return this.request(
            `${CONFIG.ENDPOINTS.NATIONAL_LOCATIONS}?${params}`
        );

    },

    async getNationalAssessment(
        includeDetails = false
    ) {

        const params = new URLSearchParams({

            include_details: includeDetails

        });

        return this.request(
            `${CONFIG.ENDPOINTS.NATIONAL_ASSESSMENT}?${params}`
        );

    },

    async getNationalMap(
        includeMonitoringPoints = true,
        state = ""
    ) {

        const params = new URLSearchParams({

            include_monitoring_points:
                includeMonitoringPoints

        });

        if (state) params.set("state", state);

        return this.request(
            `${CONFIG.ENDPOINTS.NATIONAL_MAP}?${params}`
        );

    },

    async getNationalStates() {

        return this.request(
            CONFIG.ENDPOINTS.NATIONAL_STATES
        );

    },

    async refreshNational(
        allowLiveFetch = false,
        force = false
    ) {

        return this.request(

            CONFIG.ENDPOINTS.NATIONAL_REFRESH,

            {

                method: "POST",

                timeoutMs:
                    CONFIG.NATIONAL_REFRESH_TIMEOUT,

                body: JSON.stringify({

                    allow_live_fetch: allowLiveFetch,

                    force: force

                })

            }

        );

    },

    async generateNationalAI(force = false) {

        return this.request(

            CONFIG.ENDPOINTS.NATIONAL_AI,

            {

                method: "POST",

                body: JSON.stringify({

                    force: force

                })

            }

        );

    }

};
