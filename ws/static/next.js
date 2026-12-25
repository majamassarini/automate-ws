// The What's next page: the filters hide the entries that don't match,
// also after the list is replaced live.
(function () {
    function value(id) {
        var element = document.getElementById(id);
        return element ? element.value : '';
    }

    function filter() {
        var collection = value('next-collection');
        var appliance = value('next-appliance');
        document.querySelectorAll('.next-entry').forEach(function (entry) {
            var shown = (!collection || entry.dataset.collection === collection)
                && (!appliance || entry.dataset.appliance === appliance);
            entry.classList.toggle('is-hidden', !shown);
        });
    }

    ['next-collection', 'next-appliance'].forEach(function (id) {
        var element = document.getElementById(id);
        if (element) element.addEventListener('change', filter);
    });
    document.addEventListener('homino:swapped', filter);
    filter();
}());
