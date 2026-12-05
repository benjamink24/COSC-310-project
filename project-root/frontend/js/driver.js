import { apiUrl, errorMessageFromResponse } from "./api.js";
import { authHeaders, currentUser, isDriverUser } from "./session.js";

const driverSection = document.getElementById("driver-app");
const statusMessage = document.getElementById("driver-delivery-status");
const refreshButton = document.getElementById("refresh-driver-deliveries");
const deliveriesElement = document.getElementById("driver-deliveries");

function deliveryAction(delivery, label, path, successText) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", async () => {
        button.disabled = true;
        statusMessage.textContent = `${label} for delivery ${delivery.deliveryId}...`;
        try {
            const response = await fetch(
                apiUrl(`/deliveries/${encodeURIComponent(delivery.deliveryId)}/${path}`),
                { method: "POST", headers: authHeaders() }
            );
            if (!response.ok) {
                throw new Error(await errorMessageFromResponse(response));
            }
            await loadDriverDeliveries(successText);
        } catch (error) {
            console.error(`Could not ${label.toLowerCase()} delivery:`, error);
            statusMessage.textContent = `Could not ${label.toLowerCase()}: ${error.message}`;
            button.disabled = false;
        }
    });
    return button;
}

function renderDeliveries(deliveries) {
    deliveriesElement.replaceChildren();

    if (deliveries.length === 0) {
        const empty = document.createElement("p");
        empty.textContent = "No deliveries are assigned to you.";
        deliveriesElement.appendChild(empty);
        return;
    }

    deliveries.forEach(delivery => {
        const card = document.createElement("article");
        card.className = "order-card";

        const title = document.createElement("h3");
        title.textContent = `Delivery ${delivery.deliveryId}`;
        const details = document.createElement("p");
        details.textContent =
            `Order ${delivery.orderId} · ${delivery.status}`;
        card.append(title, details);

        const status = String(delivery.status || "").toLowerCase();
        if (status === "assigned") {
            card.append(deliveryAction(
                delivery,
                "Pick up",
                "dispatch",
                `Delivery ${delivery.deliveryId} is out for delivery.`
            ));
        } else if (status === "out for delivery") {
            card.append(deliveryAction(
                delivery,
                "Complete",
                "complete",
                `Delivery ${delivery.deliveryId} is delivered.`
            ));
        }

        deliveriesElement.appendChild(card);
    });
}

export async function loadDriverDeliveries(message) {
    if (!isDriverUser() || !currentUser.accessToken) {
        return;
    }

    refreshButton.disabled = true;
    statusMessage.textContent = "Loading your deliveries...";

    try {
        const response = await fetch(apiUrl("/deliveries/driver/me"), {
            headers: authHeaders()
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        renderDeliveries(await response.json());
        statusMessage.textContent = message || "Your deliveries are up to date.";
    } catch (error) {
        console.error("Could not load driver deliveries:", error);
        statusMessage.textContent =
            `Could not load deliveries: ${error.message}`;
    } finally {
        refreshButton.disabled = false;
    }
}

export function initDriverDeliveries() {
    if (!isDriverUser() || !driverSection) {
        return;
    }

    driverSection.hidden = false;
    refreshButton.addEventListener("click", () => loadDriverDeliveries());
    loadDriverDeliveries();
}
