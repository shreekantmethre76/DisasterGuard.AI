
// DisasterGuard AI - Weather Service

const WeatherService = {

    requestVersion: 0,


    // Format numerical values

    formatValue(value, unit = "", decimals = 1) {

        if (
            typeof value !== "number" ||
            !Number.isFinite(value)
        ) {
            return "--";
        }

        return `${value.toFixed(decimals)}${unit}`;

    },


    // Update weather metric cards

    renderCurrentWeather(weather) {

        const current = weather.current_weather || {};

        const metrics = {

            "temperature-value": this.formatValue(
                current.temperature_2m, "°C"
            ),

            "humidity-value": this.formatValue(
                current.relative_humidity_2m, "%", 0
            ),

            "rainfall-value": this.formatValue(
                current.precipitation, " mm"
            ),

            "wind-value": this.formatValue(
                current.wind_speed_10m
            ),

            "pressure-value": this.formatValue(
                current.surface_pressure
            )

        };

        Object.entries(metrics).forEach(([id, value]) => {

            document.getElementById(id).textContent = value;

        });

    },


    // Select a forecast icon

    getWeatherIcon(day) {

        if (day.rainfall_mm >= 10) {
            return "cloud-rain-wind";
        }

        if (day.rainfall_mm > 0) {
            return "cloud-rain";
        }

        if (day.precipitation_mm > 0) {
            return "cloud";
        }

        return "cloud-sun";

    },


    // Format forecast date

    formatDate(date) {

        return new Date(
            `${date}T12:00:00+05:30`
        ).toLocaleDateString("en-IN", {

            weekday: "short",

            day: "numeric",

            month: "short",

            timeZone: "Asia/Kolkata"

        });

    },


    // Display daily forecast cards

    renderDailyForecast(days) {

        const container =
            document.getElementById("daily-forecast");

        container.replaceChildren();

        days.forEach(day => {

            const card = document.createElement("article");

            card.className = "forecast-day";

            const date = document.createElement("h4");

            date.textContent = this.formatDate(day.date);

            const icon = document.createElement("i");

            icon.setAttribute(
                "data-lucide",
                this.getWeatherIcon(day)
            );

            const temperature = document.createElement("h4");

            temperature.textContent =
                this.formatValue(day.max_temperature_c, "°") +
                " / " +
                this.formatValue(day.min_temperature_c, "°");

            const rain = document.createElement("p");

            rain.textContent =
                "Rain: " +
                this.formatValue(day.rainfall_mm, " mm");

            const wind = document.createElement("p");

            wind.textContent =
                "Wind: " +
                this.formatValue(
                    day.max_wind_speed_kmh, " km/h"
                );

            const probability = document.createElement("p");

            probability.textContent =
                "Precip: " +
                this.formatValue(
                    day.max_precipitation_probability, "%", 0
                );

            card.append(
                date,
                icon,
                temperature,
                rain,
                wind,
                probability
            );

            container.appendChild(card);

        });

        if (window.lucide) {
            lucide.createIcons();
        }

    },


    // Clear previous weather values

    clearWeather(message) {

        const ids = [

            "temperature-value",
            "humidity-value",
            "rainfall-value",
            "wind-value",
            "pressure-value"

        ];

        ids.forEach(id => {

            document.getElementById(id).textContent = "--";

        });

        const container =
            document.getElementById("daily-forecast");

        container.replaceChildren();

        const text = document.createElement("p");

        text.className = "empty-state";

        text.textContent = message;

        container.appendChild(text);

        document.getElementById(
            "weather-updated"
        ).textContent = "";

        WeatherCharts.clear();

    },


    // Fetch weather from FastAPI

    async loadWeather() {

        const version = ++this.requestVersion;

        if (!AppState.location) {

            this.clearWeather(
                "Select a location to view the forecast."
            );

            return;

        }

        const location = { ...AppState.location };

        const forecastDays = AppState.forecastDays;

        AppState.weather = null;

        this.clearWeather("Loading weather forecast...");

        try {

            const result = await API.getWeather(

                location.latitude,

                location.longitude,

                forecastDays

            );

            // Ignore outdated responses

            if (version !== this.requestVersion) {
                return;
            }

            if (!Array.isArray(result.daily_forecast)) {

                throw new Error(
                    "Weather forecast data is unavailable."
                );

            }

            AppState.weather = result;

            this.renderCurrentWeather(result);

            this.renderDailyForecast(result.daily_forecast);

            WeatherCharts.render(result.daily_forecast);

            const fetchedAt = new Date(result.fetched_at);

            const updatedTime =
                Number.isNaN(fetchedAt.getTime())
                    ? "Unavailable"
                    : fetchedAt.toLocaleString("en-IN", {
                        timeZone: "Asia/Kolkata"
                    });

            document.getElementById(
                "weather-updated"
            ).textContent =

                `Fetched: ${updatedTime} IST | ` +
                `Forecast: ${result.forecast_start_date} ` +
                `to ${result.forecast_end_date} | ` +
                "Source: Open-Meteo";

            console.log("Weather loaded:", result);

        } catch (error) {

            if (version !== this.requestVersion) {
                return;
            }

            AppState.weather = null;

            this.clearWeather(
                "Unable to load weather: " + error.message
            );

            console.error("Weather error:", error);

        }

    },


    // Initialize weather controls

    initialize() {

        document.addEventListener(
            "locationChanged",
            () => this.loadWeather()
        );

        document.getElementById(
            "forecast-days"
        ).addEventListener("change", event => {

            AppState.forecastDays = Number(
                event.target.value
            );

            AppState.assessment = null;

            AppState.conversationHistory = [];

            document.dispatchEvent(
                new CustomEvent("forecastChanged")
            );

            this.loadWeather();

        });

        console.log("Weather service initialized.");

    }

};