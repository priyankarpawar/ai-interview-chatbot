function splitSkills(value) {
    if (!value) return [];
    return value
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
}

async function loadDashboard() {
    requireAuth();
    bindLogoutButton();
    setActiveNav("dashboard");

    try {
        const profile = await apiRequest("/student/profile");

        document.getElementById("profileStatus").textContent = "Complete";
        const totalSkills = new Set([
            ...splitSkills(profile.skills),
            ...splitSkills(profile.programming_languages),
            ...splitSkills(profile.tools)
        ]).size;
        document.getElementById("skillCount").textContent = totalSkills || 0;
        document.getElementById("targetRole").textContent = profile.preferred_job_role || "Not Set";

        document.getElementById("profileSummary").innerHTML = `
            <p><strong>College:</strong> ${safe(profile.college_name)}</p>
            <p><strong>Degree:</strong> ${safe(profile.degree)} ${profile.branch ? `(${profile.branch})` : ""}</p>
            <p><strong>Career Interest:</strong> ${safe(profile.career_interest)}</p>
            <p><strong>Preferred Role:</strong> ${safe(profile.preferred_job_role)}</p>
        `;
    } catch (error) {
        document.getElementById("profileStatus").textContent = "Pending";
        document.getElementById("skillCount").textContent = "0";
        document.getElementById("targetRole").textContent = "Not Set";
        document.getElementById("profileSummary").innerHTML = `
            <p class="muted">Profile not completed yet. Please update your profile to unlock recommendations.</p>
        `;
    }

    try {
        const jobs = await apiRequest("/student/recommended-jobs");
        document.getElementById("recommendedJobsCount").textContent = jobs.length;
    } catch (_error) {
        document.getElementById("recommendedJobsCount").textContent = "0";
    }

    const latestSkillGap = localStorage.getItem("latestSkillGap");
    if (latestSkillGap) {
        const parsed = JSON.parse(latestSkillGap);
        document.getElementById("missingSkillCount").textContent = parsed.missing_skills?.length || 0;
    }
}

document.addEventListener("DOMContentLoaded", loadDashboard);
