
// DisasterGuard AI - Configuration

const CONFIG = {

    API_BASE_URL: window.location.origin,

    ENDPOINTS: {

        HEALTH: "/health",

        MODELS: "/api/models",

        WEATHER: "/api/weather",

        ASSESSMENT: "/api/assessment",

        RAG: "/api/rag/ask",

        INTELLIGENT: "/api/intelligent/ask",

        NATIONAL_STATUS: "/api/national/status",

        NATIONAL_LOCATIONS: "/api/national/locations",

        NATIONAL_ASSESSMENT: "/api/national/assessment",

        NATIONAL_MAP: "/api/national/map",

        NATIONAL_STATES: "/api/national/states",

        NATIONAL_REFRESH: "/api/national/refresh",

        NATIONAL_AI: "/api/national/ai-summary"

    },

    GEOCODING_URL:
        "https://geocoding-api.open-meteo.com/v1/search",

    DEFAULT_FORECAST_DAYS: 7,

    DEFAULT_DISASTER: "flood",

    MAX_HISTORY_MESSAGES: 6,

    REQUEST_TIMEOUT: 240000,

    NATIONAL_REFRESH_TIMEOUT: 1800000,

    NATIONAL_POLL_INTERVAL: 60000,

    DISASTERS: {

        flood: {
            name: "Flood",
            icon: "waves",
            color: "#38bdf8"
        },

        earthquake: {
            name: "Earthquake",
            icon: "activity",
            color: "#fbbf24"
        },

        cyclone: {
            name: "Cyclone",
            icon: "wind",
            color: "#a78bfa"
        },

        landslide: {
            name: "Landslide",
            icon: "mountain",
            color: "#fb923c"
        }

    }

};
