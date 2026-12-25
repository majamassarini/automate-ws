// The Changes page's filters: by collection, by appliance, state changes
// only. They hide rows, so the rows that arrive later are filtered too.
(function () {
    function value(id) {
        var element = document.getElementById(id);
        return element ? (element.type === 'checkbox' ? element.checked : element.value) : '';
    }

    function applyChangeFilters() {
        var collection = value('filter-collection');
        var appliance = value('filter-appliance');
        var statesOnly = value('filter-states-only');
        document.querySelectorAll('.changes-row, .changes-sensor').forEach(function (row) {
            var hidden = (collection && row.dataset.collection !== collection)
                || (appliance && row.dataset.appliance !== appliance)
                || (statesOnly && row.dataset.kind !== 'state');
            row.classList.toggle('changes-hidden', Boolean(hidden));
        });
    }

    function start() {
        ['filter-collection', 'filter-appliance', 'filter-states-only'].forEach(function (id) {
            var element = document.getElementById(id);
            if (element) element.addEventListener('change', applyChangeFilters);
        });
        document.addEventListener('homino:swapped', applyChangeFilters);
        document.body.addEventListener('htmx:afterSwap', applyChangeFilters);
        applyChangeFilters();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
}());
