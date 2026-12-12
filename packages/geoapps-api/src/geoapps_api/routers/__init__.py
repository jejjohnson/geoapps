"""One router per app, plus what the shell and every app share (docs/design/05-repository-layout.md).

Each app's router holds the routes only it uses; apps share objects through these routes,
never by importing each other's modules. The Model lab and Research have no routes yet.
"""
