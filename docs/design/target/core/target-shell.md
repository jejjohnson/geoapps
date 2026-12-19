# Target: the shell

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; collects what the app pages ask of the shell

The shell (`@geoapps/shell`) owns everything the apps have in common: the map, the tabs, the API client, the Jobs tab and the app registry ([current-apps](../../current/current-apps.md)). An app owns a folder and a router and nothing else; whatever two apps both need belongs here.

## An address for every view

Today one app sends the user to another with `setTab` and `selectSource`, and no view has an address. In the target every view an alert, an email or a colleague might point at has one: a plume, a source in each app, a scene, a watch, a region and zoom with its time window ([the Watchlist](../apps/target-watchlist.md), "Links between apps"; [the Explorer](../apps/target-explorer.md), "The time window"). Every plume and source anywhere is a link to where it is decided.

## Shared controls

- **The time window**: a start and an end over a histogram of looks, with presets, kept in the address. The Explorer introduced it; any app that counts over time uses the same control.
- **Basemaps**: free imagery and terrain chosen per instance, with their licences and attribution, beside today's three ([the Labeller](../apps/target-labeller.md)).
- **The plumes layer**: our plumes at every zoom, each with its ladder marker ([target-objects](target-objects.md)), with the Labeller's filters; the list is the Labeller's, the maps are everywhere ([the Explorer](../apps/target-explorer.md), #119).
- **Provenance badges**: held, catalog, estimate ([target-provenance](target-provenance.md)).
- **The source page**: one page per source, with one address, that the shell draws (its plumes and looks on a time axis, its events) with a tab per app (Attribution its chain, the Watchlist its persistence and counter, the Labeller its label quality, the Explorer its past, now and next two weeks). Each app owns its tab; alerts, emails and exports link to the page, or to one tab of it. Decided 19 Dec 2026, in place of three pages that link to each other.
- **Viewers for data**: the Lab's inspector views (a map, a histogram with its density, a spectrum, a scatter, a time series, a table) are the Labeller's evidence views too (#91).
- **The grid**: the team table's grid draws what the backend declares about a sheet and sends every edit back ([the team table](../apps/target-team-table.md)).
- **An inbox**: the unseen count on a tab, and requests addressed to an app ([target-requests](target-requests.md)).

## Sign-in

Sign-in (Keycloak in the team profile) gives the shell a user and their groups; with it off, a solo instance has one user who may do everything ([target-access](target-access.md)).
