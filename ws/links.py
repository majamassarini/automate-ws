# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""Every resource a page names is a link (homino#209): the URL of each
kind of resource, by its name. Templates call it as ``url_of``."""

from urllib.parse import quote

#: the page of each kind of resource
PAGES = {
    "appliance": "/appliance/",
    "performer": "/performer/",
    "group": "/group/",
    "schedule": "/schedule/",
    "event": "/event/",
}

#: the resource a record's source names: a protocol trigger names its
#: performer, a schedule itself
OF_SOURCE = {"protocol trigger": "performer", "schedule": "schedule"}


def url_of(kind: str, name: str) -> str:
    """The page of a resource: ``url_of("schedule", "wake up")`` is
    ``/schedule/wake%20up``."""
    return PAGES[kind] + quote(name, safe="")


def url_of_source(source: str, name: str) -> str:
    """The page of who sent a record, from its source's kind; nothing
    for the web UI."""
    if source not in OF_SOURCE or not name:
        return ""
    return url_of(OF_SOURCE[source], name)


def install(env) -> None:
    """Give a Jinja environment's templates ``url_of`` and
    ``url_of_source``."""
    env.globals["url_of"] = url_of
    env.globals["url_of_source"] = url_of_source
