
// DisasterGuard AI - Interactive Disaster Map

const MapService = {

    map: null,

    locationMarker: null,

    disasterLayers: null,

    // ==========================================
    // INITIALIZE MAP
    // ==========================================

    initialize() {

        const container =
            document.getElementById("disaster-map");

        if (!container) {

            console.error("Map container not found.");

            return;

        }

        if (typeof L === "undefined") {

            container.textContent =
                "Map library is unavailable.";

            return;

        }

        if (this.map) return;

        // Default view: India

        this.map = L.map("disaster-map", {

    center: [20.5937, 78.9629],

    zoom: 5,

    minZoom: 2,

    maxZoom: 19,

    preferCanvas: true,

    scrollWheelZoom: false

});

        L.tileLayer(
            "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            {
                maxZoom: 19,

                attribution:
                    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            }
        ).addTo(this.map);

        this.disasterLayers =
            L.featureGroup().addTo(this.map);

        this.addLegend();

        // Select location by clicking on map.

        this.map.on("click", event => {

            const latitude =
                Number(event.latlng.lat.toFixed(6));

            const longitude =
                Number(event.latlng.lng.toFixed(6));

            LocationService.selectLocation({

                name: `${latitude}, ${longitude}`,

                latitude: latitude,

                longitude: longitude

            });

        });

        // Update selected location.

        document.addEventListener(
            "locationChanged",
            () => {

                this.clearDisasterLayers();

                this.updateLocation(AppState.location);

            }
        );

        // Clear old disaster information.

        document.addEventListener(
            "disasterChanged",
            () => this.clearDisasterLayers()
        );

        document.addEventListener(
            "forecastChanged",
            () => this.clearDisasterLayers()
        );

        document
            .getElementById("analyze-button")
            ?.addEventListener("click", () => {

                this.clearDisasterLayers();

            });

        // Display assessment results.

        document.addEventListener(
            "assessmentLoaded",
            event => {

                this.renderAssessment(event.detail);

            }
        );

        // Refresh map dimensions when navigating.

        document
            .querySelectorAll('a[href="#map-section"]')
            .forEach(link => {

                link.addEventListener("click", () => {

                    setTimeout(() => {

                        this.map.invalidateSize();

                    }, 250);

                });

            });

        if (typeof ResizeObserver !== "undefined") {

            this.resizeObserver =
                new ResizeObserver(() => {

                    this.map.invalidateSize();

                });

            this.resizeObserver.observe(container);

        }

        if (AppState.location) {

            this.updateLocation(AppState.location);

        }

        console.log("Interactive map initialized.");

    },

    // ==========================================
    // FORMAT VALUES
    // ==========================================

    format(value, decimals = 1, unit = "") {

        if (
            value === null ||
            value === undefined ||
            value === ""
        ) {

            return "Unavailable";

        }

        const number = Number(value);

        if (!Number.isFinite(number)) {

            return "Unavailable";

        }

        return `${number.toFixed(decimals)}${unit}`;

    },

    validCoordinates(latitude, longitude) {

        return (

            latitude !== null &&

            latitude !== undefined &&

            longitude !== null &&

            longitude !== undefined &&

            Number.isFinite(Number(latitude)) &&

            Number.isFinite(Number(longitude)) &&

            Number(latitude) >= -90 &&

            Number(latitude) <= 90 &&

            Number(longitude) >= -180 &&

            Number(longitude) <= 180

        );

    },

    // ==========================================
    // SAFE POPUP CONTENT
    // ==========================================

    createPopup(title, rows) {

        const container =
            document.createElement("div");

        container.className = "map-popup";

        const heading =
            document.createElement("h4");

        heading.textContent = title;

        container.appendChild(heading);

        rows.forEach(([label, value]) => {

            const row =
                document.createElement("p");

            const strong =
                document.createElement("strong");

            strong.textContent = `${label}: `;

            row.appendChild(strong);

            row.appendChild(
                document.createTextNode(
                    String(value ?? "Unavailable")
                )
            );

            container.appendChild(row);

        });

        return container;

    },

    // ==========================================
    // SELECTED LOCATION
    // ==========================================

    updateLocation(location) {

        if (!this.map || !location) return;

        const latitude = location.latitude;

        const longitude = location.longitude;

        if (!this.validCoordinates(
            latitude,
            longitude
        )) return;

        if (this.locationMarker) {

            this.locationMarker.remove();

        }

        this.locationMarker = L.circleMarker(
            [latitude, longitude],
            {

                radius: 10,

                color: "#ffffff",

                weight: 3,

                fillColor: "#06b6d4",

                fillOpacity: 1

            }
        ).addTo(this.map);

        this.locationMarker.bindPopup(
            this.createPopup(
                location.name || "Selected Location",
                [

                    ["Latitude", latitude],

                    ["Longitude", longitude],

                    ["Type", "Selected assessment location"]

                ]
            )
        );

        this.map.setView(
            [latitude, longitude],
            9
        );

    },

    // ==========================================
    // CLEAR PREVIOUS DISASTER LAYERS
    // ==========================================

    clearDisasterLayers() {

        if (this.disasterLayers) {

            this.disasterLayers.clearLayers();

        }

        this.setStatus(
            "Select a location and run a disaster assessment."
        );

    },

    setStatus(message) {

        if (this.statusElement) {

            this.statusElement.textContent = message;

        }

    },

    // ==========================================
    // ADD DISASTER MARKER
    // ==========================================

    addMarker(
        latitude,
        longitude,
        color,
        title,
        rows,
        radius = 8
    ) {

        if (!this.validCoordinates(
            latitude,
            longitude
        )) return;

        const marker = L.circleMarker(
            [Number(latitude), Number(longitude)],
            {

                radius: radius,

                color: color,

                weight: 2,

                fillColor: color,

                fillOpacity: 0.65,

                bubblingMouseEvents: false

            }
        );

        marker.bindPopup(
            this.createPopup(title, rows)
        );

        marker.addTo(this.disasterLayers);

        return marker;

    },

    // ==========================================
    // FLOOD MAP
    // ==========================================

    renderFlood(data) {

        const river = data.river_grid_location;

        const summary = data.summary || {};

        if (river) {

            this.addMarker(

                river.latitude,

                river.longitude,

                "#38bdf8",

                "River Discharge Grid",

                [

                    [
                        "Peak discharge",
                        this.format(
                            summary.peak_river_discharge_m3s,
                            2,
                            " m³/s"
                        )
                    ],

                    [
                        "Peak date",
                        summary.peak_river_discharge_date
                    ],

                    [
                        "Forecast rainfall",
                        this.format(
                            summary.total_forecast_rainfall_mm,
                            1,
                            " mm"
                        )
                    ],

                    [
                        "Flood-associated days",
                        summary.flood_associated_days
                    ],

                    [
                        "Source",
                        "Open-Meteo Flood API"
                    ],

                    [
                        "Note",
                        "River grid point, not an inundation boundary."
                    ]

                ],

                12

            );

        }

        this.setStatus(
            "Flood assessment: selected location and available river discharge grid."
        );

    },

    // ==========================================
    // EARTHQUAKE MAP
    // ==========================================

    getEarthquakeColor(magnitude) {

        if (magnitude >= 6) return "#ef4444";

        if (magnitude >= 5) return "#f97316";

        if (magnitude >= 4) return "#fbbf24";

        return "#22c55e";

    },

    renderEarthquake(data) {

        const location = AppState.location;

        const radius =
            data.search_parameters?.radius_km;

        if (
            location &&
            Number.isFinite(Number(radius)) &&
            Number(radius) > 0
        ) {

            L.circle(
                [
                    location.latitude,
                    location.longitude
                ],
                {

                    radius: Number(radius) * 1000,

                    color: "#94a3b8",

                    weight: 2,

                    dashArray: "8 6",

                    fill: false,

                    interactive: false

                }
            ).addTo(this.disasterLayers);

        }

        const earthquakes =
            data.earthquakes || [];

        earthquakes.forEach(event => {

            const latitude =
                event.latitude ??
                event.location?.latitude;

            const longitude =
                event.longitude ??
                event.location?.longitude;

            const magnitude = Number(event.magnitude);

            if (
                event.magnitude == null ||
                !Number.isFinite(magnitude)
            ) return;

            const markerRadius = Math.max(
                5,
                Math.min(18, magnitude * 2)
            );

            this.addMarker(

                latitude,

                longitude,

                this.getEarthquakeColor(magnitude),

                event.place || "Recorded Earthquake",

                [

                    [
                        "Magnitude",
                        this.format(magnitude, 1)
                    ],

                    [
                        "Depth",
                        this.format(
                            event.depth_km,
                            1,
                            " km"
                        )
                    ],

                    [
                        "Distance",
                        this.format(
                            event.distance_km,
                            1,
                            " km"
                        )
                    ],

                    [
                        "Recorded time",
                        event.event_time
                    ],

                    ["Source", "USGS"],

                    [
                        "Note",
                        "Recorded event, not a future prediction."
                    ]

                ],

                markerRadius

            );

        });

        this.setStatus(
            `${earthquakes.length} recorded earthquake records returned. Dashed circle represents the search radius, not a danger zone.`
        );

    },

    // ==========================================
    // ADD ACTUAL GDACS GEOMETRY
    // ==========================================

    addCycloneGeometry(
        records,
        cyclone,
        type,
        color,
        fillOpacity
    ) {

        if (!Array.isArray(records)) return;

        records.forEach(record => {

            if (!record.geometry) return;

            try {

                const layer = L.geoJSON(
                    {

                        type: "Feature",

                        properties: {},

                        geometry: record.geometry

                    },
                    {

                        style: {

                            color: color,

                            weight:
                                type === "Cyclone Track"
                                    ? 3
                                    : 1.5,

                            opacity: 0.85,

                            fillOpacity: fillOpacity,

                            dashArray:
                                type === "Forecast Cone"
                                    ? "7 5"
                                    : undefined,

                            bubblingMouseEvents: false

                        }

                    }
                );

                layer.bindPopup(
                    this.createPopup(
                        cyclone.name || "Cyclone",
                        [

                            ["Geometry", type],

                            [
                                "Provider date",
                                record.date
                            ],

                            [
                                "Provider class",
                                record.class
                            ],

                            [
                                "Description",
                                record.label
                            ],

                            ["Source", "GDACS"],

                            [
                                "Note",
                                "Provider geometry may contain historical or forecast information."
                            ]

                        ]
                    )
                );

                layer.addTo(this.disasterLayers);

            } catch (error) {

                console.warn(
                    "Unable to display cyclone geometry:",
                    error
                );

            }

        });

    },

    // ==========================================
    // CYCLONE MAP
    // ==========================================

    renderCyclone(data) {

        const summary = data.summary || {};

        if (summary.gdacs_available === false) {

            this.setStatus(
                "GDACS cyclone information unavailable. Local weather does not establish absence of cyclone activity."
            );

            return;

        }

        const cyclones =
            data.nearby_cyclones || [];

        const location = AppState.location;

        const radius =
            Number(data.search_radius_km);

        if (
            location &&
            Number.isFinite(radius) &&
            radius > 0
        ) {

            L.circle(
                [
                    location.latitude,
                    location.longitude
                ],
                {

                    radius: radius * 1000,

                    color: "#94a3b8",

                    weight: 2,

                    dashArray: "8 6",

                    fill: false,

                    interactive: false

                }
            ).addTo(this.disasterLayers);

        }

        cyclones.forEach(cyclone => {

            const track = cyclone.track_data;

            if (track) {

                // Actual provider track lines.

                this.addCycloneGeometry(

                    track.track_lines,

                    cyclone,

                    "Cyclone Track",

                    "#a78bfa",

                    0

                );

                // Actual provider wind polygons.

                this.addCycloneGeometry(

                    track.wind_polygons,

                    cyclone,

                    "Wind Coverage",

                    "#f97316",

                    0.12

                );

                // Actual provider forecast cones.

                this.addCycloneGeometry(

                    track.forecast_cones,

                    cyclone,

                    "Forecast Cone",

                    "#38bdf8",

                    0.10

                );

            }

            this.addMarker(

                cyclone.latitude,

                cyclone.longitude,

                "#a78bfa",

                cyclone.name || "Cyclone",

                [

                    [
                        "GDACS alert",
                        cyclone.alert_level
                    ],

                    [
                        "Reported maximum wind",
                        this.format(
                            cyclone.maximum_wind_kmh,
                            1,
                            " km/h"
                        )
                    ],

                    [
                        "Centroid distance",
                        this.format(
                            cyclone.centroid_distance_km,
                            1,
                            " km"
                        )
                    ],

                    [
                        "Last updated",
                        cyclone.last_updated
                    ],

                    [
                        "Track data",
                        track
                            ? "Retrieved"
                            : "Unavailable"
                    ],

                    [
                        "Coordinate type",
                        "Reported centroid"
                    ],

                    ["Source", "GDACS"]

                ],

                11

            );

        });

        if (cyclones.length === 0) {

            this.setStatus(
                "No provider-current cyclone centroids found within the selected search radius. This does not guarantee safety."
            );

        } else if (!summary.geometry_complete) {

            this.setStatus(
                `${cyclones.length} cyclone records found. Some geometry information is unavailable.`
            );

        } else {

            this.setStatus(
                `${cyclones.length} cyclone records found. Displaying available provider tracks, wind polygons and forecast cones. Coverage and validity may vary.`
            );

        }

    },

    // ==========================================
    // LANDSLIDE MAP
    // ==========================================

    renderLandslide(data) {

        const location = AppState.location;

        if (!location) return;

        const terrain =
            data.terrain_features || {};

        const summary =
            data.summary || {};

        this.addMarker(

            location.latitude,

            location.longitude,

            "#fb923c",

            "Landslide Environmental Assessment",

            [

                [
                    "Elevation",
                    this.format(
                        terrain.elevation_m,
                        1,
                        " m"
                    )
                ],

                [
                    "Estimated slope",
                    this.format(
                        terrain.slope_degree,
                        1,
                        "°"
                    )
                ],

                [
                    "Local relief",
                    this.format(
                        terrain.local_relief_m,
                        1,
                        " m"
                    )
                ],

                [
                    "Landslide-associated days",
                    summary.landslide_associated_days
                ],

                [
                    "Final rolling rainfall (15 days)",
                    this.format(
                        summary.final_rolling_rainfall_15d_mm,
                        1,
                        " mm"
                    )
                ],

                [
                    "Assessment",
                    summary.overall_assessment
                ],

                [
                    "Note",
                    "Experimental point assessment, not a mapped landslide hazard zone."
                ]

            ],

            16

        );

        this.setStatus(
            "Landslide assessment at the selected location. No surrounding hazard boundary has been estimated."
        );

    },

    // ==========================================
    // FIT MAP TO AVAILABLE DATA
    // ==========================================

    fitAssessmentBounds() {

        if (!this.map) return;

        const bounds = L.latLngBounds([]);

        if (this.locationMarker) {

            bounds.extend(
                this.locationMarker.getLatLng()
            );

        }

        if (
            this.disasterLayers &&
            this.disasterLayers.getLayers().length
        ) {

            const disasterBounds =
                this.disasterLayers.getBounds();

            if (disasterBounds.isValid()) {

                bounds.extend(disasterBounds);

            }

        }

        if (bounds.isValid()) {

            this.map.fitBounds(bounds, {

                padding: [40, 40],

                maxZoom: 10

            });

        }

    },

    // ==========================================
    // RENDER DISASTER ASSESSMENT
    // ==========================================

    renderAssessment(result) {

        if (
            !this.map ||
            !result ||
            !result.assessment
        ) return;

        this.clearDisasterLayers();

        const data = result.assessment;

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

            default:

                console.warn(
                    "Unknown disaster type."
                );

                return;

        }

        this.map.invalidateSize();

        this.fitAssessmentBounds();

        console.log(
            "Map updated:",
            result.disaster_type
        );

    },

    // ==========================================
    // MAP LEGEND
    // ==========================================

    addLegend() {

        const legend = L.control({

            position: "bottomleft"

        });

        legend.onAdd = () => {

            const container = L.DomUtil.create(
                "div",
                "disaster-map-legend"
            );

            container.innerHTML = `

                <h4>Map Legend</h4>

                <div>
                    <span style="background:#06b6d4"></span>
                    Selected location
                </div>

                <div>
                    <span style="background:#38bdf8"></span>
                    River grid / forecast cone
                </div>

                <div>
                    <span style="background:#22c55e"></span>
                    Earthquake below M4
                </div>

                <div>
                    <span style="background:#fbbf24"></span>
                    Earthquake M4–4.9
                </div>

                <div>
                    <span style="background:#f97316"></span>
                    Earthquake M5–5.9 / wind coverage
                </div>

                <div>
                    <span style="background:#ef4444"></span>
                    Earthquake M6+
                </div>

                <div>
                    <span style="background:#a78bfa"></span>
                    Cyclone centroid / track
                </div>

                <div>
                    <span style="background:#fb923c"></span>
                    Landslide assessment
                </div>

                <div>
                    <span class="legend-dashed"></span>
                    Search radius
                </div>

            `;

            L.DomEvent.disableClickPropagation(
                container
            );

            L.DomEvent.disableScrollPropagation(
                container
            );

            return container;

        };

        legend.addTo(this.map);

        const status = L.control({

            position: "topright"

        });

        status.onAdd = () => {

            const container = L.DomUtil.create(
                "div",
                "disaster-map-status"
            );

            container.textContent =
                "Select a location to begin.";

            this.statusElement = container;

            L.DomEvent.disableClickPropagation(
                container
            );

            return container;

        };

        status.addTo(this.map);

    }

};