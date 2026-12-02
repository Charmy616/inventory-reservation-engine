
const API = "";

const $ = (id) => document.getElementById(id);

async function request(url, options = {}) {
    const response = await fetch(API + url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(data.detail || data.message || "Something went wrong");
    }

    return data;
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function showMessage(message, type = "success") {
    const box = $("message");
    box.textContent = message;
    box.className = "message " + type;

    setTimeout(() => {
        box.className = "message";
    }, 5000);
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "—";

    return date.toLocaleString();
}

async function loadInventory() {
    const items = await request("/inventory");

    const total = items.reduce((sum, item) => sum + item.total_quantity, 0);
    const reserved = items.reduce((sum, item) => sum + item.reserved_quantity, 0);
    const available = items.reduce((sum, item) => sum + item.available_quantity, 0);

    $("totalStock").textContent = total.toLocaleString();
    $("reservedStock").textContent = reserved.toLocaleString();
    $("availableStock").textContent = available.toLocaleString();

    const table = $("inventoryTable");

    if (!items.length) {
        table.innerHTML = `<tr><td colspan="5" class="empty">No inventory added yet.</td></tr>`;
    } else {
        table.innerHTML = items.map(item => `
            <tr>
                <td><strong>${escapeHTML(item.fabric_name)}</strong></td>
                <td>${item.total_quantity}</td>
                <td>${item.reserved_quantity}</td>
                <td>${item.available_quantity}</td>
                <td>
                    <button class="table-action delete-action"
                        onclick="deleteInventory(${item.id})">
                        Delete
                    </button>
                </td>
            </tr>
        `).join("");
    }

    const select = $("inventorySelect");
    const previousValue = select.value;

    select.innerHTML = `<option value="">Select fabric</option>` +
        items.map(item => `
            <option value="${item.id}">
                ${escapeHTML(item.fabric_name)} — ${item.available_quantity} available
            </option>
        `).join("");

    if (items.some(item => String(item.id) === previousValue)) {
        select.value = previousValue;
    }

    return items;
}

async function loadReservations() {
    const items = await request("/reservations");

    const active = items.filter(item => item.status === "ACTIVE").length;
    $("activeReservations").textContent = active;

    const table = $("reservationTable");

    if (!items.length) {
        table.innerHTML = `<tr><td colspan="5" class="empty">No reservations yet.</td></tr>`;
        return;
    }

    table.innerHTML = items.map(item => {
        const status = String(item.status || "UNKNOWN").toUpperCase();
        const badgeClass = status === "ACTIVE"
            ? "badge-active"
            : status === "EXPIRED"
                ? "badge-expired"
                : "badge-other";

        return `
            <tr>
                <td><strong>${escapeHTML(item.order_id)}</strong></td>
                <td>${item.inventory_id}</td>
                <td>${item.quantity}</td>
                <td>${formatDate(item.expires_at)}</td>
                <td><span class="badge ${badgeClass}">${escapeHTML(status)}</span></td>
            </tr>
        `;
    }).join("");
}

async function loadDeletedInventory() {
    const items = await request("/deleted-inventory");
    const table = $("deletedTable");

    if (!items.length) {
        table.innerHTML = `<tr><td colspan="4" class="empty">No deleted inventory.</td></tr>`;
        return;
    }

    table.innerHTML = items.map(item => `
        <tr>
            <td><strong>${escapeHTML(item.fabric_name)}</strong></td>
            <td>${item.total_quantity}</td>
            <td>${formatDate(item.deleted_at)}</td>
            <td>
                <button class="table-action"
                    onclick="restoreInventory(${item.id})">
                    Restore
                </button>
            </td>
        </tr>
    `).join("");
}

async function loadDashboard() {
    try {
        await Promise.all([
            loadInventory(),
            loadReservations(),
            loadDeletedInventory()
        ]);

        $("connectionStatus").textContent = "Connected";
    } catch (error) {
        $("connectionStatus").textContent = "Connection error";
        showMessage(error.message, "error");
    }
}

$("inventoryForm").addEventListener("submit", async (event) => {
    event.preventDefault();

    const fabric_name = $("fabricName").value.trim();
    const total_quantity = Number($("fabricQuantity").value);

    try {
        await request("/inventory", {
            method: "POST",
            body: JSON.stringify({ fabric_name, total_quantity })
        });

        $("inventoryForm").reset();
        await loadDashboard();
        showMessage("Inventory added successfully!");
    } catch (error) {
        showMessage(error.message, "error");
    }
});

$("reservationForm").addEventListener("submit", async (event) => {
    event.preventDefault();

    const inventory_id = Number($("inventorySelect").value);
    const order_id = $("orderId").value.trim();
    const quantity = Number($("reserveQuantity").value);
    const duration_minutes = Number($("duration").value);

    try {
        await request("/reservations", {
            method: "POST",
            body: JSON.stringify({
                inventory_id,
                order_id,
                quantity,
                duration_minutes
            })
        });

        $("reservationForm").reset();
        $("duration").value = 30;

        await loadDashboard();
        showMessage("Stock reserved successfully!");
    } catch (error) {
        showMessage(error.message, "error");
    }
});

async function deleteInventory(id) {
    if (!confirm("Do you want to soft-delete this inventory?")) return;

    try {
        await request(`/inventory/${id}`, { method: "DELETE" });
        await loadDashboard();
        showMessage("Inventory soft-deleted successfully.");
    } catch (error) {
        showMessage(error.message, "error");
    }
}

async function restoreInventory(id) {
    try {
        await request(`/inventory/${id}/restore`, { method: "POST" });
        await loadDashboard();
        showMessage("Inventory restored successfully.");
    } catch (error) {
        showMessage(error.message, "error");
    }
}

loadDashboard();
