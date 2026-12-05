import { apiUrl, errorMessageFromResponse } from "./api.js";
import { loadDeliveryAssignments } from "./delivery-assignment.js";
import { authHeaders, currentUser, isRestaurantUser } from "./session.js";

const ordersSection = document.getElementById("restaurant-orders");
const statusMessage = document.getElementById("restaurant-orders-status");
const refreshButton = document.getElementById("refresh-restaurant-orders");
const ordersList = document.getElementById("restaurant-orders-list");

async function reloadOrders(message) {
    await loadRestaurantOrders(message);
    await loadDeliveryAssignments();
}

async function markPreparing(order, button) {
    button.disabled = true;
    statusMessage.textContent = `Marking order ${order.orderId} as preparing...`;
    try {
        const response = await fetch(apiUrl("/order/update"), {
            method: "PUT",
            headers: authHeaders({ "Content-Type": "application/json" }),
            body: JSON.stringify({
                orderId: order.orderId,
                restaurantId: order.restaurantId,
                status: "preparing",
                active: order.active !== false,
                timestamp: order.timestamp
            })
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        await reloadOrders(`Order ${order.orderId} is preparing.`);
    } catch (error) {
        console.error("Could not mark order preparing:", error);
        statusMessage.textContent = `Could not mark preparing: ${error.message}`;
        button.disabled = false;
    }
}

async function markReadyForDelivery(order, button) {
    button.disabled = true;
    statusMessage.textContent = `Marking order ${order.orderId} ready for delivery...`;
    try {
        const response = await fetch(
            apiUrl(`/order/${encodeURIComponent(order.orderId)}/ready-for-delivery`),
            { method: "PUT", headers: authHeaders() }
        );
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        await reloadOrders(`Order ${order.orderId} is ready for delivery.`);
    } catch (error) {
        console.error("Could not mark order ready for delivery:", error);
        statusMessage.textContent = `Could not mark ready for delivery: ${error.message}`;
        button.disabled = false;
    }
}

function renderOrders(orders) {
    ordersList.replaceChildren();
    if (orders.length === 0) {
        const empty = document.createElement("p");
        empty.textContent = "No active orders.";
        ordersList.appendChild(empty);
        return;
    }

    orders.forEach(order => {
        const card = document.createElement("article");
        card.className = "order-card";
        const title = document.createElement("h3");
        title.textContent = `Order ${order.orderId}`;
        const details = document.createElement("p");
        details.textContent = `${order.status} · $${Number(order.total).toFixed(2)}`;
        card.append(title, details);

        const status = String(order.status || "").toLowerCase();
        if (status === "placed") {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = "Mark preparing";
            button.addEventListener("click", () => markPreparing(order, button));
            card.appendChild(button);
        } else if (status === "preparing") {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = "Ready for delivery";
            button.addEventListener("click", () => markReadyForDelivery(order, button));
            card.appendChild(button);
        }
        ordersList.appendChild(card);
    });
}

export async function loadRestaurantOrders(message) {
    if (!isRestaurantUser() || !currentUser.accessToken) {
        return;
    }

    refreshButton.disabled = true;
    statusMessage.textContent = "Loading active orders...";
    try {
        const response = await fetch(apiUrl("/order/active/restaurant/me"), {
            headers: authHeaders()
        });
        if (!response.ok) {
            throw new Error(await errorMessageFromResponse(response));
        }
        renderOrders(await response.json());
        statusMessage.textContent = message || "Active orders are up to date.";
    } catch (error) {
        console.error("Could not load restaurant orders:", error);
        ordersList.replaceChildren();
        statusMessage.textContent = `Could not load orders: ${error.message}`;
    } finally {
        refreshButton.disabled = false;
    }
}

export function initRestaurantOrders() {
    if (!isRestaurantUser() || !ordersSection) {
        return;
    }
    ordersSection.hidden = false;
    refreshButton.addEventListener("click", () => loadRestaurantOrders());
    loadRestaurantOrders();
}
