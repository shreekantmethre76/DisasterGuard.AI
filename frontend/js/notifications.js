// DisasterGuard AI - Notifications Module

const NotificationService = {

    user: null,
    generation: 0,
    historyVersion: 0,
    pendingEmail: "",
    resendUntil: 0,
    resendTimer: null,
    selectedLocation: null,
    searchController: null,
    busy: false,

    get(id) {
        return document.getElementById(id);
    },

    async request(endpoint, options = {}) {
        const generation = this.generation;
        try {
            return await API.request(`/api/notifications${endpoint}`, {
                ...options, credentials: "same-origin", cache: "no-store"
            });
        } catch (error) {
            if (error.status === 401 && generation === this.generation) {
                this.disconnect();
                this.showMessage("Session expired. Please verify your email again.", true);
            }
            throw error;
        }
    },

    auth(endpoint, payload) {
        return API.request(`/api/auth${endpoint}`, {
            credentials: "same-origin", cache: "no-store",
            ...(payload === undefined ? {} : {
                method: "POST", body: JSON.stringify(payload)
            })
        });
    },

    initialize() {

        if (this.get("notifications")) return;

        const assistantLink = document.querySelector(
            '.nav-link[href="#assistant"]'
        );

        const assistantSection = this.get("assistant");

        if (!assistantLink || !assistantSection) return;

        const link = document.createElement("a");

        link.href = "#notifications";
        link.className = "nav-link";

        link.innerHTML = `
            <i data-lucide="bell"></i>
            <span>Notifications</span>
        `;

        assistantLink.after(link);

        link.addEventListener("click", event => {
            event.preventDefault();
            navigateToSection("notifications");
        });

        const section = document.createElement("section");

        section.id = "notifications";
        section.className = "section";

        section.innerHTML = `
            <div class="section-heading">
                <div>
                    <h2>Disaster Notifications</h2>
                    <p>Manage location-based email alerts.</p>
                </div>
            </div>

            <div class="notification-notice">
                Experimental academic monitoring system.
                Not an official emergency warning service.
            </div>

            <div class="panel notification-panel">
                <div id="notification-login">
                    <h3>Verify your email</h3>
                    <p>No password or registration required.</p>
                    <form id="notification-access-form" class="notification-access">
                        <input type="email" id="notification-login-email" maxlength="254"
                               placeholder="Enter your email address" autocomplete="email" required>
                        <button class="primary-button" type="submit">Send Verification Code</button>
                    </form>
                    <form id="notification-otp-form" class="notification-access" hidden>
                        <p id="notification-otp-target"></p>
                        <input type="text" id="notification-otp" inputmode="numeric"
                               autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6"
                               placeholder="6-digit code" aria-label="Verification code" required>
                        <button class="primary-button" type="submit">Verify &amp; Sign In</button>
                        <button type="button" id="notification-resend" class="notification-secondary">Resend code</button>
                        <button type="button" id="notification-change-email" class="notification-secondary">Change email</button>
                        <p id="notification-otp-expiry"></p>
                    </form>
                </div>
                <div id="notification-account" class="notification-heading" hidden>
                    <div><h3>Verified email</h3><p id="notification-user-email"></p></div>
                    <button type="button" id="notification-disconnect" class="notification-secondary">Logout</button>
                </div>

                <p id="notification-message"
                   role="status"
                   aria-live="polite"></p>
            </div>

            <div id="notification-content" hidden>

                <div class="notification-status-grid">

                    <article class="panel notification-stat">
                        <i data-lucide="mail"></i>
                        <p>Email Service</p>
                        <h3 id="notification-email-status">--</h3>
                    </article>

                    <article class="panel notification-stat">
                        <i data-lucide="clock"></i>
                        <p>Monitoring</p>
                        <h3 id="notification-monitor-status">--</h3>
                    </article>

                    <article class="panel notification-stat">
                        <i data-lucide="users"></i>
                        <p>Active Subscriptions</p>
                        <h3 id="notification-count">--</h3>
                    </article>

                    <article class="panel notification-stat">
                        <i data-lucide="bell-ring"></i>
                        <p>Automatic Delivery</p>
                        <h3 id="notification-delivery-status">--</h3>
                    </article>

                </div>

                <div class="panel notification-panel">

                    <h3>Create Subscription</h3>

                    <form id="notification-subscribe-form">

                        <div class="notification-form-grid">

                            <label>
                                Full Name
                                <input id="notification-name"
                                       type="text"
                                       minlength="2"
                                       maxlength="100"
                                       required>
                            </label>

                            <label>
                                Email Address
                                <input id="notification-email"
                                       type="email"
                                       maxlength="254"
                                       readonly>
                            </label>

                        </div>

                        <label>
                            Monitoring Location
                            <div class="notification-search">

                                <input id="notification-location-input"
                                       type="text"
                                       placeholder="Search city or district">

                                <button type="button"
                                        id="notification-search-button"
                                        class="notification-secondary">
                                    Search
                                </button>

                            </div>
                        </label>

                        <button type="button"
                                id="notification-current-location"
                                class="notification-secondary">
                            Use Selected Dashboard Location
                        </button>

                        <div id="notification-search-results"
                             class="notification-search-results">
                        </div>

                        <p id="notification-selected-location">
                            No location selected.
                        </p>

                        <h4>Select Disaster Types</h4>

                        <div class="notification-disaster-grid">

                            <label>
                                <input type="checkbox"
                                       name="notification-disaster"
                                       value="flood" checked>
                                <i data-lucide="waves"></i>
                                Flood
                            </label>

                            <label>
                                <input type="checkbox"
                                       name="notification-disaster"
                                       value="earthquake" checked>
                                <i data-lucide="activity"></i>
                                Earthquake
                            </label>

                            <label>
                                <input type="checkbox"
                                       name="notification-disaster"
                                       value="cyclone" checked>
                                <i data-lucide="wind"></i>
                                Cyclone
                            </label>

                            <label>
                                <input type="checkbox"
                                       name="notification-disaster"
                                       value="landslide" checked>
                                <i data-lucide="mountain"></i>
                                Landslide
                            </label>

                        </div>

                        <label>
                            Forecast Period

                            <select id="notification-forecast-days">
                                <option value="1">1 Day</option>
                                <option value="3">3 Days</option>
                                <option value="7" selected>7 Days</option>
                            </select>
                        </label>

                        <label class="notification-consent">
                            <input type="checkbox"
                                   id="notification-consent"
                                   required>

                            <span>
                                I agree to receive experimental
                                disaster assessment emails.
                            </span>
                        </label>

                        <button type="submit"
                                class="primary-button">
                            Subscribe to Alerts
                        </button>

                    </form>

                </div>

                <div class="panel notification-panel">

                    <div class="notification-heading">
                        <h3>Active Subscriptions</h3>

                        <button type="button"
                                id="notification-refresh"
                                class="notification-secondary">
                            Refresh
                        </button>
                    </div>

                    <div id="notification-subscriptions">
                        No subscriptions loaded.
                    </div>

                </div>

                <div class="panel notification-panel">

                    <h3>Notification History</h3>

                    <p id="notification-history-title">
                        Select a subscription to view history.
                    </p>

                    <div id="notification-history"></div>

                </div>

            </div>
        `;

        assistantSection.after(section);

        this.bindEvents();
        this.restoreSession();

        if (window.lucide) {
            lucide.createIcons();
        }
    },

    bindEvents() {

        this.get("notification-access-form")
            .addEventListener("submit", event => {
                event.preventDefault();
                this.sendOTP();
            });

        this.get("notification-disconnect")
            .addEventListener("click", () => {
                this.logout();
            });

        this.get("notification-otp-form").addEventListener("submit", event => {
            event.preventDefault(); this.verifyOTP();
        });
        this.get("notification-resend").addEventListener("click", () => this.sendOTP());
        this.get("notification-change-email").addEventListener("click", () => {
            if (!this.busy) this.resetOTP();
        });

        this.get("notification-search-button")
            .addEventListener("click", () => {
                this.searchLocation();
            });

        this.get("notification-location-input")
            .addEventListener("input", () => {

                this.searchController?.abort();
                this.searchController = null;

                this.selectedLocation = null;

                this.get(
                    "notification-selected-location"
                ).textContent = "No location selected.";

                this.get(
                    "notification-search-results"
                ).replaceChildren();
            });

        this.get("notification-current-location")
            .addEventListener("click", () => {

                if (!AppState.location) {
                    this.showMessage(
                        "Select a dashboard location first.",
                        true
                    );
                    return;
                }

                this.selectLocation(AppState.location);
            });

        this.get("notification-subscribe-form")
            .addEventListener("submit", event => {
                event.preventDefault();
                this.subscribe();
            });

        this.get("notification-refresh")
            .addEventListener("click", () => {
                this.refresh();
            });
    },

    showMessage(message, error = false) {

        const element = this.get("notification-message");

        element.textContent = message;

        element.className = error
            ? "notification-error"
            : "notification-success";
    },

    resetOTP() {
        clearInterval(this.resendTimer);
        this.pendingEmail = "";
        this.resendUntil = 0;
        this.get("notification-otp-form").hidden = true;
        this.get("notification-access-form").hidden = false;
        this.get("notification-otp").value = "";
    },

    countdown(seconds) {
        clearInterval(this.resendTimer);
        this.resendUntil = Date.now() + seconds * 1000;
        const tick = () => {
            const remaining = Math.max(0, Math.ceil((this.resendUntil - Date.now()) / 1000));
            const button = this.get("notification-resend");
            button.disabled = remaining > 0;
            button.textContent = remaining ? `Resend in ${remaining}s` : "Resend code";
            if (!remaining) clearInterval(this.resendTimer);
        };
        this.resendTimer = setInterval(tick, 1000);
        tick();
    },

    async sendOTP() {
        if (this.busy || this.user || Date.now() < this.resendUntil) return;
        const email = this.pendingEmail || this.get("notification-login-email").value.trim().toLowerCase();
        this.busy = true;
        try {
            const data = await this.auth("/send-otp", {email});
            this.pendingEmail = email;
            this.get("notification-access-form").hidden = true;
            this.get("notification-otp-form").hidden = false;
            this.get("notification-otp-target").textContent = `Code requested for ${email}`;
            this.get("notification-otp-expiry").textContent = `Code valid for ${data.expires_in} seconds.`;
            this.get("notification-otp").value = "";
            this.countdown(data.resend_after || 60);
            this.showMessage(data.message);
        } catch (error) {
            if (error.status === 429 && this.pendingEmail) this.countdown(error.retryAfter || 60);
            this.showMessage(error.message, true);
        } finally { this.busy = false; }
    },

    async verifyOTP() {
        if (this.busy || !this.pendingEmail) return;
        this.busy = true;
        try {
            const data = await this.auth("/verify-otp", {
                email: this.pendingEmail, otp: this.get("notification-otp").value.trim()
            });
            this.get("notification-otp").value = "";
            await this.activate(data.user);
            this.showMessage("Email verified successfully.");
        } catch (error) { this.showMessage(error.message, true); }
        finally { this.busy = false; }
    },

    async activate(user) {
        this.generation++;
        this.user = user;
        this.resetOTP();
        this.get("notification-login-email").value = "";
        this.get("notification-login").hidden = true;
        this.get("notification-account").hidden = false;
        this.get("notification-user-email").textContent = user.email;
        this.get("notification-email").value = user.email;
        this.get("notification-content").hidden = false;
        await this.loadStatus();
        await this.loadSubscriptions();
    },

    async restoreSession() {
        if (this.busy) return;
        this.busy = true;
        try {
            const data = await this.auth("/me");
            await this.activate(data.user);
        } catch (error) {
            if (error.status !== 401) this.showMessage(error.message, true);
        } finally { this.busy = false; }
    },

    async logout() {
        if (this.busy) return;
        this.busy = true;
        try {
            await this.auth("/logout", {});
            this.disconnect();
            this.showMessage("Logged out successfully.");
        } catch (error) { this.showMessage(error.message, true); }
        finally { this.busy = false; }
    },

    disconnect() {
        this.generation++;
        this.user = null;
        this.resetOTP();
        this.get("notification-login").hidden = false;
        this.get("notification-account").hidden = true;
        this.get("notification-user-email").textContent = "";
        this.searchController?.abort();

        this.selectedLocation = null;

        this.get("notification-content").hidden = true;

        this.get("notification-subscribe-form").reset();

        this.get("notification-subscriptions").replaceChildren();

        this.get("notification-history").replaceChildren();

        this.get("notification-search-results").replaceChildren();

        this.get("notification-selected-location").textContent =
            "No location selected.";

        this.get("notification-history-title").textContent =
            "Select a subscription to view history.";

        this.searchController = null;
    },

    async loadStatus() {

        const token = this.generation;

        const data = await this.request("/status");

        if (token !== this.generation) return;

        const scheduler = data.scheduler || {};

        const database = data.database || {};

        this.get("notification-email-status").textContent =
            data.email_available ? "Configured" : "Unavailable";

        this.get("notification-monitor-status").textContent =
            scheduler.running
                ? (scheduler.dry_run ? "Dry Run" : "Running")
                : "Stopped";

        this.get("notification-count").textContent =
            `${database.active_subscribers ?? 0} / ${data.subscription_limit ?? 5}`;

        this.get("notification-delivery-status").textContent =
            data.automatic_email_enabled && data.recipient_delivery_approved && !scheduler.dry_run && scheduler.running
                ? "Enabled"
                : "Disabled";
    },

    async searchLocation() {

        if (!this.user) return;

        const query = this.get(
            "notification-location-input"
        ).value.trim();

        if (query.length < 3) {

            this.showMessage(
                "Enter at least three characters.",
                true
            );

            return;
        }

        this.searchController?.abort();

        const controller = new AbortController();

        this.searchController = controller;

        const token = this.generation;

        const timeout = setTimeout(
            () => controller.abort(),
            15000
        );

        const container = this.get(
            "notification-search-results"
        );

        container.textContent = "Searching...";

        try {

            const locations = await LocationService.searchLocations(
                query,
                controller.signal
            );

            if (
                controller !== this.searchController ||
                token !== this.generation
            ) return;

            container.replaceChildren();

            if (!locations.length) {

                container.textContent =
                    "No matching locations found.";

                return;
            }

            locations.forEach(location => {

                const button = document.createElement("button");

                button.type = "button";

                button.className = "notification-location-result";

                button.textContent =
                    LocationService.formatLocationName(location);

                button.addEventListener("click", () => {

                    this.selectLocation({

                        name: LocationService.formatLocationName(
                            location
                        ),

                        latitude: location.latitude,

                        longitude: location.longitude
                    });
                });

                container.appendChild(button);
            });

        } catch (error) {

            if (
                controller !== this.searchController ||
                token !== this.generation
            ) return;

            container.textContent =
                error.name === "AbortError"
                    ? "Search cancelled or timed out."
                    : error.message;

        } finally {

            clearTimeout(timeout);
        }
    },

    selectLocation(location) {

        const latitude = Number(location.latitude);

        const longitude = Number(location.longitude);

        if (!LocationService.validateCoordinates(
            latitude,
            longitude
        )) {

            this.showMessage("Invalid location.", true);

            return;
        }

        this.searchController?.abort();
        this.searchController = null;

        this.selectedLocation = {
            name: location.name,
            latitude,
            longitude
        };

        this.get("notification-location-input").value =
            location.name;

        this.get("notification-selected-location").textContent =
            `${location.name} | ` +
            `${latitude.toFixed(4)}°, ${longitude.toFixed(4)}°`;

        this.get("notification-search-results").replaceChildren();
    },

    async subscribe() {

        if (this.busy || !this.user) return;

        if (!this.selectedLocation) {

            this.showMessage(
                "Search and select a monitoring location.",
                true
            );

            return;
        }

        const disasterTypes = Array.from(
            document.querySelectorAll(
                'input[name="notification-disaster"]:checked'
            )
        ).map(input => input.value);

        if (!disasterTypes.length) {

            this.showMessage(
                "Select at least one disaster type.",
                true
            );

            return;
        }

        const payload = {

            name: this.get("notification-name").value.trim(),


            location_name: this.selectedLocation.name,

            latitude: this.selectedLocation.latitude,

            longitude: this.selectedLocation.longitude,

            disaster_types: disasterTypes,

            forecast_days: Number(
                this.get("notification-forecast-days").value
            ),

            email_enabled: true,

            sms_enabled: false,

            consent: this.get("notification-consent").checked
        };

        this.busy = true;

        const token = this.generation;

        try {

            await this.request("/subscribe", {

                method: "POST",

                body: JSON.stringify(payload)
            });

            if (token !== this.generation) return;

            this.showMessage(
                "Subscription created. No email sent yet."
            );

            this.get("notification-subscribe-form").reset();
            this.get("notification-email").value = this.user.email;
            this.searchController?.abort();
            this.searchController = null;
            this.get("notification-search-results").replaceChildren();

            this.selectedLocation = null;

            this.get("notification-selected-location").textContent =
                "No location selected.";

            await this.loadSubscriptions();

            await this.loadStatus();

        } catch (error) {

            if (token === this.generation) {
                this.showMessage(error.message, true);
            }

        } finally {

            this.busy = false;
        }
    },

    async loadSubscriptions() {

        const token = this.generation;

        const data = await this.request("/subscriptions");

        if (token !== this.generation) return;

        const subscriptions = data.subscriptions || [];

        const container = this.get("notification-subscriptions");

        container.replaceChildren();

        if (!subscriptions.length) {

            container.textContent = "No active subscriptions.";

            return;
        }

        subscriptions.forEach(subscription => {

            const card = document.createElement("article");

            card.className = "notification-subscription";

            const title = document.createElement("h4");

            title.textContent = subscription.location_name;

            const email = document.createElement("p");

            email.textContent = subscription.email;

            const disasters = document.createElement("p");

            disasters.textContent =
                subscription.disaster_types.join(" • ");

            const details = document.createElement("p");

            details.textContent =
                `${subscription.forecast_days}-day outlook | Active`;

            const actions = document.createElement("div");

            actions.className = "notification-actions";

            const history = document.createElement("button");

            history.type = "button";

            history.className = "notification-secondary";

            history.textContent = "View History";

            history.addEventListener("click", () => {

                this.loadHistory(subscription.id);
            });

            const unsubscribe = document.createElement("button");

            unsubscribe.type = "button";

            unsubscribe.className = "notification-danger";

            unsubscribe.textContent = "Unsubscribe";

            unsubscribe.addEventListener("click", () => {

                this.unsubscribe(subscription.id);
            });

            actions.append(history, unsubscribe);

            card.append(
                title,
                email,
                disasters,
                details,
                actions
            );

            container.appendChild(card);
        });
    },

    async unsubscribe(subscriberId) {

        if (this.busy || !this.user) return;

        if (!window.confirm(
            "Stop notifications for this subscription?"
        )) return;

        this.busy = true;

        const token = this.generation;

        try {

            await this.request("/unsubscribe", {

                method: "POST",

                body: JSON.stringify({
                    subscriber_id: subscriberId
                })
            });

            if (token !== this.generation) return;

            this.showMessage("Subscription deactivated.");

            await this.loadSubscriptions();

            await this.loadStatus();

        } catch (error) {

            if (token === this.generation) {
                this.showMessage(error.message, true);
            }

        } finally {

            this.busy = false;
        }
    },

    async loadHistory(subscriberId) {
        if (!this.user) return;
        const version = ++this.historyVersion;

        const token = this.generation;

        try {

            const data = await this.request(
                `/history?subscriber_id=${subscriberId}&limit=50`
            );

            if (token !== this.generation || version !== this.historyVersion) return;

            const history = data.history || [];

            const container = this.get("notification-history");

            container.replaceChildren();

            this.get("notification-history-title").textContent =
                `Subscription #${subscriberId}`;

            if (!history.length) {

                container.textContent =
                    "No notification history yet.";

                return;
            }

            history.forEach(record => {

                const card = document.createElement("article");

                card.className = "notification-subscription";

                const subject = document.createElement("h4");

                subject.textContent = record.subject;

                const status = document.createElement("p");

                status.textContent =
                    `Status: ${record.status} | ${record.channel}`;

                const date = document.createElement("p");

                date.textContent = new Date(
                    record.created_at
                ).toLocaleString("en-IN", {
                    timeZone: "Asia/Kolkata"
                });

                const message = document.createElement("p");

                message.className = "notification-history-message";

                message.textContent = record.message;

                card.append(subject, status, date, message);

                container.appendChild(card);
            });

        } catch (error) {

            if (token === this.generation && version === this.historyVersion) {
                this.showMessage(error.message, true);
            }
        }
    },

    async refresh() {

        if (this.busy || !this.user) return;

        try {

            await this.loadStatus();

            await this.loadSubscriptions();

            this.showMessage("Notification information refreshed.");

        } catch (error) {

            this.showMessage(error.message, true);
        }
    }
};


document.addEventListener("DOMContentLoaded", () => {

    NotificationService.initialize();
});
