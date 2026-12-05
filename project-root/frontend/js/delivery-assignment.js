import { apiUrl, errorMessageFromResponse } from "./api.js";
import { currentUser, isRestaurantUser, ownerAuthHeaders } from "./session.js";

const assignmentSection = document.getElementById("delivery-assignment");
const statusMessage = document.getElementById("delivery-assignment-status");
const refreshButton = document.getElementById("refresh-delivery-assignments");
const availableDriversElement = document.getElementById("available-drivers");
const eligibleDeliveriesElement = document.getElementById("eligible-deliveries");

async function createDelivery(orderId, button) {
    button.disabled = true;
    statusMessage.textContent = `Creating delivery for order ${orderId}...`;

    try {
        const response = await fetch(apiUrl("/deliveries/"), {
            method: "POST",
            headers: ownerAuthHeaders({ "Content-Type": "application/json" }),
            body: JSON.stringify({ orderId })
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        await loadDeliveryAssignments(
            `Delivery created for order ${orderId}. Select a driver to assign it.`
        );
    } catch (error) {
        console.error("Could not create delivery:", error);
        statusMessage.textContent = `Could not create delivery: ${error.message}`;
    } finally {
        button.disabled = false;
    }
}

async function assignDriver(deliveryId, orderId, select, button) {
    if (!select.value) {
        statusMessage.textContent = "Select an available driver first.";
        return;
    }

    button.disabled = true;
    statusMessage.textContent = `Assigning a driver to order ${orderId}...`;

    try {
        const response = await fetch(
            apiUrl(`/deliveries/${encodeURIComponent(deliveryId)}/driver`),
            {
                method: "PUT",
                headers: ownerAuthHeaders({ "Content-Type": "application/json" }),
                body: JSON.stringify({ dId: Number(select.value) })
            }
        );
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        await loadDeliveryAssignments(`Driver assigned to order ${orderId}.`);
    } catch (error) {
        console.error("Could not assign delivery driver:", error);
        statusMessage.textContent = `Could not assign driver: ${error.message}`;
    } finally {
        button.disabled = false;
    }
}

function renderAvailableDrivers(drivers) {
    availableDriversElement.replaceChildren();

    if (drivers.length === 0) {
        const item = document.createElement("li");
        item.textContent = "No drivers are currently available.";
        availableDriversElement.appendChild(item);
        return;
    }

    drivers.forEach(driver => {
        const item = document.createElement("li");
        item.textContent = `${driver.firstName} ${driver.lastName}`;
        availableDriversElement.appendChild(item);
    });
}

function renderEligibleDeliveries(orders, drivers) {
    eligibleDeliveriesElement.replaceChildren();

    if (orders.length === 0) {
        const message = document.createElement("p");
        message.textContent = "No orders currently require a delivery assignment.";
        eligibleDeliveriesElement.appendChild(message);
        return;
    }

    orders.forEach(order => {
        const card = document.createElement("article");
        card.className = "order-card delivery-assignment-card";

        const heading = document.createElement("h4");
        heading.textContent = `Order ${order.orderId}`;
        card.appendChild(heading);

        const details = document.createElement("p");
        details.textContent = order.deliveryId === null
            ? `Order is ${order.orderStatus}. Create its delivery to assign a driver.`
            : `Delivery ${order.deliveryId} is ${order.deliveryStatus}.`;
        card.appendChild(details);

        if (order.deliveryId === null) {
            const createButton = document.createElement("button");
            createButton.type = "button";
            createButton.textContent = "Create Delivery";
            createButton.addEventListener("click", () => {
                createDelivery(order.orderId, createButton);
            });
            card.appendChild(createButton);
        } else {
            const select = document.createElement("select");
            select.setAttribute(
                "aria-label",
                `Available driver for order ${order.orderId}`
            );
            const placeholder = document.createElement("option");
            placeholder.value = "";
            placeholder.textContent = "Select an available driver";
            select.appendChild(placeholder);

            drivers.forEach(driver => {
                const option = document.createElement("option");
                option.value = String(driver.dId);
                option.textContent = `${driver.firstName} ${driver.lastName}`;
                select.appendChild(option);
            });

            const assignButton = document.createElement("button");
            assignButton.type = "button";
            assignButton.textContent = "Assign Driver";
            assignButton.disabled = drivers.length === 0;
            assignButton.addEventListener("click", () => {
                assignDriver(order.deliveryId, order.orderId, select, assignButton);
            });

            card.append(select, assignButton);
        }

        eligibleDeliveriesElement.appendChild(card);
    });
}

export async function loadDeliveryAssignments(message) {
    if (!isRestaurantUser() || !currentUser.accessToken) {
        return;
    }

    refreshButton.disabled = true;
    statusMessage.textContent = "Loading delivery assignment information...";

    try {
        const [eligibleResponse, driversResponse] = await Promise.all([
            fetch(apiUrl("/deliveries/restaurant/me/eligible"), {
                headers: ownerAuthHeaders()
            }),
            fetch(apiUrl("/deliveries/restaurant/me/available-drivers"), {
                headers: ownerAuthHeaders()
            })
        ]);
        if (!eligibleResponse.ok) {
            throw new Error(await errorMessageFromResponse(eligibleResponse));
        }
        if (!driversResponse.ok) {
            throw new Error(await errorMessageFromResponse(driversResponse));
        }

        const [orders, drivers] = await Promise.all([
            eligibleResponse.json(),
            driversResponse.json()
        ]);
        renderAvailableDrivers(drivers);
        renderEligibleDeliveries(orders, drivers);
        statusMessage.textContent = message || "Delivery assignments are up to date.";
    } catch (error) {
        console.error("Could not load delivery assignments:", error);
        statusMessage.textContent =
            `Could not load delivery assignments: ${error.message}`;
    } finally {
        refreshButton.disabled = false;
    }
}

function renderRestaurantDeliveries(deliveries) {
    const list = document.getElementById("restaurant-deliveries-list");
    list.replaceChildren();
    if (!Array.isArray(deliveries) || deliveries.length === 0) {
        list.textContent = "No deliveries match this view.";
        return;
    }
    deliveries.forEach(delivery => {
        const card = document.createElement("article");
        card.className = "order-card";
        const heading = document.createElement("h3");
        heading.textContent = `Delivery ${delivery.deliveryId}`;
        const details = document.createElement("p");
        details.textContent =
            `Order ${delivery.orderId} · ${delivery.status}` +
            (delivery.driverName ? ` · ${delivery.driverName}` : "");
        card.append(heading, details);
        list.appendChild(card);
    });
}

async function loadRestaurantDeliveries() {
    const statusMessage = document.getElementById("restaurant-deliveries-status");
    const button = document.getElementById("load-restaurant-deliveries");
    const filter = document.getElementById("restaurant-delivery-status-filter").value.trim();
    const query = filter ? `?status=${encodeURIComponent(filter)}` : "";
    button.disabled = true;
    statusMessage.textContent = "Loading deliveries...";
    try {
        const response = await fetch(apiUrl(`/deliveries/restaurant/me${query}`), {
            headers: ownerAuthHeaders()
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        const deliveries = await response.json();
        renderRestaurantDeliveries(deliveries);
        statusMessage.textContent = `Loaded ${deliveries.length} delivery(s).`;
    } catch (error) {
        console.error("Could not load restaurant deliveries:", error);
        statusMessage.textContent = `Could not load deliveries: ${error.message}`;
    } finally {
        button.disabled = false;
    }
}

export function initDeliveryAssignment() {
    if (!isRestaurantUser()) {
        return;
    }

    assignmentSection.hidden = false;
    document.getElementById("restaurant-deliveries").hidden = false;
    refreshButton.addEventListener("click", () => loadDeliveryAssignments());
    document.getElementById("load-restaurant-deliveries")
        .addEventListener("click", loadRestaurantDeliveries);
    loadDeliveryAssignments();
}
