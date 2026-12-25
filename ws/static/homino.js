function toggleModal(id) {
    document.getElementById(id).classList.toggle('is-active');
}

(function () {
    function applyOOBSwap(el) {
        var oob = el.getAttribute('hx-swap-oob');
        if (!oob) return;
        // a page may hold it back, e.g. the Events page while paused
        if (window.hominoHold && window.hominoHold(el)) return;
        var clone = el.cloneNode(true);
        clone.removeAttribute('hx-swap-oob');
        if (oob === 'true' || oob === 'outerHTML') {
            var target = document.getElementById(el.id);
            // where to put it when the page has none yet, e.g. a new sensor
            var missing = el.getAttribute('data-oob-missing');
            if (target) {
                target.replaceWith(clone);
                if (typeof htmx !== 'undefined') htmx.process(clone);
            } else if (missing && missing.indexOf('beforeend:') === 0) {
                var parent = document.querySelector(missing.slice('beforeend:'.length));
                if (parent) {
                    parent.insertAdjacentElement('beforeend', clone);
                    if (typeof htmx !== 'undefined') htmx.process(clone);
                }
            }
        } else if (oob.indexOf('afterbegin:') === 0) {
            var selector = oob.slice('afterbegin:'.length);
            var target2 = document.querySelector(selector);
            if (target2) {
                target2.insertAdjacentElement('afterbegin', clone);
                if (typeof htmx !== 'undefined') htmx.process(clone);
            }
        }
    }

    window.hominoApply = function (el) {
        var hold = window.hominoHold;
        window.hominoHold = null;
        try { applyOOBSwap(el); } finally { window.hominoHold = hold; }
        document.dispatchEvent(new CustomEvent('homino:swapped'));
    };

    function connectWS() {
        var proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
        var ws = new WebSocket(proto + '//' + location.host + '/ws');
        ws.onmessage = function (event) {
            // the brain published a new configuration
            if (event.data === 'reload') {
                location.reload();
                return;
            }
            var parser = new DOMParser();
            var doc = parser.parseFromString(event.data, 'text/html');
            Array.from(doc.body.children).forEach(applyOOBSwap);
            document.dispatchEvent(new CustomEvent('homino:swapped'));
        };
        ws.onclose = function () {
            setTimeout(connectWS, 3000);
        };
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', connectWS);
    } else {
        connectWS();
    }
}());
