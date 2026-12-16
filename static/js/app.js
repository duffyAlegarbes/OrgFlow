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
