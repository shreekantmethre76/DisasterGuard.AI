
// DisasterGuard AI - Location Service

const LocationService = {

    searchController: null,

    searchVersion: 0,

    selectionVersion: 0,


    // Search geographical locations

    async searchLocations(query, signal) {

        const params = new URLSearchParams({

            name: query,

            count: 10,

            language: "en",

            format: "json"

        });

        const response = await fetch(
            `${CONFIG.GEOCODING_URL}?${params}`,
            { signal }
        );

        if (!response.ok) {

            throw new Error(
                "Location search is currently unavailable."
            );

        }

        const data = await response.json();

        return data.results || [];

    },


    // Format location name

    formatLocationName(location) {

        return [...new Set([

            location.name,

            location.admin1,

            location.country

        ].filter(Boolean))].join(", ");

    },


    // Display search results

    renderSearchResults(locations) {

        const container =
            document.getElementById("search-results");

        container.replaceChildren();

        container.hidden = false;

        if (locations.length === 0) {

            const message = document.createElement("p");

            message.className = "empty-state";

            message.textContent =
                "No matching locations found.";

            container.appendChild(message);

            return;

        }

        locations.forEach(location => {

            const button =
                document.createElement("button");

            button.type = "button";

            button.className = "search-result";

            const name = document.createElement("strong");

            name.textContent =
                this.formatLocationName(location);

            const details = document.createElement("span");

            details.className = "search-result-details";

            details.textContent =
                `${location.latitude.toFixed(4)}°, ` +
                `${location.longitude.toFixed(4)}°`;

            button.append(name, details);

            button.addEventListener("click", () => {

                this.selectLocation({

                    name: this.formatLocationName(location),

                    latitude: location.latitude,

                    longitude: location.longitude

                });

            });

            container.appendChild(button);

        });

    },


    // Validate coordinates

    validateCoordinates(latitude, longitude) {

        return (

            Number.isFinite(latitude) &&

            Number.isFinite(longitude) &&

            latitude >= -90 &&

            latitude <= 90 &&

            longitude >= -180 &&

            longitude <= 180

        );

    },


    // Select and store location

    selectLocation(location) {

        const latitude = Number(location.latitude);

        const longitude = Number(location.longitude);

        if (!this.validateCoordinates(latitude, longitude)) {

            this.showError("Invalid geographical coordinates.");

            return;

        }

        this.selectionVersion++;

        this.searchVersion++;

        this.searchController?.abort();

        AppState.location = {

            name: location.name,

            latitude: latitude,

            longitude: longitude

        };

        // Reset previous location data

        AppState.weather = null;

        AppState.assessment = null;

        AppState.conversationHistory = [];


        // Update dashboard

        document.getElementById(
            "selected-location-name"
        ).textContent = location.name;


        document.getElementById(
            "selected-coordinates"
        ).textContent =
            `${latitude.toFixed(4)}°, ` +
            `${longitude.toFixed(4)}°`;


        document.getElementById(
             "location-input"
        ).value = "";

        document.getElementById(
            "search-results"
        ).hidden = true;


        document.getElementById(
            "chat-context"
        ).textContent =
            `${location.name} | ` +
            CONFIG.DISASTERS[AppState.disaster].name;


        this.clearError();

        console.log(
            "Selected location:",
            AppState.location
        );


        // Notify other application modules

        document.dispatchEvent(

            new CustomEvent("locationChanged", {

                detail: { ...AppState.location }

            })

        );

    },


    // Handle city search or manual coordinates

    async handleSearch() {

        const input =
            document.getElementById("location-input");

        const query = input.value.trim();

        this.clearError();

        this.selectionVersion++;

        const version = ++this.searchVersion;

        this.searchController?.abort();

        document.getElementById(
            "search-results"
        ).hidden = true;

        if (!query) {

            this.showError(
                "Please enter a city name or coordinates."
            );

            return;

        }


        // Detect manual coordinate input

        const coordinatePattern =
            /^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$/;

        const match = query.match(coordinatePattern);

        if (match) {

            const latitude = Number(match[1]);

            const longitude = Number(match[2]);

            this.selectLocation({

                name:
                    `Location (${latitude.toFixed(4)}, ` +
                    `${longitude.toFixed(4)})`,

                latitude: latitude,

                longitude: longitude

            });

            return;

        }

        if (query.length < 3) {

            this.showError(
                "Enter at least three characters."
            );

            return;

        }

        const searchButton =
            document.querySelector(
                '#location-form button[type="submit"]'
            );

        const controller = new AbortController();

        this.searchController = controller;

        const timeout = setTimeout(
            () => controller.abort(),
            15000
        );

        try {

            searchButton.textContent = "Searching...";

            searchButton.disabled = true;

            const locations = await this.searchLocations(
                query,
                controller.signal
            );

            if (version === this.searchVersion) {

                this.renderSearchResults(locations);

            }

        } catch (error) {

            if (version === this.searchVersion) {

                this.showError(
                    error.name === "AbortError"
                        ? "Location search timed out."
                        : error.message
                );

            }

        } finally {

            clearTimeout(timeout);

            if (this.searchController === controller) {

                searchButton.textContent = "Search";

                searchButton.disabled = false;

                this.searchController = null;

            }

        }

    },


    // Get user's current location

    getCurrentLocation() {

        this.clearError();

        if (!navigator.geolocation) {

            this.showError(
                "Geolocation is not supported by your browser."
            );

            return;

        }

        const gpsButton =
            document.getElementById("gps-button");

        const version = ++this.selectionVersion;

        this.searchVersion++;

        this.searchController?.abort();

        document.getElementById(
            "search-results"
        ).hidden = true;

        gpsButton.disabled = true;

        navigator.geolocation.getCurrentPosition(

            position => {

                gpsButton.disabled = false;

                if (version !== this.selectionVersion) {
                    return;
                }

                this.selectLocation({

                    name: "Current Location",

                    latitude: position.coords.latitude,

                    longitude: position.coords.longitude

                });

            },

            error => {

                gpsButton.disabled = false;

                if (version !== this.selectionVersion) {
                    return;
                }

                const messages = {

                    1: "Location permission denied. Search manually instead.",

                    2: "Your current location is unavailable.",

                    3: "Location request timed out."

                };

                this.showError(

                    messages[error.code] ||

                    "Unable to access your location."

                );

            },

            {

                enableHighAccuracy: true,

                timeout: 15000,

                maximumAge: 60000

            }

        );

    },


    // Error handling

    showError(message) {

        const element =
            document.getElementById("location-error");

        element.textContent = message;

        element.hidden = false;

    },


    clearError() {

        const element =
            document.getElementById("location-error");

        element.textContent = "";

        element.hidden = true;

    },


    // Initialize location controls

    initialize() {

        const form =
            document.getElementById("location-form");

        const gpsButton =
            document.getElementById("gps-button");

        form.addEventListener("submit", event => {

            event.preventDefault();

            this.handleSearch();

        });

        gpsButton.addEventListener("click", () => {

            this.getCurrentLocation();

        });

        console.log("Location service initialized.");

    }

};