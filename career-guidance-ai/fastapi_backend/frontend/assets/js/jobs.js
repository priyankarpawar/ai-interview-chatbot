function jobTemplate(job) {
    const scorePercent = Math.round((job.match_score || 0) * 100);
    const salary = job.salary_range || "Not disclosed";
    const location = job.location || "Remote/NA";

    return `
        <div class="row">
            <div>
                <h4>${job.job_title}</h4>
                <div class="muted">${safe(job.company)} | ${location}</div>
                <div class="muted">Salary: ${salary}</div>
                <div class="pill">Match ${scorePercent}%</div>
                ${job.job_link ? `<div><a class="text-link" href="${job.job_link}" target="_blank" rel="noreferrer">View Job Link</a></div>` : ""}
            </div>
            <button class="btn-primary" data-job-id="${job.id}">Apply</button>
        </div>
    `;
}

async function applyForJob(jobId, button) {
    clearMessage("jobsMessage");
    try {
        await apiRequest(`/student/jobs/${jobId}/apply`, {
            method: "POST"
        });
        button.disabled = true;
        button.textContent = "Applied";
        showMessage("jobsMessage", "Application submitted successfully.", "success");
    } catch (error) {
        showMessage("jobsMessage", error.message, "error");
    }
}

async function loadJobs() {
    try {
        const jobs = await apiRequest("/student/recommended-jobs");
        renderList(
            "jobsList",
            jobs.map((job) => jobTemplate(job)),
            "No job matches right now. Update skills or run skill-gap analysis."
        );

        document.querySelectorAll("button[data-job-id]").forEach((btn) => {
            btn.addEventListener("click", () => applyForJob(btn.dataset.jobId, btn));
        });
    } catch (error) {
        showMessage("jobsMessage", error.message, "error");
        renderList("jobsList", [], "Unable to load jobs.");
    }
}

async function loadJobsPage() {
    requireAuth();
    bindLogoutButton();
    setActiveNav("jobs");

    await loadJobs();

    document.getElementById("refreshJobsBtn").addEventListener("click", loadJobs);
}

document.addEventListener("DOMContentLoaded", loadJobsPage);
