(function () {
    const aiInsights = document.getElementById("aiInsights");
    if (!aiInsights) {
        return;
    }

    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

    const messageBox = document.getElementById("aiMessage");
    const skillGapResult = document.getElementById("skillGapResult");
    const recommendationResult = document.getElementById("recommendationResult");
    const salaryResult = document.getElementById("salaryResult");
    const learningPathResult = document.getElementById("learningPathResult");
    const interviewPrepResult = document.getElementById("interviewPrepResult");
    const interviewHistoryResult = document.getElementById("interviewHistoryResult");

    const runSkillGapBtn = document.getElementById("runSkillGapBtn");
    const runRecommendationsBtn = document.getElementById("runRecommendationsBtn");
    const runSalaryBtn = document.getElementById("runSalaryBtn");
    const runLearningPathBtn = document.getElementById("runLearningPathBtn");
    const runInterviewPrepBtn = document.getElementById("runInterviewPrepBtn");
    const loadInterviewHistoryBtn = document.getElementById("loadInterviewHistoryBtn");

    function setMessage(text, kind) {
        messageBox.textContent = text;
        messageBox.className = "ai-message";
        if (kind) {
            messageBox.classList.add(`ai-message-${kind}`);
        }
    }

    function setLoading(button, loading) {
        if (!button) {
            return;
        }
        button.disabled = loading;
        if (loading) {
            button.dataset.originalLabel = button.textContent;
            button.textContent = "Loading...";
            return;
        }
        if (button.dataset.originalLabel) {
            button.textContent = button.dataset.originalLabel;
        }
    }

    async function fetchJson(path) {
        const response = await fetch(path, {
            method: "GET",
            headers: {
                "Accept": "application/json",
            },
            credentials: "same-origin",
        });

        const payload = await response.json().catch(() => ({}));
        if (!response.ok || payload.status === "error") {
            const message = payload.message || `Request failed (${response.status})`;
            throw new Error(message);
        }
        return payload;
    }

    async function postJson(path, body) {
        const response = await fetch(path, {
            method: "POST",
            headers: {
                "Accept": "application/json",
                "Content-Type": "application/json",
                "X-CSRF-Token": csrfToken,
            },
            credentials: "same-origin",
            body: JSON.stringify(body || {}),
        });

        const payload = await response.json().catch(() => ({}));
        if (!response.ok || payload.status === "error") {
            const message = payload.message || `Request failed (${response.status})`;
            throw new Error(message);
        }
        return payload;
    }

    function renderSkillGap(payload) {
        const readinessPercent = Math.round((payload.readiness_score || 0) * 100);
        const weightedReadinessPercent = Math.round((payload.proficiency_weighted_readiness || 0) * 100);
        const requiredSkills = (payload.required_skills || []).join(", ") || "-";
        const matchedSkills = (payload.matched_skills || []).join(", ") || "-";
        const missingSkills = (payload.missing_skills || []).join(", ") || "-";
        const proficiency = payload.current_skill_proficiency || {};

        const proficiencyRows = Object.keys(proficiency).length
            ? Object.entries(proficiency)
                .map(([skill, level]) => `<div><span class="data-label">${skill}</span>${level}</div>`)
                .join("")
            : "<div><span class='data-label'>Proficiency</span>Not specified</div>";

        skillGapResult.innerHTML = `
            <div><span class="data-label">Target Role</span>${payload.target_role || "-"}</div>
            <div><span class="data-label">Resolution</span>${payload.resolution_mode || "-"}</div>
            <div><span class="data-label">Readiness</span>${readinessPercent}%</div>
            <div><span class="data-label">Weighted Readiness</span>${weightedReadinessPercent}%</div>
            <div><span class="data-label">Required Skills</span>${requiredSkills}</div>
            <div><span class="data-label">Matched Skills</span>${matchedSkills}</div>
            <div><span class="data-label">Missing Skills</span>${missingSkills}</div>
            <div style="margin-top:0.5rem;"><span class="data-label">Skill Proficiency</span></div>
            ${proficiencyRows}
        `;
    }

    function renderRecommendations(payload) {
        const recommendations = payload.recommendations || [];
        if (!recommendations.length) {
            recommendationResult.textContent = "No matching jobs found for current profile skills.";
            return;
        }

        recommendationResult.innerHTML = recommendations.map((job) => {
            const missing = (job.missing_skills || []).join(", ") || "-";
            const required = (job.required_skills || []).join(", ") || "-";
            const salary = `${job.min_salary} - ${job.max_salary}`;
            const score = Math.round((job.match_score || 0) * 100);
            const preferenceScore = Math.round((job.preference_score || 0) * 100);
            const alreadyApplied = !!job.already_applied;
            const preferenceAlignment = job.preference_alignment || {};

            return `
                <div class="ai-job-item">
                    <strong>${job.job_title}</strong>
                    <div><span class="data-label">Match</span>${score}%</div>
                    <div><span class="data-label">Preference Fit</span>${preferenceScore}%</div>
                    <div><span class="data-label">Experience</span>${job.experience_level || "-"}</div>
                    <div><span class="data-label">Location</span>${job.location || "-"}</div>
                    <div><span class="data-label">Work Mode</span>${job.work_mode || "-"}</div>
                    <div><span class="data-label">Company Type</span>${job.company_type || "-"}</div>
                    <div><span class="data-label">Salary</span>${salary}</div>
                    <div><span class="data-label">Required</span>${required}</div>
                    <div><span class="data-label">Missing</span>${missing}</div>
                    <div><span class="data-label">Preference Checks</span>
                        location=${preferenceAlignment.location === true ? "yes" : preferenceAlignment.location === false ? "no" : "n/a"},
                        mode=${preferenceAlignment.work_mode === true ? "yes" : preferenceAlignment.work_mode === false ? "no" : "n/a"},
                        company=${preferenceAlignment.company_type === true ? "yes" : preferenceAlignment.company_type === false ? "no" : "n/a"},
                        salary=${preferenceAlignment.salary_floor === true ? "yes" : preferenceAlignment.salary_floor === false ? "no" : "n/a"}
                    </div>
                    <div class="actions" style="margin-top: 0.6rem;">
                        <button
                            type="button"
                            class="btn btn-primary apply-job-btn"
                            data-job-id="${job.id}"
                            ${alreadyApplied ? "disabled" : ""}
                        >${alreadyApplied ? "Applied" : "Apply"}</button>
                    </div>
                </div>
            `;
        }).join("");
    }

    function renderSalary(payload) {
        const context = payload.context || {};
        const band = payload.confidence_band || {};
        const influenceRows = (payload.feature_influence || []).map((item) => (
            `<div><span class="data-label">${item.feature}</span>${Math.round((item.share || 0) * 100)}%</div>`
        )).join("");

        salaryResult.innerHTML = `
            <div><span class="data-label">Target Role</span>${payload.target_role || "-"}</div>
            <div><span class="data-label">Source</span>${payload.source || "-"}</div>
            <div><span class="data-label">Predicted Min</span>${payload.predicted_min ?? "-"}</div>
            <div><span class="data-label">Predicted Max</span>${payload.predicted_max ?? "-"}</div>
            <div><span class="data-label">Predicted Mid</span>${payload.predicted_mid ?? "-"}</div>
            <div><span class="data-label">Confidence</span>${payload.confidence_label || "-"} (${Math.round((payload.confidence_score || 0) * 100)}%)</div>
            <div><span class="data-label">Confidence Band</span>${band.lower_mid ?? "-"} - ${band.upper_mid ?? "-"}</div>
            <div><span class="data-label">Training Rows</span>${context.training_rows ?? "-"}</div>
            ${influenceRows || ""}
        `;
    }

    function renderLearningPath(payload) {
        const weeks = payload.weekly_plan || [];
        const progress = payload.progress_summary || {};

        if (!weeks.length) {
            learningPathResult.innerHTML = `
                <div><span class="data-label">Target Role</span>${payload.target_role || "-"}</div>
                <div><span class="data-label">Readiness</span>${Math.round((payload.readiness_score || 0) * 100)}%</div>
                <div>Your profile is already aligned. Keep building projects and mock interviews.</div>
            `;
            return;
        }

        learningPathResult.innerHTML = `
            <div><span class="data-label">Target Role</span>${payload.target_role || "-"}</div>
            <div><span class="data-label">Weeks Planned</span>${payload.weeks_planned || weeks.length}</div>
            <div><span class="data-label">Progress</span>${progress.completed_activities || 0}/${progress.total_activities || 0} (${Math.round((progress.completion_rate || 0) * 100)}%)</div>
            ${weeks.map((week) => {
                const activities = (week.activities || []).map((item) => {
                    const activityItems = item.activity_items || [];
                    if (!activityItems.length) {
                        const taskLines = (item.activities || []).map((entry) => `<li>${entry}</li>`).join("");
                        return `<div><strong>${item.skill}</strong><ul class="compact-list">${taskLines}</ul></div>`;
                    }

                    const taskLines = activityItems.map((entry) => `
                        <li>
                            <label style="display:flex;gap:0.4rem;align-items:flex-start;">
                                <input
                                    type="checkbox"
                                    class="learning-progress-toggle"
                                    data-target-role="${payload.target_role || ""}"
                                    data-week="${week.week}"
                                    data-skill="${item.skill}"
                                    data-activity-hash="${entry.activity_hash}"
                                    data-activity-text="${(entry.activity_text || "").replace(/"/g, "&quot;")}"
                                    ${entry.is_completed ? "checked" : ""}
                                />
                                <span>${entry.activity_text}</span>
                            </label>
                        </li>
                    `).join("");

                    return `<div><strong>${item.skill}</strong><ul class="compact-list">${taskLines}</ul></div>`;
                }).join("");

                return `
                    <div class="ai-week-card">
                        <strong>Week ${week.week}</strong>
                        <div><span class="data-label">Focus</span>${(week.focus_skills || []).join(", ")}</div>
                        <div><span class="data-label">Deliverable</span>${week.deliverable || "-"}</div>
                        ${activities}
                    </div>
                `;
            }).join("")}
        `;
    }

    function renderInterviewPrep(payload) {
        const questions = payload.questions || [];
        if (!questions.length) {
            interviewPrepResult.textContent = "No interview questions generated.";
            return;
        }

        interviewPrepResult.innerHTML = `
            <div><span class="data-label">Target Role</span>${payload.target_role || "-"}</div>
            <div><span class="data-label">Questions</span>${payload.question_count || questions.length}</div>
            ${questions.map((item) => `
                <div class="ai-question-item">
                    <strong>${item.category || "general"}</strong>
                    <div>${item.question}</div>
                    <small>${item.focus || ""}</small>
                </div>
            `).join("")}
            <div class="ai-week-card" style="margin-top:0.7rem;">
                <strong>Save Attempt Score</strong>
                <div class="actions" style="margin-top:0.4rem; gap:0.5rem;">
                    <input
                        id="correctAnswersInput"
                        type="number"
                        min="0"
                        max="${payload.question_count || questions.length}"
                        class="input"
                        style="max-width: 8rem;"
                        placeholder="Correct"
                    />
                    <button
                        type="button"
                        class="btn btn-primary"
                        id="saveInterviewAttemptBtn"
                        data-target-role="${payload.target_role || "general"}"
                        data-total-questions="${payload.question_count || questions.length}"
                    >Save Score</button>
                </div>
            </div>
        `;
    }

    function renderInterviewHistory(payload) {
        const attempts = payload.attempts || [];
        const summary = payload.summary || {};

        if (!attempts.length) {
            interviewHistoryResult.textContent = "No interview attempt history yet.";
            return;
        }

        interviewHistoryResult.innerHTML = `
            <div><span class="data-label">Attempts</span>${summary.attempt_count || attempts.length}</div>
            <div><span class="data-label">Average Score</span>${summary.average_score ?? "-"}%</div>
            <div><span class="data-label">Best Score</span>${summary.best_score ?? "-"}%</div>
            ${attempts.map((item) => `
                <div class="ai-question-item">
                    <strong>${item.target_role}</strong>
                    <div>Score: ${item.score_percent}% (${item.correct_answers}/${item.total_questions})</div>
                    <small>${item.created_at || ""}</small>
                </div>
            `).join("")}
        `;
    }

    async function runSkillGap() {
        setLoading(runSkillGapBtn, true);
        setMessage("Running skill gap analysis...", "info");
        try {
            const payload = await fetchJson("/ai/skill-gap");
            renderSkillGap(payload);
            setMessage("Skill gap analysis completed.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(runSkillGapBtn, false);
        }
    }

    async function runRecommendations() {
        setLoading(runRecommendationsBtn, true);
        setMessage("Fetching recommendations...", "info");
        try {
            const payload = await fetchJson("/ai/recommend/jobs?limit=5");
            renderRecommendations(payload);
            setMessage("Job recommendations updated.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(runRecommendationsBtn, false);
        }
    }

    async function runSalaryPrediction() {
        setLoading(runSalaryBtn, true);
        setMessage("Calculating salary prediction...", "info");
        try {
            const payload = await fetchJson("/ai/salary-prediction");
            renderSalary(payload);
            setMessage("Salary prediction completed.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(runSalaryBtn, false);
        }
    }

    async function runLearningPath() {
        setLoading(runLearningPathBtn, true);
        setMessage("Building learning path...", "info");
        try {
            const payload = await fetchJson("/ai/learning-path?weeks=6");
            renderLearningPath(payload);
            setMessage("Learning path generated.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(runLearningPathBtn, false);
        }
    }

    async function runInterviewPrep() {
        setLoading(runInterviewPrepBtn, true);
        setMessage("Generating interview prep...", "info");
        try {
            const payload = await fetchJson("/ai/interview-prep?limit=10");
            renderInterviewPrep(payload);
            setMessage("Interview prep generated.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(runInterviewPrepBtn, false);
        }
    }

    async function loadInterviewHistory() {
        setLoading(loadInterviewHistoryBtn, true);
        setMessage("Loading interview history...", "info");
        try {
            const payload = await fetchJson("/ai/interview-prep/history?limit=20");
            renderInterviewHistory(payload);
            setMessage("Interview history loaded.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(loadInterviewHistoryBtn, false);
        }
    }

    async function saveLearningProgress(input) {
        const targetRole = input.dataset.targetRole || "";
        const week = Number(input.dataset.week || 0);
        const skill = input.dataset.skill || "";
        const activityHash = input.dataset.activityHash || "";
        const activityText = input.dataset.activityText || "";

        await postJson("/ai/learning-path/progress", {
            target_role: targetRole,
            week_number: week,
            skill,
            activity_hash: activityHash,
            activity_text: activityText,
            is_completed: input.checked,
        });
    }

    async function saveInterviewAttempt(button) {
        const totalQuestions = Number(button.dataset.totalQuestions || 0);
        const targetRole = button.dataset.targetRole || "general";
        const answerInput = document.getElementById("correctAnswersInput");
        const correctAnswers = Number(answerInput?.value || 0);

        if (totalQuestions < 1) {
            setMessage("Total questions are invalid.", "error");
            return;
        }

        if (!Number.isFinite(correctAnswers) || correctAnswers < 0 || correctAnswers > totalQuestions) {
            setMessage(`Enter a valid score between 0 and ${totalQuestions}.`, "error");
            return;
        }

        button.disabled = true;
        const originalLabel = button.textContent;
        button.textContent = "Saving...";

        try {
            await postJson("/ai/interview-prep/attempt", {
                target_role: targetRole,
                total_questions: totalQuestions,
                correct_answers: correctAnswers,
            });
            setMessage("Interview attempt saved.", "success");
            await loadInterviewHistory();
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            button.disabled = false;
            button.textContent = originalLabel;
        }
    }

    async function applyToJob(jobId, button) {
        if (!jobId || !button) {
            return;
        }

        button.disabled = true;
        const previousLabel = button.textContent;
        button.textContent = "Applying...";

        try {
            const payload = await postJson(`/student/jobs/${jobId}/apply`);
            button.textContent = "Applied";
            setMessage(payload.message || "Application submitted.", "success");
        } catch (error) {
            button.disabled = false;
            button.textContent = previousLabel;
            setMessage(error.message, "error");
        }
    }

    recommendationResult.addEventListener("click", (event) => {
        const button = event.target.closest(".apply-job-btn");
        if (!button) {
            return;
        }
        const jobId = button.dataset.jobId;
        applyToJob(jobId, button);
    });

    learningPathResult.addEventListener("change", async (event) => {
        const input = event.target.closest(".learning-progress-toggle");
        if (!input) {
            return;
        }

        input.disabled = true;
        try {
            await saveLearningProgress(input);
            setMessage("Learning progress updated.", "success");
        } catch (error) {
            input.checked = !input.checked;
            setMessage(error.message, "error");
        } finally {
            input.disabled = false;
        }
    });

    interviewPrepResult.addEventListener("click", (event) => {
        const button = event.target.closest("#saveInterviewAttemptBtn");
        if (!button) {
            return;
        }
        saveInterviewAttempt(button);
    });

    runSkillGapBtn.addEventListener("click", runSkillGap);
    runRecommendationsBtn.addEventListener("click", runRecommendations);
    runSalaryBtn.addEventListener("click", runSalaryPrediction);
    runLearningPathBtn.addEventListener("click", runLearningPath);
    runInterviewPrepBtn.addEventListener("click", runInterviewPrep);
    if (loadInterviewHistoryBtn) {
        loadInterviewHistoryBtn.addEventListener("click", loadInterviewHistory);
    }
})();
