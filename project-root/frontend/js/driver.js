import { apiUrl, errorMessageFromResponse } from "./api.js";
import { authHeaders, clearSession, currentUser, isDriverUser } from "./session.js";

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

async function loadDriverProfile() {
    const status = document.getElementById("driver-profile-status");
    status.textContent = "Loading your profile...";
    try {
        const response = await fetch(apiUrl("/driver/me"), { headers: authHeaders() });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        const driver = await response.json();
        const form = document.getElementById("driver-profile-form");
        form.elements.firstName.value = driver.firstName ?? "";
        form.elements.lastName.value = driver.lastName ?? "";
        form.elements.Address.value = driver.Address ?? "";
        form.elements.emailAddress.value = driver.emailAddress ?? "";
        form.elements.phoneNumber.value = driver.phoneNumber ?? "";
        form.elements.username.value = currentUser.username ?? "";
        status.textContent = "Your driver profile is loaded.";
    } catch (error) {
        console.error("Could not load driver profile:", error);
        status.textContent = `Could not load your profile: ${error.message}`;
    }
}

async function updateDriverProfile(event) {
    event.preventDefault();
    const status = document.getElementById("driver-profile-status");
    const form = event.currentTarget;
    const submitButton = form.querySelector("button[type='submit']");
    submitButton.disabled = true;
    status.textContent = "Saving profile...";
    try {
        const response = await fetch(apiUrl("/driver/me"), {
            method: "PUT",
            headers: authHeaders({ "Content-Type": "application/json" }),
            body: JSON.stringify({
                firstName: form.elements.firstName.value.trim(),
                lastName: form.elements.lastName.value.trim(),
                Address: form.elements.Address.value.trim(),
                emailAddress: form.elements.emailAddress.value.trim(),
                phoneNumber: form.elements.phoneNumber.value.trim(),
                username: form.elements.username.value.trim(),
                password: form.elements.password.value
            })
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        form.elements.password.value = "";
        status.textContent = "Profile updated.";
    } catch (error) {
        console.error("Could not update driver profile:", error);
        status.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
}

async function deactivateDriver() {
    const status = document.getElementById("driver-profile-status");
    status.textContent = "Deactivating account...";
    try {
        const response = await fetch(apiUrl("/driver/deactivate"), {
            method: "POST",
            headers: authHeaders()
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        clearSession();
        window.location.replace("login.html");
    } catch (error) {
        console.error("Could not deactivate driver:", error);
        status.textContent = error.message;
    }
}

export function initDriverDeliveries() {
    if (!isDriverUser() || !driverSection) {
        return;
    }

    driverSection.hidden = false;
    refreshButton.addEventListener("click", () => loadDriverDeliveries());
    document.getElementById("driver-profile-form").addEventListener("submit", updateDriverProfile);
    document.getElementById("deactivate-driver-button").addEventListener("click", deactivateDriver);
    loadDriverProfile();
    loadDriverDeliveries();
}
