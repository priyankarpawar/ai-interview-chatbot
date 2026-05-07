function setActiveNav(pageName) {
    document.querySelectorAll(".nav-list a").forEach((link) => {
        if (link.dataset.page === pageName) {
            link.classList.add("active");
        }
    });
}

function renderList(containerId, items, emptyText = "No data available.") {
    const container = document.getElementById(containerId);
    if (!container) return;
    container.innerHTML = "";

    if (!items || !items.length) {
        container.innerHTML = `<li class=\"list-item muted\">${emptyText}</li>`;
        return;
    }

    items.forEach((item) => {
        const li = document.createElement("li");
        li.className = "list-item";
        li.innerHTML = item;
        container.appendChild(li);
    });
}

function safe(value) {
    return value ?? "-";
}
