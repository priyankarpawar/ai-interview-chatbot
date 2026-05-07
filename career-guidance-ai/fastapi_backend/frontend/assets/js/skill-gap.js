function renderSkillGap(result) {
    document.getElementById("targetRoleValue").textContent = result.target_role || "-";

    renderList(
        "currentSkillsList",
        (result.current_skills || []).map((skill) => `<span class=\"pill\">${skill}</span>`),
        "No current skills found."
    );

    renderList(
        "missingSkillsList",
        (result.missing_skills || []).map((skill) => `<span class=\"pill\">${skill}</span>`),
        "No missing skills. You are role-ready."
    );

    renderList(
        "recommendedCoursesList",
        (result.recommended_courses || []).map((course) => `<div>${course}</div>`),
        "No recommended courses for now."
    );
}

async function runSkillGapAnalysis() {
    clearMessage("skillGapMessage");
    try {
        const result = await apiRequest("/student/skill-gap");
        localStorage.setItem("latestSkillGap", JSON.stringify(result));
        renderSkillGap(result);
        showMessage("skillGapMessage", "Skill gap analysis completed.", "success");
    } catch (error) {
        showMessage("skillGapMessage", error.message, "error");
    }
}

async function loadSkillGapPage() {
    requireAuth();
    bindLogoutButton();
    setActiveNav("skill-gap");

    const cached = localStorage.getItem("latestSkillGap");
    if (cached) {
        renderSkillGap(JSON.parse(cached));
    }

    document.getElementById("runAnalysisBtn").addEventListener("click", runSkillGapAnalysis);
}

document.addEventListener("DOMContentLoaded", loadSkillGapPage);
