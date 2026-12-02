
(function () {
    "use strict";

    const STORAGE_KEY = "wifiPosTheme";
    const DEFAULT_THEME = "light";

    function getSavedTheme() {
        try {
            const savedTheme = localStorage.getItem(STORAGE_KEY);

            if (savedTheme === "dark" || savedTheme === "light") {
                return savedTheme;
            }
        } catch (error) {
            console.warn("Could not read saved theme preference.", error);
        }

        return DEFAULT_THEME;
    }

    function applyTheme(theme) {
        const validTheme = theme === "dark" ? "dark" : "light";

        document.documentElement.setAttribute("data-theme", validTheme);
        document.documentElement.style.colorScheme = validTheme;
    }

    function saveTheme(theme) {
        const validTheme = theme === "dark" ? "dark" : "light";

        applyTheme(validTheme);

        try {
            localStorage.setItem(STORAGE_KEY, validTheme);
        } catch (error) {
            console.warn("Could not save theme preference.", error);
        }
    }

    applyTheme(getSavedTheme());

    window.WifiPosTheme = {
        getTheme: getSavedTheme,
        applyTheme: applyTheme,
        setTheme: saveTheme
    };

    window.addEventListener("storage", function (event) {
        if (event.key === STORAGE_KEY) {
            applyTheme(getSavedTheme());
        }
    });

})();
