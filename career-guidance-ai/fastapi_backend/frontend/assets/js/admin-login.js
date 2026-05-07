document.addEventListener("DOMContentLoaded", () => {
    const apiBaseInput = document.getElementById("apiBaseUrl");
    apiBaseInput.value = getApiBaseUrl();

    if (getToken()) {
        apiRequest("/admin/analytics")
            .then(() => {
                window.location.href = "admin-dashboard.html";
            })
            .catch(() => {
                clearToken();
            });
    }

    document.getElementById("adminLoginForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        clearMessage("adminLoginMessage");

        localStorage.setItem("apiBaseUrl", apiBaseInput.value.trim());

        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;

        try {
            const tokenData = await apiRequest(
                "/auth/login",
                {
                    method: "POST",
                    body: JSON.stringify({ email, password })
                },
                false
            );
            setToken(tokenData.access_token);

            await apiRequest("/admin/analytics");
            window.location.href = "admin-dashboard.html";
        } catch (error) {
            clearToken();
            showMessage("adminLoginMessage", error.message, "error");
        }
    });
});
