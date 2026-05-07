const skillFields = ["skills", "programming_languages", "tools", "career_interest", "preferred_job_role"];

function fillSkillsForm(profile) {
    skillFields.forEach((field) => {
        const el = document.getElementById(field);
        el.value = profile?.[field] ?? "";
    });
}

async function loadSkillsPage() {
    requireAuth();
    bindLogoutButton();
    setActiveNav("skills");

    try {
        const profile = await apiRequest("/student/profile");
        fillSkillsForm(profile);
    } catch (_error) {
        fillSkillsForm(null);
    }

    document.getElementById("skillsForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        clearMessage("skillsMessage");

        const payload = {};
        skillFields.forEach((field) => {
            const value = document.getElementById(field).value.trim();
            payload[field] = value || null;
        });

        try {
            await apiRequest("/student/profile", {
                method: "PUT",
                body: JSON.stringify(payload)
            });
            showMessage("skillsMessage", "Skill profile updated.", "success");
        } catch (error) {
            showMessage("skillsMessage", error.message, "error");
        }
    });
}

document.addEventListener("DOMContentLoaded", loadSkillsPage);
