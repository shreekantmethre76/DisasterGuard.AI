
// DisasterGuard AI - Intelligent Disaster Assistant

const ChatbotService = {

    isLoading: false,

    requestVersion: 0,

    MAX_QUESTION_LENGTH: 2000,

    MAX_HISTORY_MESSAGES: 6,


    // ==========================================
    // INITIALIZE CHATBOT
    // ==========================================

    initialize() {

        this.form =
            document.getElementById("chat-form");

        this.input =
            document.getElementById("chat-input");

        this.messages =
            document.getElementById("chat-messages");

        this.sendButton =
            document.getElementById("send-button");

        this.clearButton =
            document.getElementById("clear-chat");

        this.context =
            document.getElementById("chat-context");

        this.suggestions =
            document.getElementById("suggested-questions");

        if (
            !this.form ||
            !this.input ||
            !this.messages ||
            !this.sendButton ||
            !this.clearButton ||
            !this.context
        ) {

            console.error(
                "Chatbot elements are missing."
            );

            return;

        }

        this.form.addEventListener(
            "submit",
            event => {

                event.preventDefault();

                this.sendMessage();

            }
        );

        this.input.addEventListener(
            "keydown",
            event => {

                if (
                    event.key === "Enter" &&
                    !event.shiftKey &&
                    !event.isComposing
                ) {

                    event.preventDefault();

                    this.sendMessage();

                }

            }
        );

        this.input.addEventListener(
            "input",
            () => this.resizeInput()
        );

        this.clearButton.addEventListener(
            "click",
            () => this.clearConversation()
        );

        document
            .querySelectorAll(".suggestion-button")
            .forEach(button => {

                button.addEventListener(
                    "click",
                    () => {

                        if (this.isLoading) return;

                        this.input.value =
                            button.dataset.question || "";

                        this.resizeInput();

                        this.sendMessage();

                    }
                );

            });

        // Reset conversation when context changes

        [
            "locationChanged",
            "disasterChanged",
            "forecastChanged"

        ].forEach(eventName => {

            document.addEventListener(
                eventName,
                () => this.clearConversation()
            );

        });

        this.updateContext();

        this.setLoading(false);

        console.log(
            "AI disaster assistant initialized."
        );

    },


    // ==========================================
    // UPDATE CHAT CONTEXT
    // ==========================================

    updateContext() {

        const disaster =
            CONFIG.DISASTERS[AppState.disaster]?.name ||
            AppState.disaster;

        if (AppState.location) {

            this.context.textContent =
                `${AppState.location.name} | ${disaster}`;

        } else {

            this.context.textContent =
                `${disaster} | General guidance mode`;

        }

    },


    // ==========================================
    // AUTO RESIZE INPUT
    // ==========================================

    resizeInput() {

        this.input.style.height = "auto";

        this.input.style.height =
            `${Math.min(this.input.scrollHeight, 140)}px`;

    },


    // ==========================================
    // SCROLL CHAT TO BOTTOM
    // ==========================================

    scrollToBottom() {

        this.messages.scrollTop =
            this.messages.scrollHeight;

    },


    // ==========================================
    // REFRESH LUCIDE ICONS
    // ==========================================

    refreshIcons() {

        if (window.lucide) {

            lucide.createIcons();

        }

    },


    // ==========================================
    // CREATE CHAT MESSAGE
    // ==========================================

    createMessage(role, text) {

        const message =
            document.createElement("div");

        message.className =
            `message ${role}-message`;

        const avatar =
            document.createElement("div");

        avatar.className = "message-avatar";

        const icon =
            document.createElement("i");

        icon.setAttribute(

            "data-lucide",

            role === "user"
                ? "user"
                : "shield-check"

        );

        avatar.appendChild(icon);

        const content =
            document.createElement("div");

        content.className = "message-content";

        const name =
            document.createElement("strong");

        name.textContent =
            role === "user"
                ? "You"
                : "DisasterGuard AI";

        content.appendChild(name);

        const body =
            document.createElement("div");

        body.className = "chat-answer-text";

        if (role === "assistant") {

    this.renderAnswerText(body, text);

} else {

    body.textContent = text;

}

        content.appendChild(body);

        message.append(avatar, content);

        this.messages.appendChild(message);

        this.refreshIcons();

        this.scrollToBottom();

        return {

            message,

            content,

            body

        };

    },


    // ==========================================
    // SAFE ANSWER FORMATTING
    // ==========================================

        // ==========================================
    // SAFE INLINE MARKDOWN FORMATTING
    // ==========================================

    renderInlineText(container, text) {

        const pattern =
            /(\*\*[^*\n]+\*\*|\*[^*\n]+\*|`[^`\n]+`|\[(?:S|D)\d+\])/g;

        const parts = String(text).split(pattern);

        parts.forEach(part => {

            let element;

            if (/^\*\*[^*]+\*\*$/.test(part)) {

                element = document.createElement("strong");

                element.textContent = part.slice(2, -2);

            } else if (/^\*[^*]+\*$/.test(part)) {

                element = document.createElement("em");

                element.textContent = part.slice(1, -1);

            } else if (/^`[^`]+`$/.test(part)) {

                element = document.createElement("code");

                element.textContent = part.slice(1, -1);

            } else if (/^\[(S|D)\d+\]$/.test(part)) {

                element = document.createElement("span");

                element.className = "chat-inline-citation";

                element.textContent = part;

            } else {

                element = document.createTextNode(part);

            }

            container.appendChild(element);

        });

    },


    // ==========================================
    // SAFE MARKDOWN ANSWER FORMATTING
    // ==========================================

    renderAnswerText(container, text) {

        container.replaceChildren();

        const lines = String(text || "")
            .replace(/\r\n/g, "\n")
            .split("\n");

        let index = 0;

        const parseCells = line => {

            return line.trim()
                .replace(/^\|/, "")
                .replace(/\|$/, "")
                .split("|")
                .map(cell => cell.trim());

        };

        const isTableSeparator = line => {

            if (!line || !line.includes("|")) {

                return false;

            }

            return parseCells(line).every(
                cell => /^:?-{3,}:?$/.test(cell)
            );

        };

        while (index < lines.length) {

            const line = lines[index].trim();

            // Ignore empty lines

            if (!line) {

                index++;

                continue;

            }


            // Markdown headings

            const heading = line.match(
                /^(#{1,6})\s+(.+)$/
            );

            if (heading) {

                const level = Math.min(
                    heading[1].length + 1,
                    6
                );

                const element =
                    document.createElement(`h${level}`);

                this.renderInlineText(
                    element,
                    heading[2]
                );

                container.appendChild(element);

                index++;

                continue;

            }


            // Markdown tables

            if (
                line.includes("|") &&
                isTableSeparator(lines[index + 1])
            ) {

                const wrapper =
                    document.createElement("div");

                wrapper.className =
                    "chat-table-wrapper";

                const table =
                    document.createElement("table");

                table.className =
                    "chat-markdown-table";

                const thead =
                    document.createElement("thead");

                const headerRow =
                    document.createElement("tr");

                const headers = parseCells(line);

                headers.forEach(header => {

                    const th =
                        document.createElement("th");

                    th.scope = "col";

                    this.renderInlineText(th, header);

                    headerRow.appendChild(th);

                });

                thead.appendChild(headerRow);

                table.appendChild(thead);

                const tbody =
                    document.createElement("tbody");

                index += 2;

                while (
                    index < lines.length &&
                    lines[index].trim().includes("|")
                ) {

                    const cells =
                        parseCells(lines[index]);

                    if (cells.length !== headers.length) {

                        break;

                    }

                    const row =
                        document.createElement("tr");

                    cells.forEach(cell => {

                        const td =
                            document.createElement("td");

                        this.renderInlineText(td, cell);

                        row.appendChild(td);

                    });

                    tbody.appendChild(row);

                    index++;

                }

                table.appendChild(tbody);

                wrapper.appendChild(table);

                container.appendChild(wrapper);

                continue;

            }


            // Bullet points and numbered lists

            const unordered =
                /^[-*+]\s+(.+)$/;

            const ordered =
                /^\d+[.)]\s+(.+)$/;

            const isUnordered = unordered.test(line);

            const isOrdered = ordered.test(line);

            if (isUnordered || isOrdered) {

                const list = document.createElement(
                    isOrdered ? "ol" : "ul"
                );

                const pattern =
                    isOrdered ? ordered : unordered;

                if (isOrdered) {

                    list.start = parseInt(line, 10);

                }

                while (index < lines.length) {

                    const match =
                        lines[index].trim().match(pattern);

                    if (!match) break;

                    const item =
                        document.createElement("li");

                    this.renderInlineText(
                        item,
                        match[1]
                    );

                    list.appendChild(item);

                    index++;

                }

                container.appendChild(list);

                continue;

            }


            // Horizontal separator

            if (/^(-{3,}|\*{3,}|_{3,})$/.test(line)) {

                container.appendChild(
                    document.createElement("hr")
                );

                index++;

                continue;

            }


            // Normal paragraph

            const paragraph =
                document.createElement("p");

            this.renderInlineText(paragraph, line);

            container.appendChild(paragraph);

            index++;

        }

    },


    // ==========================================
    // CREATE SAFE SOURCE LINK
    // ==========================================

    getSafeURL(value) {

        if (
            typeof value !== "string" ||
            !value.trim()
        ) {

            return null;

        }

        try {

            const url = new URL(value);

            if (
                url.protocol === "https:" ||
                url.protocol === "http:"
            ) {

                return url.href;

            }

        } catch (error) {

            return null;

        }

        return null;

    },


    // ==========================================
    // RENDER SOURCE CITATIONS
    // ==========================================

    renderSources(container, sources, answer = "") {

    const citedIds = new Set(

        Array.from(

            String(answer).matchAll(
                /\[((?:S|D)\d+)\]/g
            ),

            match => match[1]

        )

    );

    const seenIds = new Set();

    sources = Array.isArray(sources)

        ? sources.filter(source => {

            const id =
                source.id ||
                source.source_id ||
                "";

            if (
                !citedIds.has(id) ||
                seenIds.has(id)
            ) {

                return false;

            }

            seenIds.add(id);

            return true;

        })

        : [];

        if (
            !Array.isArray(sources) ||
            sources.length === 0
        ) {

            return;

        }

        const section =
            document.createElement("div");

        section.className = "chat-sources";

        const heading =
            document.createElement("h4");

        heading.textContent = "Sources";

        section.appendChild(heading);

        sources.forEach(source => {

            const item =
                document.createElement("div");

            item.className = "chat-source-card";

            const sourceId =
                source.id ||
                source.source_id ||
                "";

            const title =
                source.title ||
                source.source ||
                "Reference";

            const sourceTitle =
                document.createElement("div");

            sourceTitle.className =
                "chat-source-title";

            const citation =
                document.createElement("span");

            citation.className =
                "chat-source-id";

            citation.textContent =
                sourceId
                    ? `[${sourceId}]`
                    : "Source";

            sourceTitle.appendChild(citation);

            const safeURL =
                this.getSafeURL(
                    source.url || source.source_url
                );

            if (safeURL) {

                const link =
                    document.createElement("a");

                link.href = safeURL;

                link.target = "_blank";

                link.rel = "noopener noreferrer";

                link.textContent = title;

                sourceTitle.appendChild(link);

            } else {

                const name =
                    document.createElement("span");

                name.textContent = title;

                sourceTitle.appendChild(name);

            }

            item.appendChild(sourceTitle);

            const details = [];

            if (
                source.page !== undefined &&
                source.page !== null
            ) {

                details.push(
                    `Page ${source.page}`
                );

            }

            if (source.category) {

                details.push(source.category);

            }

            if (Array.isArray(source.providers)) {

                details.push(
                    source.providers.join(", ")
                );

            }

            if (source.generated_at) {

                const date =
                    new Date(source.generated_at);

                if (!Number.isNaN(date.getTime())) {

                    details.push(

                        date.toLocaleString(
                            "en-IN",
                            {
                                timeZone: "Asia/Kolkata"
                            }
                        )

                    );

                }

            }

            if (details.length > 0) {

                const meta =
                    document.createElement("p");

                meta.className =
                    "chat-source-meta";

                meta.textContent =
                    details.join(" | ");

                item.appendChild(meta);

            }

            section.appendChild(item);

        });

        container.appendChild(section);

    },


    // ==========================================
    // RENDER RESPONSE INFORMATION
    // ==========================================

    renderResponseInfo(container, result) {

        const info =
            document.createElement("div");

        info.className = "chat-response-info";

        const labels = [];

        if (result.assessment_type) {

            labels.push(
                result.assessment_type
            );

        }

        if (result.ml_used === true) {

            labels.push("ML assessment used");

        } else if (result.ml_used === false) {

            labels.push("Data-based assessment");

        }

        if (result.forecast_days) {

            labels.push(
                `${result.forecast_days}-day outlook`
            );

        }

        if (result.llm_model || result.model) {

            labels.push(
                result.llm_model || result.model
            );

        }

        labels.forEach(label => {

            const tag =
                document.createElement("span");

            tag.className = "chat-info-tag";

            tag.textContent = label;

            info.appendChild(tag);

        });

        if (labels.length > 0) {

            container.appendChild(info);

        }

        if (result.disclaimer) {

            const disclaimer =
                document.createElement("p");

            disclaimer.className =
                "chat-answer-disclaimer";

            disclaimer.textContent =
                result.disclaimer;

            container.appendChild(disclaimer);

        }

    },


    // ==========================================
    // SHOW LOADING INDICATOR
    // ==========================================

    showLoadingMessage() {

        const loading =
            this.createMessage("assistant", "");

        loading.message.classList.add(
            "chat-loading-message"
        );

        loading.body.replaceChildren();

        const indicator =
            document.createElement("div");

        indicator.className =
            "chat-typing-indicator";

        for (let i = 0; i < 3; i++) {

            indicator.appendChild(
                document.createElement("span")
            );

        }

        const status =
            document.createElement("p");

        status.className =
            "chat-loading-text";

        status.textContent =
            AppState.location

                ? "Analyzing forecasts, disaster data and safety guidance..."

                : "Searching disaster preparedness documents...";

        loading.body.append(
            indicator,
            status
        );

        this.scrollToBottom();

        return loading.message;

    },


    // ==========================================
    // SET LOADING STATE
    // ==========================================

    setLoading(value) {

        this.isLoading = value;

        this.sendButton.disabled = value;

        this.input.disabled = value;

        this.form.setAttribute(
            "aria-busy",
            String(value)
        );

        document
            .querySelectorAll(".suggestion-button")
            .forEach(button => {

                button.disabled = value;

            });

        this.sendButton.replaceChildren();

        const icon =
            document.createElement("i");

        icon.setAttribute(

            "data-lucide",

            value ? "loader-circle" : "send"

        );

        if (value) {

            icon.classList.add(
                "chat-spinner"
            );

        }

        this.sendButton.appendChild(icon);

        this.refreshIcons();

    },


    // ==========================================
    // CONVERSATION HISTORY
    // ==========================================

    getConversationHistory() {

        return AppState.conversationHistory

            .slice(-this.MAX_HISTORY_MESSAGES)

            .map(message => ({

                role: message.role,

                content:
                    String(message.content)
                        .slice(0, 4000)

            }));

    },


    saveConversation(question, answer) {

        AppState.conversationHistory.push(

            {
                role: "user",
                content: question
            },

            {
                role: "assistant",
                content: answer
            }

        );

        AppState.conversationHistory =
            AppState.conversationHistory.slice(
                -this.MAX_HISTORY_MESSAGES
            );

    },


    // ==========================================
    // BUILD API REQUEST
    // ==========================================

    buildPayload(question) {

        const payload = {

            question: question,

            disaster_type: AppState.disaster,

            conversation_history:
                this.getConversationHistory()

        };

        if (AppState.location) {

            payload.latitude =
                AppState.location.latitude;

            payload.longitude =
                AppState.location.longitude;

            payload.location_name =
                AppState.location.name;

            payload.forecast_days =
                AppState.forecastDays;

        }

        return payload;

    },


    // ==========================================
    // SEND MESSAGE TO BACKEND
    // ==========================================

    async sendMessage() {

        if (this.isLoading) return;

        const question =
            this.input.value.trim();

        if (!question) return;

        if (
            question.length >
            this.MAX_QUESTION_LENGTH
        ) {

            this.createMessage(

                "assistant",

                "Please limit your question to 2,000 characters."

            );

            return;

        }

        const version =
            ++this.requestVersion;

        const payload =
            this.buildPayload(question);

        const hasLocation =
            Boolean(AppState.location);

        this.createMessage(
            "user",
            question
        );

        this.input.value = "";

        this.resizeInput();

        this.setLoading(true);

        const loadingMessage =
            this.showLoadingMessage();

        try {

            let result;

            // Location-specific intelligent assessment

            if (hasLocation) {

                result =
                    await API.askAssistant(payload);

            } else {

                // General RAG guidance

                result =
                    await API.askGeneralQuestion(
                        payload
                    );

            }

            // Ignore outdated responses

            if (
                version !== this.requestVersion
            ) {

                return;

            }

            loadingMessage.remove();

            if (
                !result ||
                typeof result.answer !== "string" ||
                !result.answer.trim()
            ) {

                throw new Error(
                    "No valid answer was received."
                );

            }

            if (
                result.status !== "success" &&
                result.status !==
                    "insufficient_information"
            ) {

                throw new Error(
                    "The assistant could not complete the request."
                );

            }

            const response =
                this.createMessage(

                    "assistant",

                    result.answer

                );

           this.renderSources(

    response.content,

    result.sources,

    result.answer

);

            this.renderResponseInfo(

                response.content,

                result

            );

            if (result.status === "success") {

                this.saveConversation(

                    question,

                    result.answer

                );

            }

            this.scrollToBottom();

            console.log(

                "Assistant response:",

                {
                    status: result.status,

                    disaster: result.disaster_type,

                    mlUsed: result.ml_used,

                    model:
                        result.llm_model ||
                        result.model,

                    citations:
                        result.citation_validation

                }

            );

        } catch (error) {

            if (
                version !== this.requestVersion
            ) {

                return;

            }

            loadingMessage.remove();

            const response =
                this.createMessage(

                    "assistant",

                    "I could not complete your request. " +
                    (error.message || "Please try again.")

                );

            response.message.classList.add(
                "chat-error-message"
            );

            // Allow the user to retry

            this.input.value = question;

            this.resizeInput();

            console.error(
                "Chatbot error:",
                error
            );

        } finally {

            if (
                version === this.requestVersion
            ) {

                this.setLoading(false);

                this.input.focus({
                    preventScroll: true
                });

                this.scrollToBottom();

            }

        }

    },


    // ==========================================
    // CLEAR CONVERSATION
    // ==========================================

    clearConversation() {

        // Invalidate any pending response

        this.requestVersion++;

        AppState.conversationHistory = [];

        this.messages.replaceChildren();

        this.input.value = "";

        this.resizeInput();

        this.setLoading(false);

        this.updateContext();

        const disaster =
            CONFIG.DISASTERS[AppState.disaster]?.name ||
            AppState.disaster;

        let greeting;

        if (AppState.location) {

            greeting =
                `Hello! Your selected location is **${AppState.location.name}**.\n\n` +

                `Disaster type: **${disaster}**.\n\n` +

                "Ask me about available forecasts, disaster assessments or recommended safety precautions.";

        } else {

            greeting =
                "Hello! I am your DisasterGuard AI assistant.\n\n" +

                "You can ask general disaster preparedness questions, or select a location for a location-specific assessment.";

        }

        this.createMessage(
            "assistant",
            greeting
        );

    }

};
