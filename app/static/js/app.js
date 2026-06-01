// Translation functionality
let baseTranslations = {};
let pageTranslations = { en: {}, ur: {} };
let dynamicTranslations = {};
let translations = { en: {}, ur: {} };
let aiTranslationUrl = "";
let aiTranslationEnabled = false;
let aiTranslationRequest = null;

function applyLanguage(language) {
    document.documentElement.lang = language === "ur" ? "ur" : "en";
    document.documentElement.dir = language === "ur" ? "rtl" : "ltr";
    document.querySelectorAll("[data-i18n]").forEach((node) => {
        const key = node.dataset.i18n;
        if (translations[language] && translations[language][key]) {
            if (node.tagName === "INPUT" && ["submit", "button"].includes(node.type)) {
                node.value = translations[language][key];
            } else {
                node.textContent = translations[language][key];
            }
        }
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
        const key = node.dataset.i18nPlaceholder;
        if (translations[language] && translations[language][key]) {
            node.setAttribute("placeholder", translations[language][key]);
        }
    });
    document.querySelectorAll("[data-i18n-dynamic]").forEach((node) => {
        const sourceText = node.dataset.i18nDynamic;
        node.textContent =
            language === "ur" && dynamicTranslations[sourceText]
                ? dynamicTranslations[sourceText]
                : sourceText;
    });
    localStorage.setItem("atfep_lang", language);
}

function collectMissingDynamicTexts() {
    const texts = new Set();
    document.querySelectorAll("[data-i18n-dynamic]").forEach((node) => {
        const sourceText = (node.dataset.i18nDynamic || "").trim();
        if (sourceText && !dynamicTranslations[sourceText]) {
            texts.add(sourceText);
        }
    });
    return Array.from(texts);
}

async function loadAiDynamicTranslations() {
    if (!aiTranslationEnabled || !aiTranslationUrl) {
        return;
    }

    const texts = collectMissingDynamicTexts();
    if (!texts.length) {
        return;
    }

    if (!aiTranslationRequest) {
        aiTranslationRequest = fetch(aiTranslationUrl, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ texts })
        })
            .then((response) => (response.ok ? response.json() : null))
            .then((payload) => {
                if (payload && payload.translations) {
                    dynamicTranslations = { ...dynamicTranslations, ...payload.translations };
                }
            })
            .catch(() => {});
    }

    await aiTranslationRequest;
    aiTranslationRequest = null;
    if ((localStorage.getItem("atfep_lang") || "en") === "ur") {
        applyLanguage("ur");
    }
}

async function toggleLanguage() {
    const currentLanguage = localStorage.getItem("atfep_lang") || "en";
    const nextLanguage = currentLanguage === "en" ? "ur" : "en";
    if (nextLanguage === "ur") {
        applyLanguage(nextLanguage);
        loadAiDynamicTranslations();
        return;
    }
    applyLanguage(nextLanguage);
}

// Initialize on page load
document.addEventListener("DOMContentLoaded", async () => {
    const translationData = document.getElementById("translation-data");
    if (translationData) {
        try {
            baseTranslations = JSON.parse(translationData.dataset.base || "{}");
        } catch (error) {
            baseTranslations = {};
        }
        try {
            pageTranslations = JSON.parse(translationData.dataset.page || "{\"en\": {}, \"ur\": {}}"
            );
        } catch (error) {
            pageTranslations = { en: {}, ur: {} };
        }
        try {
            dynamicTranslations = JSON.parse(translationData.dataset.dynamic || "{}");
        } catch (error) {
            dynamicTranslations = {};
        }
        aiTranslationUrl = translationData.dataset.aiTranslationUrl || "";
        aiTranslationEnabled = translationData.dataset.aiTranslationEnabled === "true";
    }
    translations = {
        en: { ...baseTranslations.en, ...(pageTranslations.en || {}) },
        ur: { ...baseTranslations.ur, ...(pageTranslations.ur || {}) }
    };

    const preferredLanguage = localStorage.getItem("atfep_lang") || "en";
    if (preferredLanguage === "ur") {
        applyLanguage(preferredLanguage);
        loadAiDynamicTranslations();
    } else {
        applyLanguage(preferredLanguage);
    }

    // Translation toggle buttons
    document.getElementById("translateToggle")?.addEventListener("click", toggleLanguage);
    document.getElementById("translateToggleMobile")?.addEventListener("click", toggleLanguage);

    // Mobile menu toggle
    document.getElementById("mobileMenuButton")?.addEventListener("click", () => {
        document.getElementById("mobileMenu").classList.toggle("hidden");
    });

    // Password toggle functionality
    document.querySelectorAll(".password-toggle").forEach((toggle) => {
        toggle.addEventListener("click", () => {
            const input = document.getElementById(toggle.dataset.target);
            if (!input) {
                return;
            }

            const shouldShowPassword = input.type === "password";
            input.type = shouldShowPassword ? "text" : "password";
            toggle.setAttribute("aria-label", shouldShowPassword ? "Hide password" : "Show password");
            toggle.setAttribute("aria-pressed", shouldShowPassword ? "true" : "false");
            toggle.querySelector(".eye-open")?.classList.toggle("hidden", shouldShowPassword);
            toggle.querySelector(".eye-closed")?.classList.toggle("hidden", !shouldShowPassword);
        });
    });

    // FAQ search functionality
    const faqSearchInput = document.getElementById("faqSearch");
    if (faqSearchInput) {
        faqSearchInput.addEventListener("input", (event) => {
            const term = event.target.value.toLowerCase().trim();
            document.querySelectorAll(".faq-item").forEach((item) => {
                item.style.display = item.dataset.search.includes(term) ? "block" : "none";
            });
        });
    }
});
