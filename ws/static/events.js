// The Events page: the filters hide live rows that don't match, the
// custom range shows its inputs, and the pause button holds new rows.
(function () {
    var held = [];
    var paused = false;

    function form() { return document.getElementById('events-form'); }

    function field(name) {
        var element = form() && form().elements[name];
        return element ? element.value.trim().toLowerCase() : '';
    }

    function matches(row) {
        var listed = function (attribute, value) {
            return !value || (row.dataset[attribute] || '').toLowerCase().split('|').indexOf(value) >= 0;
        };
        var event = field('event');
        var text = field('text');
        return listed('appliances', field('appliance'))
            && listed('collections', field('collection'))
            && (!field('source') || row.dataset.source.toLowerCase() === field('source'))
            && listed('outcomes', field('outcome'))
            && (!event || (row.dataset.names || '').toLowerCase().indexOf(event) >= 0)
            && (!text || row.textContent.toLowerCase().indexOf(text) >= 0);
    }

    function filterLive() {
        document.querySelectorAll('.events-burst').forEach(function (row) {
            row.classList.toggle('events-hidden', !matches(row));
        });
    }

    function showCustom() {
        var custom = field('range') === 'custom';
        document.querySelectorAll('.events-custom').forEach(function (element) {
            element.classList.toggle('is-hidden', !custom);
        });
    }

    function showHeld() {
        var tag = document.getElementById('events-held');
        tag.textContent = held.length;
        tag.classList.toggle('is-hidden', held.length === 0);
    }

    // homino.js asks before swapping a row in: hold it while paused; a
    // custom range is in the past, and takes no live row
    window.hominoHold = function (element) {
        if (!element.hasAttribute('data-pausable')) return false;
        if (field('range') === 'custom') return true;
        if (!paused) return false;
        held.push(element);
        showHeld();
        return true;
    };

    function togglePause() {
        paused = !paused;
        var label = document.getElementById('events-pause-label');
        label.textContent = paused ? label.dataset.resume : label.dataset.pause;
        if (!paused) {
            held.forEach(function (element) { window.hominoApply(element); });
            held = [];
            showHeld();
            filterLive();
        }
    }

    function start() {
        document.getElementById('events-pause').addEventListener('click', togglePause);
        form().addEventListener('change', showCustom);
        document.addEventListener('homino:swapped', filterLive);
        showCustom();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
}());
