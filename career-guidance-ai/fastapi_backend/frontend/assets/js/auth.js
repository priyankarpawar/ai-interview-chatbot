function requireAuth() {
    if (!getToken()) {
        window.location.href = "index.html";
    }
}

function logout() {
    clearToken();
    localStorage.removeItem("latestSkillGap");
    window.location.href = "index.html";
}

function bindLogoutButton() {
    const logoutBtn = document.getElementById("logoutBtn");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", logout);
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
