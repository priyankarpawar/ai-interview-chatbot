(function () {
    const previewBtn = document.getElementById("previewCleaningBtn");
    const applyBtn = document.getElementById("applyCleaningBtn");
    const messageBox = document.getElementById("cleaningMessage");
    const metricsBox = document.getElementById("cleaningMetrics");
    const previewBox = document.getElementById("cleaningPreview");

    if (!previewBtn || !applyBtn || !messageBox || !metricsBox || !previewBox) {
        return;
    }

    function setMessage(text, kind) {
        messageBox.textContent = text;
        messageBox.className = "ai-message";
        if (kind) {
            messageBox.classList.add(`ai-message-${kind}`);
        }
    }

    function setLoading(button, loading) {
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

    async function runCleaning(applyChanges) {
        const activeButton = applyChanges ? applyBtn : previewBtn;
        setLoading(activeButton, true);
        setMessage(applyChanges ? "Applying cleaning..." : "Loading preview...", "info");

        try {
            const endpoint = applyChanges ? "/ai/preprocess/jobs?apply=1" : "/ai/preprocess/jobs?apply=0";
            const response = await fetch(endpoint, {
                method: "GET",
                headers: { "Accept": "application/json" },
                credentials: "same-origin",
            });

            const payload = await response.json().catch(() => ({}));
            if (!response.ok || payload.status === "error") {
                throw new Error(payload.message || `Request failed (${response.status})`);
            }

            renderMetrics(payload.metrics || {});
            renderPreview(payload.preview || []);
            setMessage(applyChanges ? "Cleaning applied successfully." : "Preview loaded.", "success");
        } catch (error) {
            setMessage(error.message, "error");
        } finally {
            setLoading(activeButton, false);
        }
    }

    function renderMetrics(metrics) {
        metricsBox.innerHTML = `
            <div><span class="data-label">Total Rows</span>${metrics.total_rows ?? 0}</div>
            <div><span class="data-label">Empty Titles</span>${metrics.empty_title_rows ?? 0}</div>
            <div><span class="data-label">Duplicates</span>${metrics.duplicate_rows ?? 0}</div>
            <div><span class="data-label">Updated Rows</span>${metrics.updated_rows ?? 0}</div>
        `;
    }

    function renderPreview(preview) {
        if (!preview.length) {
            previewBox.innerHTML = "<p class='meta'>No preview records available.</p>";
            return;
        }

        const rows = preview.map((row) => `
            <tr>
                <td>${row.id ?? "-"}</td>
                <td>${row.job_title ?? "-"}</td>
                <td>${row.required_skills ?? "-"}</td>
                <td>${row.experience_level ?? "-"}</td>
                <td>${row.is_duplicate ? "Yes" : "No"}</td>
            </tr>
        `).join("");

        previewBox.innerHTML = `
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Job Title</th>
                            <th>Required Skills</th>
                            <th>Experience</th>
                            <th>Duplicate</th>
                        </tr>
                    </thead>
                    <tbody>${rows}</tbody>
                </table>
            </div>
        `;
    }

    previewBtn.addEventListener("click", () => runCleaning(false));
    applyBtn.addEventListener("click", () => runCleaning(true));
})();
