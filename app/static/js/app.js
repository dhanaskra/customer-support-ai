
"use strict";

async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        credentials: "same-origin",
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {}),
        },
    });

    if (response.status === 401) {
        window.location.href = "/login";
        throw new Error("Your session has expired. Please sign in again.");
    }

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(data.detail || "The request could not be completed.");
    }

    return data;
}

function showMessage(elementId, message, isError = false) {
    const element = document.getElementById(elementId);

    if (!element) return;

    element.textContent = message;
    element.className = isError
        ? "message-area error-message"
        : "message-area success-message";
}

function addCell(row, value) {
    const cell = document.createElement("td");
    cell.textContent = value ?? "—";
    row.appendChild(cell);
}

async function loadTickets() {
    const body = document.getElementById("ticketTableBody");
    if (!body) return;

    body.replaceChildren();

    const status = document.getElementById("ticketStatus").value;
    const query = status ? `?status=${encodeURIComponent(status)}` : "";

    try {
        const tickets = await apiRequest(`/api/v1/tickets${query}`);

        document.getElementById("ticketCount").textContent =
            `${tickets.length} ticket(s)`;

        if (!tickets.length) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");
            cell.colSpan = 7;
            cell.textContent = "No tickets found.";
            row.appendChild(cell);
            body.appendChild(row);
            return;
        }

        tickets.forEach((ticket) => {
            const row = document.createElement("tr");

            addCell(row, `#${ticket.id}`);
            addCell(row, ticket.subject);
            addCell(row, ticket.intent);
            addCell(row, ticket.urgency);
            addCell(row, ticket.sentiment);
            addCell(row, ticket.status);

            const actionCell = document.createElement("td");
            const link = document.createElement("a");

            link.href = `/tickets/${ticket.id}`;
            link.textContent = "View details";
            link.className = "table-link";

            actionCell.appendChild(link);
            row.appendChild(actionCell);
            body.appendChild(row);
        });
    } catch (error) {
        document.getElementById("ticketCount").textContent = "";
        showMessage("ticketMessage", error.message, true);
    }
}

async function loadTicketDetails() {
    const subject = document.getElementById("ticketSubject");
    if (!subject) return;

    try {
        const ticket = await apiRequest(
            `/api/v1/tickets/${currentTicketId}`
        );

        subject.textContent = ticket.subject;
        document.getElementById("ticketStatusBadge").textContent =
            ticket.status;

        document.getElementById("ticketIntent").textContent =
            ticket.intent || "Not classified";

        document.getElementById("ticketUrgency").textContent =
            ticket.urgency || "Not classified";

        document.getElementById("ticketSentiment").textContent =
            ticket.sentiment || "Not classified";

        document.getElementById("ticketOrder").textContent =
            ticket.order_id ?? "Not linked";

        document.getElementById("ticketCustomer").textContent =
            ticket.customer_id;

        document.getElementById("ticketAgent").textContent =
            ticket.assigned_agent_id ?? "Unassigned";

        document.getElementById("ticketBody").textContent =
            ticket.body;

        document.getElementById("classificationReason").textContent =
            ticket.classification_reason || "No classification available yet.";
    } catch (error) {
        showMessage("detailMessage", error.message, true);
        subject.textContent = "Unable to load ticket";
    }
}

async function classifyTicket() {
    const button = document.querySelector(
        ".classification-section button"
    );

    if (button) {
        button.disabled = true;
        button.textContent = "Classifying...";
    }

    try {
        await apiRequest(
            `/api/v1/tickets/${currentTicketId}/classify`,
            { method: "POST" }
        );

        showMessage(
            "detailMessage",
            "AI classification completed successfully."
        );

        await loadTicketDetails();
    } catch (error) {
        showMessage("detailMessage", error.message, true);
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = "Run AI Classification";
        }
    }
}
window.loadTicketDetails = loadTicketDetails;


async function initReplyAssistant() {
    const ticketId = window.replyTicketId;
    const subject = document.getElementById("replyTicketSubject");

    if (!ticketId || !subject) return;

    try {
        const ticket = await apiRequest(`/api/v1/tickets/${ticketId}`);

        subject.textContent = ticket.subject;
        document.getElementById("replyTicketBody").textContent =
            ticket.body;

        document.getElementById("replyDraft").value =
            ticket.draft_response || "";

        if (ticket.draft_response) {
            showMessage(
                "replyMessage",
                "Existing reply draft loaded successfully."
            );
        }
    } catch (error) {
        showMessage("replyMessage", error.message, true);
        subject.textContent = "Unable to load ticket";
    }
}

function renderReplyCitations(citations) {
    const container = document.getElementById("replyCitations");

    if (!container) return;

    container.replaceChildren();

    if (!citations || citations.length === 0) {
        const message = document.createElement("p");
        message.textContent = "No relevant knowledge articles were found.";
        container.appendChild(message);
        return;
    }

    citations.forEach((citation) => {
        const article = document.createElement("div");
        article.className = "citation-item";

        const title = document.createElement("strong");
        title.textContent = citation.title;

        const details = document.createElement("p");
        details.textContent = [
            citation.category,
            citation.section_title,
            `Article ID: ${citation.article_id}`,
        ].filter(Boolean).join(" | ");

        article.appendChild(title);
        article.appendChild(details);
        container.appendChild(article);
    });
}

async function generateReplyDraft() {
    const button = document.querySelector(
        ".reply-actions .primary-button"
    );

    if (button) {
        button.disabled = true;
        button.textContent = "Generating...";
    }

    try {
        const result = await apiRequest(
            `/api/v1/tickets/${window.replyTicketId}/draft-response`,
            { method: "POST" }
        );

        document.getElementById("replyDraft").value =
            result.draft_response;

        renderReplyCitations(result.citations);

        showMessage(
            "replyMessage",
            "AI reply draft generated successfully. Please review it."
        );
    } catch (error) {
        showMessage("replyMessage", error.message, true);
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = "Generate AI Draft";
        }
    }
}

async function saveReplyDraft() {
    const draft = document.getElementById("replyDraft").value.trim();

    if (!draft) {
        showMessage(
            "replyMessage",
            "Please enter a reply before saving.",
            true
        );
        return;
    }

    try {
        await apiRequest(
            `/api/v1/tickets/${window.replyTicketId}/draft-response`,
            {
                method: "PUT",
                body: JSON.stringify({
                    draft_response: draft,
                }),
            }
        );

        showMessage(
            "replyMessage",
            "Reply draft saved successfully."
        );
    } catch (error) {
        showMessage("replyMessage", error.message, true);
    }
}

async function approveReplyDraft() {
    const draft = document.getElementById("replyDraft").value.trim();

    if (!draft) {
        showMessage(
            "replyMessage",
            "Generate or enter a reply before approval.",
            true
        );
        return;
    }

    try {
        // Save the latest edits before recording approval.
        await apiRequest(
            `/api/v1/tickets/${window.replyTicketId}/draft-response`,
            {
                method: "PUT",
                body: JSON.stringify({
                    draft_response: draft,
                }),
            }
        );

        const result = await apiRequest(
            `/api/v1/tickets/${window.replyTicketId}/approve-response`,
            { method: "POST" }
        );

        showMessage("replyMessage", result.message);
    } catch (error) {
        showMessage("replyMessage", error.message, true);
    }
}

window.initReplyAssistant = initReplyAssistant;
window.generateReplyDraft = generateReplyDraft;
window.saveReplyDraft = saveReplyDraft;
window.approveReplyDraft = approveReplyDraft;


function addChatBubble(message, sender) {
    const container = document.getElementById("chatMessages");
    const bubble = document.createElement("div");

    bubble.className = sender === "customer"
        ? "chat-bubble customer-bubble"
        : "chat-bubble assistant-bubble";

    bubble.textContent = message;
    container.appendChild(bubble);
    container.scrollTop = container.scrollHeight;
}

function renderAssistantReferences(citations) {
    const container = document.getElementById("assistantReferences");
    container.replaceChildren();

    const heading = document.createElement("h3");
    heading.textContent = "Knowledge Article References";
    container.appendChild(heading);

    if (!citations || citations.length === 0) {
        const message = document.createElement("p");
        message.textContent = "No knowledge article references for this response.";
        container.appendChild(message);
        return;
    }

    citations.forEach((citation) => {
        const article = document.createElement("div");
        article.className = "citation-item";

        const title = document.createElement("strong");
        title.textContent = citation.title;

        const details = document.createElement("p");
        details.textContent = [
            citation.category,
            citation.section_title,
            `Article ID: ${citation.article_id}`,
        ].filter(Boolean).join(" | ");

        article.appendChild(title);
        article.appendChild(details);
        container.appendChild(article);
    });
}

async function sendCustomerMessage(event) {
    event.preventDefault();

    const input = document.getElementById("customerMessage");
    const button = document.getElementById("sendMessageButton");
    const message = input.value.trim();

    if (message.length < 3) {
        showMessage(
            "assistantMessage",
            "Please enter at least 3 characters.",
            true
        );
        return;
    }

    addChatBubble(message, "customer");
    input.value = "";
    button.disabled = true;
    button.textContent = "Thinking...";

    try {
        const result = await apiRequest(
            "/api/v1/agent/chat",
            {
                method: "POST",
                body: JSON.stringify({ message }),
            }
        );

        addChatBubble(result.message, "assistant");
                if (result.escalation_required && result.ticket_id) {
            addChatBubble(
                `Your question has been escalated. Support ticket #${result.ticket_id}.`,
                "assistant"
            );
        }
        renderAssistantReferences(result.citations);

        if (result.order_details) {
            const details = document.createElement("pre");
            details.className = "order-result";
            details.textContent = JSON.stringify(
                result.order_details,
                null,
                2
            );

            document.getElementById("chatMessages").appendChild(details);
        }

        showMessage("assistantMessage", "");
    } catch (error) {
        addChatBubble(
            "Sorry, I could not process your request. Please try again.",
            "assistant"
        );
        showMessage("assistantMessage", error.message, true);
    } finally {
        button.disabled = false;
        button.textContent = "Send";
    }
}

function initCustomerAssistant() {
    const form = document.getElementById("assistantForm");

    if (form) {
        form.addEventListener("submit", sendCustomerMessage);
    }
}

window.initCustomerAssistant = initCustomerAssistant;
