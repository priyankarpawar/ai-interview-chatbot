function setActiveAdminNav(sectionName) {
    document.querySelectorAll(".nav-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.section === sectionName);
    });

    document.querySelectorAll(".section").forEach((section) => {
        section.classList.toggle("hidden", section.id !== `section-${sectionName}`);
    });
}

function toText(value) {
    return value ?? "-";
}

function toNumberOrNull(value) {
    const trimmed = value.trim();
    if (!trimmed) return null;
    const num = Number(trimmed);
    return Number.isFinite(num) ? num : null;
}

function setTableBody(tableBodyId, rowsHtml, emptyColspan = 1) {
    const tableBody = document.getElementById(tableBodyId);
    if (!tableBody) return;
    tableBody.innerHTML = rowsHtml || `<tr><td colspan=\"${emptyColspan}\" class=\"muted\">No data found.</td></tr>`;
}

async function loadAnalytics() {
    const data = await apiRequest("/admin/analytics");
    document.getElementById("totalStudents").textContent = data.total_students;
    document.getElementById("totalJobs").textContent = data.total_jobs;
    document.getElementById("totalApplications").textContent = data.total_applications;
    document.getElementById("profilesCompleted").textContent = data.students_with_profile;
}

async function loadStudentProfiles() {
    const students = await apiRequest("/admin/student-profiles");
    const rows = students.map((student) => `
        <tr>
            <td>${student.user_id}</td>
            <td>${toText(student.student_name)}</td>
            <td>${toText(student.student_email)}</td>
            <td>${toText(student.college_name)}</td>
            <td>${toText(student.preferred_job_role)}</td>
            <td>${toText(student.skills)}</td>
        </tr>
    `).join("");
    setTableBody("studentsTableBody", rows, 6);
}

async function loadSkillGapReports() {
    const reports = await apiRequest("/admin/skill-gap-reports");
    const rows = reports.map((report) => `
        <tr>
            <td>${report.report_id}</td>
            <td>${toText(report.student_name)}</td>
            <td>${toText(report.target_role)}</td>
            <td>${toText(report.missing_skills)}</td>
            <td>${toText(report.recommended_courses)}</td>
            <td>${new Date(report.created_at).toLocaleString()}</td>
        </tr>
    `).join("");
    setTableBody("gapTableBody", rows, 6);
}

async function loadJobs() {
    const jobs = await apiRequest("/admin/jobs");
    const rows = jobs.map((job) => `
        <tr>
            <td>${job.id}</td>
            <td>${toText(job.job_title)}</td>
            <td>${toText(job.company)}</td>
            <td>${toText(job.location)}</td>
            <td>${toText(job.salary_range)}</td>
            <td>
                <button class="btn-danger" data-action="delete-job" data-id="${job.id}">Delete</button>
            </td>
        </tr>
    `).join("");
    setTableBody("jobsTableBody", rows, 6);
}

async function loadSkills() {
    const skills = await apiRequest("/admin/skills");
    const rows = skills.map((skill) => `
        <tr>
            <td>${skill.id}</td>
            <td>${toText(skill.skill_name)}</td>
            <td>${toText(skill.category)}</td>
            <td>${toText(skill.description)}</td>
        </tr>
    `).join("");
    setTableBody("skillsTableBody", rows, 4);
}

async function loadCourses() {
    const courses = await apiRequest("/admin/courses");
    const rows = courses.map((course) => `
        <tr>
            <td>${course.id}</td>
            <td>${toText(course.course_name)}</td>
            <td>${toText(course.platform)}</td>
            <td>${toText(course.skill_id)}</td>
            <td>${toText(course.duration)}</td>
        </tr>
    `).join("");
    setTableBody("coursesTableBody", rows, 5);
}

async function submitJobForm(event) {
    event.preventDefault();
    clearMessage("jobsMessage");

    const payload = {
        job_title: document.getElementById("job_title").value.trim(),
        company: document.getElementById("job_company").value.trim() || null,
        location: document.getElementById("job_location").value.trim() || null,
        required_skills: document.getElementById("job_required_skills").value.trim() || null,
        salary_range: document.getElementById("job_salary").value.trim() || null,
        job_link: document.getElementById("job_link").value.trim() || null
    };

    try {
        await apiRequest("/admin/jobs", {
            method: "POST",
            body: JSON.stringify(payload)
        });
        event.target.reset();
        showMessage("jobsMessage", "Job added successfully.", "success");
        await Promise.all([loadJobs(), loadAnalytics()]);
    } catch (error) {
        showMessage("jobsMessage", error.message, "error");
    }
}

async function submitSkillForm(event) {
    event.preventDefault();
    clearMessage("skillsMessage");

    const payload = {
        skill_name: document.getElementById("skill_name").value.trim(),
        category: document.getElementById("skill_category").value.trim() || null,
        description: document.getElementById("skill_description").value.trim() || null
    };

    try {
        await apiRequest("/admin/skills", {
            method: "POST",
            body: JSON.stringify(payload)
        });
        event.target.reset();
        showMessage("skillsMessage", "Skill added successfully.", "success");
        await loadSkills();
    } catch (error) {
        showMessage("skillsMessage", error.message, "error");
    }
}

async function submitCourseForm(event) {
    event.preventDefault();
    clearMessage("coursesMessage");

    const payload = {
        course_name: document.getElementById("course_name").value.trim(),
        platform: document.getElementById("course_platform").value.trim() || null,
        skill_id: toNumberOrNull(document.getElementById("course_skill_id").value),
        course_link: document.getElementById("course_link").value.trim() || null,
        duration: document.getElementById("course_duration").value.trim() || null
    };

    try {
        await apiRequest("/admin/courses", {
            method: "POST",
            body: JSON.stringify(payload)
        });
        event.target.reset();
        showMessage("coursesMessage", "Course added successfully.", "success");
        await loadCourses();
    } catch (error) {
        showMessage("coursesMessage", error.message, "error");
    }
}

async function handleTableActions(event) {
    const target = event.target;
    if (target.dataset.action !== "delete-job") return;

    const jobId = target.dataset.id;
    try {
        await apiRequest(`/admin/jobs/${jobId}`, { method: "DELETE" });
        await Promise.all([loadJobs(), loadAnalytics()]);
    } catch (error) {
        showMessage("jobsMessage", error.message, "error");
    }
}

async function initAdminDashboard() {
    const allowed = await requireAdminAuth();
    if (!allowed) return;

    bindAdminLogoutButton();

    document.querySelectorAll(".nav-btn").forEach((button) => {
        button.addEventListener("click", () => {
            setActiveAdminNav(button.dataset.section);
        });
    });

    document.getElementById("jobForm").addEventListener("submit", submitJobForm);
    document.getElementById("skillForm").addEventListener("submit", submitSkillForm);
    document.getElementById("courseForm").addEventListener("submit", submitCourseForm);

    document.getElementById("jobsTableBody").addEventListener("click", handleTableActions);

    setActiveAdminNav("overview");

    try {
        await Promise.all([
            loadAnalytics(),
            loadStudentProfiles(),
            loadJobs(),
            loadSkills(),
            loadCourses(),
            loadSkillGapReports()
        ]);
    } catch (error) {
        showMessage("globalMessage", error.message, "error");
    }
}

document.addEventListener("DOMContentLoaded", initAdminDashboard);
