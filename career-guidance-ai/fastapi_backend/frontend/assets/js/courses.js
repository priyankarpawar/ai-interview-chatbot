function renderCourses(result) {
    const courses = result?.recommended_courses || [];
    renderList(
        "coursesList",
        courses.map((course) => `<div>${course}</div>`),
        "No course recommendations yet. Run skill gap analysis first."
    );
}

async function loadCoursesPage() {
    requireAuth();
    bindLogoutButton();
    setActiveNav("courses");

    let result = null;
    const cached = localStorage.getItem("latestSkillGap");
    if (cached) {
        result = JSON.parse(cached);
    }

    if (!result) {
        try {
            result = await apiRequest("/student/skill-gap");
            localStorage.setItem("latestSkillGap", JSON.stringify(result));
        } catch (error) {
            showMessage("coursesMessage", error.message, "error");
        }
    }

    renderCourses(result || { recommended_courses: [] });

    document.getElementById("refreshCoursesBtn").addEventListener("click", async () => {
        clearMessage("coursesMessage");
        try {
            const latest = await apiRequest("/student/skill-gap");
            localStorage.setItem("latestSkillGap", JSON.stringify(latest));
            renderCourses(latest);
            showMessage("coursesMessage", "Updated course recommendations.", "success");
        } catch (error) {
            showMessage("coursesMessage", error.message, "error");
        }
    });
}

document.addEventListener("DOMContentLoaded", loadCoursesPage);
