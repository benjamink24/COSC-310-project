import { apiUrl, errorMessageFromResponse } from "./api.js";
import { authHeaders, currentUser, isRestaurantUser } from "./session.js";

const reportSection = document.getElementById("restaurant-report");
const statusMessage = document.getElementById("restaurant-report-status");
const refreshButton = document.getElementById("refresh-restaurant-report");
const reportBody = document.getElementById("restaurant-report-body");

function addLine(parent, label, value) {
    const paragraph = document.createElement("p");
    const strong = document.createElement("strong");
    strong.textContent = `${label}: `;
    paragraph.append(strong, document.createTextNode(value));
    parent.appendChild(paragraph);
}

function renderReport(report) {
    reportBody.replaceChildren();
    const card = document.createElement("article");
    card.className = "order-card";

    const revenue = Number(report.revenue);
    addLine(
        card,
        "Revenue",
        Number.isFinite(revenue) ? `$${revenue.toFixed(2)}` : "Not available"
    );

    const best = report.highest_sales;
    addLine(
        card,
        "Highest sales",
        best && best.Name
            ? `${best.Name} (${best.sales ?? 0} sold)`
            : "None yet"
    );

    const counts = report.status && typeof report.status === "object"
        ? report.status
        : {};
    const countList = document.createElement("ul");
    Object.entries(counts).forEach(([status, count]) => {
        const item = document.createElement("li");
        item.textContent = `${status}: ${count}`;
        countList.appendChild(item);
    });
    if (countList.childElementCount === 0) {
        const item = document.createElement("li");
        item.textContent = "No status counts returned.";
        countList.appendChild(item);
    }
    card.appendChild(countList);
    reportBody.appendChild(card);
}

export async function loadRestaurantReport() {
    if (!isRestaurantUser() || !currentUser.accessToken) {
        return;
    }

    refreshButton.disabled = true;
    statusMessage.textContent = "Loading the restaurant report...";

    try {
        const response = await fetch(apiUrl("/restaurant-owners/reports"), {
            headers: authHeaders()
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        renderReport(await response.json());
        statusMessage.textContent = "Restaurant report is up to date.";
    } catch (error) {
        console.error("Could not load restaurant report:", error);
        reportBody.replaceChildren();
        statusMessage.textContent =
            `Could not load the restaurant report: ${error.message}`;
    } finally {
        refreshButton.disabled = false;
    }
}

export function initRestaurantReport() {
    if (!isRestaurantUser() || !reportSection) {
        return;
    }

    reportSection.hidden = false;
    refreshButton.addEventListener("click", () => loadRestaurantReport());
    loadRestaurantReport();
}
