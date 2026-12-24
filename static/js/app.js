// Shared UI helpers loaded on every page.
document.addEventListener("DOMContentLoaded", function () {
    // Label each cell of stacked (mobile) tables with its column header.
    document.querySelectorAll("table.table-stack").forEach(function (table) {
        var headers = Array.from(table.querySelectorAll("thead th")).map(function (th) { return th.textContent.trim(); });
        table.querySelectorAll("tbody tr").forEach(function (row) {
            Array.from(row.children).forEach(function (cell, i) {
                if (!cell.hasAttribute("data-label") && headers[i] && !cell.hasAttribute("colspan")) {
                    cell.setAttribute("data-label", headers[i]);
                }
            });
        });
    });
});

// Behaviour for data attributes. Inline handlers are blocked by the Content Security Policy.
// data-confirm: ask before submitting (on the form or on one of its buttons).
document.addEventListener("submit", function (event) {
    var source = event.submitter && event.submitter.hasAttribute("data-confirm") ? event.submitter : event.target;
    var question = source.getAttribute("data-confirm");
    if (question && !window.confirm(question)) {
        event.preventDefault();
        event.stopPropagation();
    }
}, true);
document.addEventListener("change", function (event) {
    if (event.target.hasAttribute("data-autosubmit")) event.target.form.submit();
});
document.addEventListener("click", function (event) {
    if (event.target.closest("[data-print]")) window.print();
});
