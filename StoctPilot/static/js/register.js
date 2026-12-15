
document.addEventListener("DOMContentLoaded", function () {

    // Password visibility
    document.querySelectorAll(".password-toggle").forEach(button => {

        button.addEventListener("click", function () {

            const targetId = this.dataset.target;
            const input = document.getElementById(targetId);

            if (!input) return;

            const showing = input.type === "text";

            input.type = showing ? "password" : "text";

            this.innerHTML = showing
                ? '<i class="bi bi-eye"></i>'
                : '<i class="bi bi-eye-slash"></i>';

            this.setAttribute(
                "aria-label",
                showing ? "Show password" : "Hide password"
            );

        });

    });

    // Prevent accidental double submission
    const form = document.getElementById("registerForm");
    const button = document.getElementById("registerButton");

    if (form && button) {

        form.addEventListener("submit", function () {

            if (form.checkValidity()) {

                button.disabled = true;
                button.innerHTML =
                    '<span class="spinner-border spinner-border-sm me-2"></span>Creating Account...';

            }

        });

    }

});
