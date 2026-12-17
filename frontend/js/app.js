
// DisasterGuard AI - Main Application

const AppState = {

    location: null,

    disaster: CONFIG.DEFAULT_DISASTER,

    forecastDays: CONFIG.DEFAULT_FORECAST_DAYS,

    weather: null,

    assessment: null,

    conversationHistory: []

};


// ==========================================
// DISPLAY CURRENT DATE
// ==========================================

function updateCurrentDate() {

    const dateElement =
        document.getElementById("current-date");

    dateElement.textContent =
        new Date().toLocaleDateString("en-IN", {

            weekday: "short",

            day: "numeric",

            month: "short",

            year: "numeric",

            timeZone: "Asia/Kolkata"

        });

}


// ==========================================
// CHECK BACKEND CONNECTION
// ==========================================

async function checkBackendStatus() {

    const statusElement =
        document.getElementById("backend-status");

    const statusDot =
        document.getElementById("backend-status-dot");

    statusElement.textContent = "Connecting...";

    statusDot.classList.remove("online", "offline");

    try {

        const health = await API.getHealth();

        if (health.status === "healthy") {

            statusElement.textContent =
                "Backend connected";

            statusDot.classList.add("online");

            console.log("Backend health:", health);

        } else {

            throw new Error("Backend is not healthy");

        }

    } catch (error) {

        statusElement.textContent =
            "Backend unavailable";

        statusDot.classList.add("offline");

        console.error(error.message);

    }

}


// ==========================================
// NAVIGATE TO DASHBOARD SECTION
// ==========================================

function navigateToSection(sectionId) {

    const section =
        document.getElementById(sectionId);

    if (!section) return;

    section.scrollIntoView({

        behavior: "smooth",

        block: "start"

    });

    document
        .querySelectorAll('.nav-link[href^="#"]')
        .forEach(link => {

            link.classList.toggle(

                "active",

                link.getAttribute("href") ===
                    `#${sectionId}`

            );

        });

    const sidebar =
        document.getElementById("sidebar");

    const menuToggle =
        document.getElementById("menu-toggle");

    sidebar.classList.remove("open");

    menuToggle.setAttribute(
        "aria-expanded",
        "false"
    );

    if (sectionId === "map-section") {

        setTimeout(() => {

            if (
                typeof MapService !== "undefined" &&
                MapService.map
            ) {

                MapService.map.invalidateSize();

            }

        }, 350);

    }

}


// ==========================================
// LOCATION SELECTION SHORTCUT
// ==========================================

function changeLocation() {

    navigateToSection("overview");

    const locationInput =
        document.getElementById("location-input");

    if (locationInput) {

        locationInput.focus({

            preventScroll: true

        });

        locationInput.select();

    }

}


// ==========================================
// SIDEBAR NAVIGATION
// ==========================================

function initializeNavigation() {

    const sidebar =
        document.getElementById("sidebar");

    const menuToggle =
        document.getElementById("menu-toggle");

    const navigationLinks =
        document.querySelectorAll(
            '.nav-link[href^="#"]'
        );

    menuToggle.setAttribute(
        "aria-expanded",
        "false"
    );

    menuToggle.addEventListener("click", () => {

        const isOpen =
            sidebar.classList.toggle("open");

        menuToggle.setAttribute(
            "aria-expanded",
            String(isOpen)
        );

    });

    navigationLinks.forEach(link => {

        link.addEventListener("click", event => {

            event.preventDefault();

            const sectionId =
                link.getAttribute("href").slice(1);

            navigateToSection(sectionId);

        });

    });

    document.addEventListener("click", event => {

        if (

            !sidebar.contains(event.target) &&

            !menuToggle.contains(event.target)

        ) {

            sidebar.classList.remove("open");

            menuToggle.setAttribute(
                "aria-expanded",
                "false"
            );

        }

    });

}


// ==========================================
// MAP LOCATION TOOLBAR
// ==========================================

function initializeMapToolbar() {

    const mapContainer =
        document.getElementById("disaster-map");

    if (!mapContainer) return;

    if (
        document.getElementById("map-location-toolbar")
    ) return;

    const toolbar =
        document.createElement("div");

    toolbar.id = "map-location-toolbar";

    toolbar.className = "map-location-toolbar";

    const locationInfo =
        document.createElement("div");

    locationInfo.className = "map-location-info";

    const label =
        document.createElement("span");

    label.className = "map-location-label";

    label.textContent = "SELECTED LOCATION";

    const locationName =
        document.createElement("strong");

    locationName.id = "map-selected-location";

    locationName.textContent =
        AppState.location?.name ||
        "No location selected";

    locationInfo.append(label, locationName);

    const button =
        document.createElement("button");

    button.type = "button";

    button.className = "map-change-location-button";

    button.innerHTML = `
        <i data-lucide="map-pin"></i>
        <span>Change Location</span>
    `;

    button.addEventListener(
        "click",
        changeLocation
    );

    toolbar.append(locationInfo, button);

    mapContainer.before(toolbar);

    document.addEventListener(
        "locationChanged",
        () => {

            locationName.textContent =
                AppState.location?.name ||
                "No location selected";

        }
    );

}


// ==========================================
// INITIALIZE APPLICATION
// ==========================================

async function initializeApp() {

    console.log(
        "Initializing DisasterGuard AI..."
    );

    updateCurrentDate();

    initializeNavigation();

    LocationService.initialize();

    WeatherService.initialize();

    AssessmentService.initialize();

    AssessmentService.reset();

    MapService.initialize();

    initializeMapToolbar();

    ChatbotService.initialize();
    NationalService.initialize();

    document
    .getElementById("refresh-button")
    .addEventListener("click", async () => {

        updateCurrentDate();

        const activeLink = document.querySelector(
            ".nav-link.active"
        );

        if (
            activeLink?.getAttribute("href") === "#national"
        ) {

            await Promise.all([

                checkBackendStatus(),

                NationalService.load()

            ]);

        } else {

            await Promise.all([

                checkBackendStatus(),

                WeatherService.loadWeather()

            ]);

        }

    });

    if (window.lucide) {

        lucide.createIcons();

    }

    await checkBackendStatus();
    navigateToSection("national");

    console.log(
        "DisasterGuard AI initialized."
    );

}


document.addEventListener(

    "DOMContentLoaded",

    initializeApp

);
