const profileFields = [
    "phone",
    "date_of_birth",
    "college_name",
    "degree",
    "branch",
    "current_year",
    "cgpa",
    "skills",
    "programming_languages",
    "tools",
    "projects",
    "github_link",
    "linkedin_link",
    "career_interest",
    "preferred_job_role"
];

function populateForm(data) {
    profileFields.forEach((field) => {
        const element = document.getElementById(field);
        if (!element) return;
        element.value = data?.[field] ?? "";
    });
}

function formToPayload() {
    const payload = {};
    profileFields.forEach((field) => {
        const value = document.getElementById(field).value.trim();
        if (!value) {
            payload[field] = null;
            return;
        }
        if (field === "current_year") {
            payload[field] = Number.parseInt(value, 10);
        } else if (field === "cgpa") {
            payload[field] = Number.parseFloat(value);
        } else {
            payload[field] = value;
        }
    });
    return payload;
}

async function loadProfilePage() {
    requireAuth();
    bindLogoutButton();
    setActiveNav("profile");

    try {
        const data = await apiRequest("/student/profile");
        populateForm(data);
    } catch (_error) {
        populateForm(null);
    }

    document.getElementById("profileForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        clearMessage("profileMessage");

        try {
            const payload = formToPayload();
            await apiRequest("/student/profile", {
                method: "PUT",
                body: JSON.stringify(payload)
            });
            showMessage("profileMessage", "Profile saved successfully.", "success");
        } catch (error) {
            showMessage("profileMessage", error.message, "error");
        }
    });
}

document.addEventListener("DOMContentLoaded", loadProfilePage);
