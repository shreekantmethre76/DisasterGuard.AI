
// DisasterGuard AI - National Interactive Map

const NationalMapService = {

    map: null,

    initialized: false,

    loading: false,

    reloadPending: false,

    monitoringPoints: [],

    disasterPoints: [],

    layers: {},

    snapshotKey: null,

    snapshotStatus: null,

    hasLoaded: false,

    colors: {

        monitoring: "#22d3ee",

        flood: "#2563eb",

        earthquake: "#eab308",

        cyclone: "#a855f7",

        landslide: "#f97316",

        strong_wind: "#ef4444"

    },

    symbols: {

        flood: "F",

        earthquake: "E",

        cyclone: "C",

        landslide: "L",

        strong_wind: "W"

    },

    labels: {

        flood: "Experimental Flood Outlook",

        earthquake: "Recorded Earthquake",

        cyclone: "Cyclone Report / Potential Exposure",

        landslide: "Experimental Landslide Outlook",

        strong_wind: "Strong Wind Screening"

    },


    // ==========================================
    // INITIALIZATION
    // ==========================================

    initialize() {

        if (this.initialized) return;

        const container =
            document.getElementById("national-map");

        if (!container) return;

        if (typeof L === "undefined") {

            this.setStatus(
                "Leaflet library is unavailable."
            );

            return;

        }

        this.initialized = true;

        this.map = L.map("national-map", {

            center: [22.5, 79.0],

            zoom: 5,

            minZoom: 3,

            maxZoom: 18,

            scrollWheelZoom: false

        });

        L.tileLayer(

            "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",

            {

                maxZoom: 19,

                attribution:
                    "&copy; OpenStreetMap contributors"

            }

        ).addTo(this.map);

        this.createLayers();

        this.initializeControls();

        this.load();

        document.addEventListener(

            "nationalAssessmentLoaded",

            event => {

                const data = event.detail || {};

                const newKey = data.cached_at || null;

                if (

                    !this.hasLoaded ||

                    newKey !== this.snapshotKey ||

                    data.snapshot_status !==
                        this.snapshotStatus

                ) {

                    this.load();

                }

            }

        );

        setTimeout(() => {

            this.map.invalidateSize();

        }, 350);

    },


    // ==========================================
    // MAP LAYERS
    // ==========================================

    createLayers() {

        if (typeof L.markerClusterGroup === "function") {

            this.layers.monitoring =
                L.markerClusterGroup({

                    maxClusterRadius: 45,

                    showCoverageOnHover: false,

                    spiderfyOnMaxZoom: true,

                    zoomToBoundsOnClick: true,

                    iconCreateFunction: cluster => {

                        return L.divIcon({

                            html: `
                                <div class="national-cluster-circle">
                                    ${cluster.getChildCount()}
                                </div>
                            `,

                            className:
                                "national-cluster-icon",

                            iconSize: [42, 42]

                        });

                    }

                });

        } else {

            // Fallback if the clustering CDN fails.

            this.layers.monitoring =
                L.layerGroup();

            console.warn(
                "Marker clustering unavailable."
            );

        }

        for (const type of Object.keys(this.labels)) {

            this.layers[type] = L.layerGroup();

        }

        for (const layer of Object.values(this.layers)) {

            layer.addTo(this.map);

        }

    },


    // ==========================================
    // MAP CONTROLS
    // ==========================================

    initializeControls() {

        document.getElementById(
            "national-map-state"
        ).addEventListener("change", () => {

            this.renderMarkers(true);

        });

        document.getElementById(
            "national-map-search"
        ).addEventListener("input", () => {

            this.renderMarkers(true);

        });

        document.getElementById(
            "national-map-reset"
        ).addEventListener("click", () => {

            this.resetMap();

        });

        document.querySelectorAll(
            "[data-national-layer]"
        ).forEach(input => {

            input.addEventListener("change", () => {

                const type =
                    input.dataset.nationalLayer;

                const layer = this.layers[type];

                if (!layer) return;

                if (input.checked) {

                    this.map.addLayer(layer);

                } else {

                    this.map.removeLayer(layer);

                }

                this.updateVisibleCount();

            });

        });

    },


    // ==========================================
    // LOAD SAVED MAP DATA
    // ==========================================

    async load() {

        if (this.loading) {

            this.reloadPending = true;

            return;

        }

        this.loading = true;

        this.setStatus("Loading saved map data...");

        try {

            const result =
                await API.getNationalMap(true);

            this.monitoringPoints =
                result.monitoring_points || [];

            this.disasterPoints =
                result.disaster_points || [];

            this.snapshotKey =
                result.snapshot_cached_at || null;

            this.snapshotStatus =
                result.snapshot_status || "missing";

            this.hasLoaded = true;

            this.populateStates();

            this.renderMarkers(false);

            this.setText(

                "national-map-info",

                `${this.monitoringPoints.length} configured monitoring points | ` +

                `${this.disasterPoints.length} saved disaster and weather markers`

            );

            this.updateVisibleCount();

        } catch (error) {

            this.setStatus(

                "Map data unavailable. Previously loaded markers may be outdated. " +

                error.message

            );

        } finally {

            this.loading = false;

            if (this.reloadPending) {

                this.reloadPending = false;

                this.load();

            }

        }

    },


    // ==========================================
    // STATE FILTER
    // ==========================================

    populateStates() {

        const select =
            document.getElementById(
                "national-map-state"
            );

        const previousValue = select.value;

        const states = [

            ...new Set(

                this.monitoringPoints

                    .map(point => point.state)

                    .filter(Boolean)

            )

        ].sort((a, b) => a.localeCompare(b));

        select.replaceChildren();

        const allOption =
            document.createElement("option");

        allOption.value = "";

        allOption.textContent = "All States & UTs";

        select.append(allOption);

        for (const state of states) {

            const option =
                document.createElement("option");

            option.value = state;

            option.textContent = state;

            select.append(option);

        }

        if (states.includes(previousValue)) {

            select.value = previousValue;

        }

    },


    // ==========================================
    // VALIDATION AND FILTERING
    // ==========================================

    getCoordinates(point) {

        if (

            point.latitude == null ||

            point.longitude == null ||

            point.latitude === "" ||

            point.longitude === ""

        ) return null;

        const latitude = Number(point.latitude);

        const longitude = Number(point.longitude);

        if (

            !Number.isFinite(latitude) ||

            !Number.isFinite(longitude) ||

            latitude < -90 ||

            latitude > 90 ||

            longitude < -180 ||

            longitude > 180

        ) return null;

        return [latitude, longitude];

    },

    getFilters() {

        return {

            state: document.getElementById(
                "national-map-state"
            ).value,

            search: document.getElementById(
                "national-map-search"
            ).value.trim().toLowerCase()

        };

    },

    matchesFilters(point, filters, regional = false) {

        if (filters.state) {

            if (

                point.state &&

                point.state !== filters.state

            ) return false;

            if (!point.state && !regional) {

                return false;

            }

        }

        if (filters.search) {

            const text = [

                point.location_name,

                point.name,

                point.place,

                point.title,

                point.label,

                point.state,

                point.location_id,

                point.cyclone_name,

                point.event_name

            ]

                .filter(Boolean)

                .join(" ")

                .toLowerCase();

            if (!text.includes(filters.search)) {

                return false;

            }

        }

        return true;

    },

    getDisasterType(point) {

        const type = String(

            point.disaster_type ||

            point.disaster ||

            point.type ||

            ""

        ).toLowerCase().replace(/[\s-]+/g, "_");

        if (Object.hasOwn(this.labels, type)) {

            return type;

        }

        if (type === "wind") {

            return "strong_wind";

        }

        return null;

    },


    // ==========================================
    // MARKER ICONS
    // ==========================================

    createMonitoringIcon(weatherAvailable) {

        const color = weatherAvailable

            ? this.colors.monitoring

            : "#64748b";

        return L.divIcon({

            className: "national-marker-icon",

            html: `
                <span class="national-marker-circle"
                      style="background:${color}">
                </span>
            `,

            iconSize: [14, 14],

            iconAnchor: [7, 7]

        });

    },

    createDisasterIcon(type) {

        return L.divIcon({

            className: "national-marker-icon",

            html: `
                <span class="national-disaster-marker"
                      style="background:${this.colors[type]}">
                    ${this.symbols[type]}
                </span>
            `,

            iconSize: [28, 28],

            iconAnchor: [14, 14]

        });

    },


    // ==========================================
    // SAFE POPUP HELPERS
    // ==========================================

    formatValue(value, unit = "") {

        if (value === null || value === undefined) {

            return "Unavailable";

        }

        return `${value}${unit}`;

    },

    addPopupRow(container, label, value) {

        const row = document.createElement("p");

        const strong = document.createElement("strong");

        strong.textContent = `${label}: `;

        row.append(

            strong,

            document.createTextNode(
                this.formatValue(value)
            )

        );

        container.append(row);

    },

    createPopup(title) {

        const container =
            document.createElement("div");

        container.className = "national-popup";

        const heading =
            document.createElement("h4");

        heading.textContent = title;

        container.append(heading);

        return container;

    },

    addPopupNote(container, message) {

        const note = document.createElement("p");

        note.className = "national-popup-note";

        note.textContent = message;

        container.append(note);

    },


    // ==========================================
    // MONITORING POINT POPUP
    // ==========================================


    createMonitoringPopup(point) {

        const popup = this.createPopup(
            point.location_name || "Monitoring Location"
        );

        this.addPopupRow(
            popup,
            "State / UT",
            point.state
        );

        this.addPopupRow(
            popup,
            "Coordinates",
            `${Number(point.latitude).toFixed(4)}, ` +
            `${Number(point.longitude).toFixed(4)}`
        );

        const weatherContainer =
            document.createElement("div");

        weatherContainer.className =
            "district-live-weather";

        popup.append(weatherContainer);

        const status = document.createElement("p");

        status.className = "district-weather-status";

        popup.append(status);

        const refreshButton =
            document.createElement("button");

        refreshButton.type = "button";

        refreshButton.className =
            "district-weather-refresh";

        refreshButton.textContent =
            "Refresh Local Weather";

        popup.append(refreshButton);

        const renderWeather = (
            current,
            summary,
            fetchedAt,
            saved = false
        ) => {

            weatherContainer.replaceChildren();

            this.addPopupRow(
                weatherContainer,
                saved ? "Saved temperature" : "Temperature",
                this.formatValue(
                    current.temperature_2m, " °C"
                )
            );

            this.addPopupRow(
                weatherContainer,
                saved ? "Saved humidity" : "Humidity",
                this.formatValue(
                    current.relative_humidity_2m, "%"
                )
            );

            this.addPopupRow(
                weatherContainer,
                "Wind speed",
                this.formatValue(
                    current.wind_speed_10m, " km/h"
                )
            );

            this.addPopupRow(
                weatherContainer,
                "Forecast total rainfall",
                this.formatValue(
                    summary.total_rainfall_mm ??
                    summary.total_forecast_rainfall_mm,
                    " mm"
                )
            );

            this.addPopupRow(
                weatherContainer,
                "Maximum daily rainfall",
                this.formatValue(
                    summary.maximum_daily_rainfall_mm,
                    " mm"
                )
            );

            this.addPopupRow(
                weatherContainer,
                "Maximum forecast wind gust",
                this.formatValue(
                    summary.maximum_wind_gusts_kmh,
                    " km/h"
                )
            );

            this.addPopupRow(
                weatherContainer,
                "Weather fetched",
                fetchedAt
                    ? NationalService.formatDate(fetchedAt)
                    : "Unavailable"
            );

        };

        if (point.weather_available) {

            renderWeather(
                point.current_weather || {},
                point.weather_summary || {},
                point.weather_fetched_at,
                true
            );

            status.textContent =
                "Showing saved national weather.";

        } else {

            status.textContent =
                "No saved weather available.";

        }

        let loading = false;
        let hasLocalWeather = false;

        const loadWeather = async () => {

            if (loading) return;

            loading = true;

            refreshButton.disabled = true;

            status.textContent =
                "Fetching local weather...";

            const controller = new AbortController();

            const timeout = setTimeout(
                () => controller.abort(),
                45000
            );

            try {

                const params = new URLSearchParams({
                    latitude: point.latitude,
                    longitude: point.longitude,
                    forecast_days: 7
                });

                const response = await fetch(
                    `/api/weather?${params}`,
                    { signal: controller.signal }
                );

                if (!response.ok) {

                    throw new Error(
                        `Weather request failed: ${response.status}`
                    );

                }

                const data = await response.json();

                if (data.status !== "success") {

                    throw new Error("Weather unavailable");

                }

                renderWeather(
                    data.current_weather || {},
                    data.summary || {},
                    data.fetched_at
                );

                hasLocalWeather = true;

                status.textContent = data.cached
                    ? "Local weather from 5-minute cache."
                    : "Latest weather retrieved.";

            } catch (error) {

                console.warn(
                    "District weather unavailable:",
                    error
                );

                status.textContent = hasLocalWeather
                    ? "Refresh failed. Showing previous local weather."
                    : point.weather_available
                        ? "Local weather unavailable. Showing saved data."
                        : "Weather temporarily unavailable.";

            } finally {

                clearTimeout(timeout);

                loading = false;

                refreshButton.disabled = false;

            }

        };

        refreshButton.addEventListener(
            "click",
            loadWeather
        );

        popup.loadLocalWeather = loadWeather;

        this.addPopupNote(
            popup,
            "Source: Open-Meteo. District representative " +
            "location. Local weather does not update the " +
            "national disaster assessment. Not an official warning."
        );

        return popup;

    },


    // ==========================================
    // DISASTER MARKER POPUP
    // ==========================================

    createDisasterPopup(point, type) {

        const popup = this.createPopup(

            point.location_name ||

            point.name ||

            point.place ||

            point.title ||

            point.cyclone_name ||

            point.label ||

            this.labels[type]

        );

        this.addPopupRow(

            popup,

            "Category",

            this.labels[type]

        );

        if (point.state) {

            this.addPopupRow(
                popup,
                "State / UT",
                point.state
            );

        }

        if (type === "earthquake") {

            this.addPopupRow(

                popup,

                "Recorded magnitude",

                point.magnitude

            );

            this.addPopupRow(

                popup,

                "Depth",

                this.formatValue(
                    point.depth_km,
                    " km"
                )

            );

            this.addPopupRow(

                popup,

                "Recorded time",

                NationalService.formatDate(
                    point.event_time
                )

            );

            this.addPopupRow(

                popup,

                "Source",

                point.source || "USGS"

            );

            this.addPopupNote(

                popup,

                "Recorded earthquake event. " +

                "Not a future earthquake prediction."

            );

        } else {

            const dates = point.flagged_dates;

            if (Array.isArray(dates) && dates.length) {

                this.addPopupRow(

                    popup,

                    "Flagged dates",

                    dates.join(", ")

                );

            } else if (point.date) {

                this.addPopupRow(
                    popup,
                    "Date",
                    point.date
                );

            }

            if (point.category) {

                this.addPopupRow(

                    popup,

                    "Marker type",

                    String(point.category)
                        .replaceAll("_", " ")

                );

            }

            if (point.description) {

                this.addPopupRow(

                    popup,

                    "Details",

                    point.description

                );

            }

            this.addPopupNote(

                popup,

                "Screening, reported cyclone information " +

                "or experimental assessment. " +

                "Does not confirm disaster impact."

            );

        }

        if (this.snapshotStatus === "stale") {

            this.addPopupNote(

                popup,

                "Warning: This marker belongs to an expired snapshot."

            );

        }

        return popup;

    },


    // ==========================================
    // RENDER ALL MAP MARKERS
    // ==========================================

    renderMarkers(fitMap = false) {

        if (!this.map) return;

        for (const layer of Object.values(this.layers)) {

            layer.clearLayers();

        }

        const filters = this.getFilters();

        const bounds = [];

        const monitoringMarkers = [];

        let skipped = 0;

        for (const point of this.monitoringPoints) {

            if (!this.matchesFilters(point, filters)) {

                continue;

            }

            const coordinates =
                this.getCoordinates(point);

            if (!coordinates) {

                skipped++;

                continue;

            }

            const marker = L.marker(coordinates, {

                icon: this.createMonitoringIcon(
                    point.weather_available
                ),

                title: point.location_name || "",

                zIndexOffset: 0

            });

            const monitoringPopup =
                this.createMonitoringPopup(point);

            marker.bindPopup(monitoringPopup);

            marker.on("popupopen", () => {

                monitoringPopup.loadLocalWeather();

            });

            monitoringMarkers.push(marker);

            if (this.map.hasLayer(this.layers.monitoring)) {

                bounds.push(coordinates);

            }

        }

        if (

            typeof this.layers.monitoring.addLayers

                === "function"

        ) {

            this.layers.monitoring.addLayers(
                monitoringMarkers
            );

        } else {

            for (const marker of monitoringMarkers) {

                this.layers.monitoring.addLayer(marker);

            }

        }

        for (const point of this.disasterPoints) {

            if (!this.matchesFilters(point, filters, true)) {

                continue;

            }

            const type =
                this.getDisasterType(point);

            const coordinates =
                this.getCoordinates(point);

            if (!type || !coordinates) {

                skipped++;

                continue;

            }

            const marker = L.marker(coordinates, {

                icon: this.createDisasterIcon(type),

                zIndexOffset: 1000

            });

            marker.bindPopup(

                this.createDisasterPopup(point, type)

            );

            this.layers[type].addLayer(marker);

            if (this.map.hasLayer(this.layers[type])) {

                bounds.push(coordinates);

            }

        }

        this.skippedMarkers = skipped;

        if (fitMap && bounds.length) {

            this.map.fitBounds(bounds, {

                padding: [35, 35],

                maxZoom: 9

            });

        }

        this.updateVisibleCount();

    },


    // ==========================================
    // MAP STATUS
    // ==========================================

    updateVisibleCount() {

        if (!this.map) return;

        let monitoringCount = 0;

        let disasterCount = 0;

        for (const [type, layer] of Object.entries(
            this.layers
        )) {

            if (!this.map.hasLayer(layer)) continue;

            const count = layer.getLayers().length;

            if (type === "monitoring") {

                monitoringCount = count;

            } else {

                disasterCount += count;

            }

        }

        let message =

            `${monitoringCount} monitoring points | ` +

            `${disasterCount} disaster/weather markers | ` +

            `Snapshot: ${this.snapshotStatus || "missing"}`;

        if (this.skippedMarkers) {

            message +=

                ` | ${this.skippedMarkers} unsupported or invalid markers skipped`;

        }

        if (this.snapshotStatus === "stale") {

            message += " — Saved information is outdated.";

        }

        this.setStatus(message);

    },

    setText(id, text) {

        const element =
            document.getElementById(id);

        if (element) {

            element.textContent = text;

        }

    },

    setStatus(message) {

        this.setText(
            "national-map-status",
            message
        );

    },


    // ==========================================
    // RESET MAP
    // ==========================================

    resetMap() {

        document.getElementById(
            "national-map-state"
        ).value = "";

        document.getElementById(
            "national-map-search"
        ).value = "";

        document.querySelectorAll(
            "[data-national-layer]"
        ).forEach(input => {

            input.checked = true;

            const layer =
                this.layers[input.dataset.nationalLayer];

            if (layer && !this.map.hasLayer(layer)) {

                this.map.addLayer(layer);

            }

        });

        this.renderMarkers(false);

        this.map.setView([22.5, 79.0], 5);

        this.map.invalidateSize();

    }

};


// Initialize after the HTML is loaded.

document.addEventListener(

    "DOMContentLoaded",

    () => {

        NationalMapService.initialize();

    }

);
