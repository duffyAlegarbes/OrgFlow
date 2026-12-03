document.addEventListener("DOMContentLoaded", function () {
    const saveSettingsBtn = document.getElementById("saveSettingsBtn");
    const settingInputs = document.querySelectorAll(".setting-input");
    const darkModeToggle = document.getElementById("darkMode");

    // Live Dark Mode Preview
    if (darkModeToggle) {
        darkModeToggle.addEventListener("change", function () {
            if (darkModeToggle.checked) {
                document.body.classList.add("cit-dark-mode");
            } else {
                document.body.classList.remove("cit-dark-mode");
            }
        });
    }

    // Change Detection for Save Button
    if (saveSettingsBtn && settingInputs.length > 0) {
        const initialStates = new Map();

        settingInputs.forEach(input => {
            if (input.type === "checkbox") {
                initialStates.set(input, input.checked);
            } else {
                initialStates.set(input, input.value);
            }
        });

        function checkForChanges() {
            let hasChanged = false;
            settingInputs.forEach(input => {
                if (input.type === "checkbox") {
                    if (input.checked !== initialStates.get(input)) hasChanged = true;
                } else {
                    if (input.value !== initialStates.get(input)) hasChanged = true;
                }
            });
            saveSettingsBtn.disabled = !hasChanged;
        }

        settingInputs.forEach(input => {
            input.addEventListener("change", checkForChanges);
            input.addEventListener("input", checkForChanges);
        });
    }
});