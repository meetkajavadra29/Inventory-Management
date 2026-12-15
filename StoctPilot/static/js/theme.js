
document.addEventListener("DOMContentLoaded", function () {

    const themeToggle = document.getElementById("themeToggle");
    const themeIcon = document.getElementById("themeIcon");
    const html = document.documentElement;

    // Load saved theme
    let savedTheme = localStorage.getItem("stockpilot-theme") || "light";

    function applyTheme(theme) {

        html.setAttribute("data-bs-theme", theme);

        if (themeIcon) {
            themeIcon.className = theme === "dark"
                ? "bi bi-sun-fill"
                : "bi bi-moon-stars";
        }

        if (themeToggle) {
            themeToggle.setAttribute(
                "aria-label",
                theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
            );
        }

        localStorage.setItem("stockpilot-theme", theme);
    }

    applyTheme(savedTheme);

    if (themeToggle) {
        themeToggle.addEventListener("click", function () {

            const currentTheme = html.getAttribute("data-bs-theme");

            const newTheme = currentTheme === "dark"
                ? "light"
                : "dark";

            applyTheme(newTheme);
        });
    }

});
