async function requireAdminAuth() {
    const token = getToken();
    if (!token) {
        window.location.href = "admin-login.html";
        return false;
    }

    try {
        await apiRequest("/admin/analytics");
        return true;
    } catch (_error) {
        clearToken();
        window.location.href = "admin-login.html";
        return false;
    }
}

function adminLogout() {
    clearToken();
    window.location.href = "admin-login.html";
}

function bindAdminLogoutButton() {
    const logoutBtn = document.getElementById("logoutBtn");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", adminLogout);
    }
}

function showMessage(elementId, message, type = "error") {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.className = `message show ${type}`;
    el.textContent = message;
}

function clearMessage(elementId) {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.className = "message";
    el.textContent = "";
}
