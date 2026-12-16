// Enhance non-native selects with searchable, accessible Choices controls.
document.addEventListener("DOMContentLoaded", () => {
    if (!window.Choices) {
        return;
    }

    document.querySelectorAll("select:not([data-native-select]):not(:disabled)").forEach((select) => {
        if (select.dataset.enhanced === "true") {
            return;
        }

        const searchEnabled = select.dataset.searchable !== "false";

        select.choicesInstance = new window.Choices(select, {
            allowHTML: false,
            itemSelectText: "",
            noChoicesText: "No options available",
            noResultsText: select.dataset.noResults || "No matching options",
            labelId: select.dataset.labelId || undefined,
            removeItemButton: select.multiple,
            searchEnabled,
            searchPlaceholderValue: select.dataset.searchPlaceholder || "Type to search",
            placeholderValue: select.multiple ? select.dataset.searchPlaceholder || "Type to search" : null,
            shouldSort: false,
        });

        select.dataset.enhanced = "true";
    });
});
