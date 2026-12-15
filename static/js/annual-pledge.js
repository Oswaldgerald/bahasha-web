(() => {
    const form = document.querySelector("[data-annual-pledge]");
    if (!form) return;

    const periods = JSON.parse(document.getElementById("pledge-periods").textContent);
    const year = form.elements.financial_year;
    const weekly = form.elements.weekly_amount;
    const confirmation = form.elements.confirm_weekly_amount;
    const preview = form.querySelector("[data-pledge-preview]");
    const formatAmount = new Intl.NumberFormat("en-TZ", { maximumFractionDigits: 2 });

    function updatePreview() {
        const sundays = periods[year.value];
        const amount = weekly.valueAsNumber;
        preview.textContent = sundays && Number.isFinite(amount) && amount >= 0
            ? `TZS ${formatAmount.format(amount * sundays)} per year (${sundays} Sundays)`
            : "";
    }

    function resetConfirmation(event) {
        if (["financial_year", "weekly_amount", "category", "member", "church"].includes(event.target.name)) {
            confirmation.checked = false;
            updatePreview();
        }
    }
    form.addEventListener("input", resetConfirmation);
    form.addEventListener("change", resetConfirmation);
    updatePreview();
})();
