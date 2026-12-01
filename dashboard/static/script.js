
/* =====================================================
   Technician Dashboard
   Auto-save drafts and restore them after refresh
   ===================================================== */

document.addEventListener("DOMContentLoaded", function () {
    const draftFields = document.querySelectorAll(
        "[data-draft-key]"
    );

    const pendingActionKey = "technician_pending_draft_key";

    /*
     * Restore drafts and save text whenever the user types.
     */
    draftFields.forEach(function (field) {
        const draftKey = field.dataset.draftKey;

        if (!draftKey) {
            return;
        }

        const savedDraft = localStorage.getItem(draftKey);

        if (
            savedDraft !== null &&
            field.value.trim() === ""
        ) {
            field.value = savedDraft;
        }

        field.addEventListener("input", function () {
            localStorage.setItem(
                draftKey,
                field.value
            );
        });

        field.addEventListener("change", function () {
            localStorage.setItem(
                draftKey,
                field.value
            );
        });
    });

    /*
     * If the previous form submission succeeded,
     * clear only the draft that was submitted.
     *
     * If submission failed, preserve the draft.
     */
    const flashMessages = document.querySelectorAll(
        "[data-flash-category]"
    );

    flashMessages.forEach(function (message) {
        const category = message.dataset.flashCategory;

        if (category === "success") {
            const pendingDraftKey =
                sessionStorage.getItem(pendingActionKey);

            if (pendingDraftKey) {
                localStorage.removeItem(
                    pendingDraftKey
                );

                sessionStorage.removeItem(
                    pendingActionKey
                );
            }
        }

        if (category === "error") {
            sessionStorage.removeItem(
                pendingActionKey
            );
        }
    });

    /*
     * Remember which draft is being submitted.
     * Do not erase it before the server confirms success.
     */
    const forms = document.querySelectorAll(
        'form[action="/technician/action"]'
    );

    forms.forEach(function (form) {
        form.addEventListener("submit", function () {
            const actionInput = form.querySelector(
                'input[name="action"]'
            );

            const action = actionInput
                ? actionInput.value
                : "";

            if (
                action === "SUBMIT_REPORT" ||
                action === "RESOLVE"
            ) {
                const field = form.querySelector(
                    "[data-draft-key]"
                );

                if (field && field.dataset.draftKey) {
                    sessionStorage.setItem(
                        pendingActionKey,
                        field.dataset.draftKey
                    );
                }
            }
        });
    });

    /*
     * No setInterval, location.reload, or automatic
     * page refresh is used in this script.
     */
});
