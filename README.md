# automate-ws
[![Build](https://github.com/majamassarini/automate-ws/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/majamassarini/automate-ws/actions/workflows/build.yml)
[![codecov](https://codecov.io/gh/majamassarini/automate-ws/branch/main/graph/badge.svg?token=tPHRNf4csz)](https://codecov.io/gh/majamassarini/automate-ws)

The web UI of [automate-home](https://github.com/majamassarini/automate-home):
it shows what the house does and why, and lets you control it. Its pages
are built from the appliances' state machines, the configuration and the
brain's records, so a new appliance has them all as soon as it is in the
configuration. [Web UI](https://automate-home.readthedocs.io/en/latest/web_ui.html) describes them for the people who
live in the house; this file has the details.

## Installation

```shell
pip install automate-ws
python -m ws --configuration-file configuration.ini
```

It reads the brain's `configuration.ini`: Redis's address from `[project]`,
and its own `[webserver]` section:

```ini
[webserver]
# where the ws package is: its templates and static files
dir = /path/to/site-packages/ws
port = 8181
node_name = ws
other_nodes_names = brain
logging_level = INFO
```

It shows the configuration the brain publishes in Redis, so the brain must
be running. Set `WS_ADMIN_PASSWORD`, and `WS_USER_PASSWORD` for the user
login, in the environment: without them the logins are `admin`/`admin`
and `user`/`user`.

A change made in a page isn't applied by automate-ws: it asks the brain
for it (notify, enable or disable an event), and the brain runs it like a
button's and publishes the appliance. So the brain must have
automate-home with the changes channel (automate-home#118).

## The pages

- **Changes**, the home page: one row per state change (the appliance, the
  old and new state, when, the cause in a line, how long the old state
  lasted); a value the state drives, such as a dimmer's brightness, is a
  lighter row; a single-state sensor has one row, updated in place.
  Filters by collection and appliance, state changes only; live, with
  **Load older**.
- **Events**: every delivery, with the source (a protocol trigger, a
  schedule, the web UI) and each event's outcome: *changed* the state,
  *stored* a value, *unchanged*, *ignored* (the state doesn't react to it)
  or *disabled*. Filters by appliance, collection, source and outcome,
  time ranges and a search; a burst to many appliances is one row; live,
  with **Pause**.
- **Why**, for one record: its causes back to where it started, the events
  delivered with their transitions, the commands sent, the timers armed and
  cancelled, and what it caused on any appliance.
- **What's next**: the timers armed and the next time and sun runs, with
  what they will deliver to which appliances, and what would cancel a
  timer.
- **An appliance**: now (its state, since when, why), what can happen
  next, its state machine with the current state highlighted and the
  events nothing sends marked, all its attributes, its inputs and outputs,
  its history, and the events it reacts to, to disable and enable.
- **A performer, a group, a schedule, an event**: their wiring, linked
  wherever they are named; a schedule says what it does in words and what
  it would do now to each appliance it reaches.
- **Collections**: the appliances by collection, to send them events.

Anyone who reaches the web UI sees every page. The **user** login can also
send events and disable or enable them; **admin** also sees the **Logs**
link.

## The Logs link

The navbar shows a **Logs** link to the brain's logs in Grafana Loki, for
admin, when the `[webserver]` section gives Grafana's address:

```ini
[webserver]
loki_base_url = http://your-grafana-host:3000
loki_datasource_uid = P8E80F9AEF21F6940
```

The link opens Loki's explore view on the last hour. The datasource UID is
in Grafana → Connections → Data sources → Loki; without it, Grafana looks
the datasource up by name. The same settings are the
`--webserver-loki-base-url` and `--webserver-loki-datasource-uid` options.

## Documentation

- [Web UI](https://automate-home.readthedocs.io/en/latest/web_ui.html): what each page answers
- [automate-home](https://automate-home.readthedocs.io/en/latest/): appliances, wiring and homectl

## Contributing

Pull requests are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) first: contributors accept the [Contributor License Agreement](https://github.com/majamassarini/automate-home/blob/main/CLA.md) once, by ticking a box in their first pull request.

## License

automate-ws is free software, licensed under the GNU Affero General Public License v3 (`AGPL-3.0-only`, see [COPYING](COPYING)). If you run a modified version for other people, for example as a service, you must offer them its source code. Versions published before this change keep their earlier license (MIT).

It is also available under a **commercial license**, for those who can't meet the AGPL's terms: contact the maintainer, Maja Massarini, through a GitHub issue.

The project follows the [REUSE](https://reuse.software) specification: every Python file starts with an SPDX header with the year it was created, and `REUSE.toml` covers the files that can't carry one.
