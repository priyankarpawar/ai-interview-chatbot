document.addEventListener("DOMContentLoaded", () => {
    if (getToken()) {
        window.location.href = "dashboard.html";
        return;
    }

    const baseUrlInput = document.getElementById("apiBaseUrl");
    const savedBase = localStorage.getItem("apiBaseUrl") || "http://127.0.0.1:8000/api/v1";
    baseUrlInput.value = savedBase;

    document.getElementById("loginForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        clearMessage("loginMessage");

        localStorage.setItem("apiBaseUrl", baseUrlInput.value.trim());

        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;

        try {
            const data = await apiRequest(
                "/auth/login",
                {
                    method: "POST",
                    body: JSON.stringify({ email, password })
                },
                false
            );

            setToken(data.access_token);
            window.location.href = "dashboard.html";
        } catch (error) {
            showMessage("loginMessage", error.message, "error");
        }
    });
});
