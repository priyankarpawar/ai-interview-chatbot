function getApiBaseUrl() {
    return localStorage.getItem("apiBaseUrl") || "http://127.0.0.1:8000/api/v1";
}

function getToken() {
    return localStorage.getItem("accessToken");
}

function setToken(token) {
    localStorage.setItem("accessToken", token);
}

function clearToken() {
    localStorage.removeItem("accessToken");
}

async function apiRequest(path, options = {}, authRequired = true) {
    const headers = {
        "Content-Type": "application/json",
        ...(options.headers || {})
    };

    if (authRequired) {
        const token = getToken();
        if (!token) {
            throw new Error("Authentication required. Please login.");
        }
        headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetch(`${getApiBaseUrl()}${path}`, {
        ...options,
        headers
    });

    if (response.status === 204) {
        return null;
    }

    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json")
        ? await response.json()
        : await response.text();

    if (!response.ok) {
        const errorMessage = typeof payload === "object" && payload?.detail
            ? payload.detail
            : `Request failed (${response.status})`;
        throw new Error(errorMessage);
    }

    return payload;
}
