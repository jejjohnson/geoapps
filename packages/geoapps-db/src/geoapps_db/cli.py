"""``geoapps-db`` command line: migrations without an alembic.ini on disk.

geoapps-db upgrade                          # migrate every branch to its head (the API container on start)
geoapps-db downgrade base                   # gate A1: round trip on an empty database
geoapps-db revision -m "..."                # autogenerate a core revision (developers)
geoapps-db revision -m "..." --plugin NAME  # autogenerate an installed plug-in's next revision (#48)
"""

import argparse
import os
from importlib.resources import files
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import Script, ScriptDirectory
from alembic.util import CommandError

from geoapps_db.plugins import plugin_schemas
from geoapps_db.session import database_url


def core_versions() -> Path:
    return Path(str(files("geoapps_db") / "migrations" / "versions"))


def alembic_config(url: str | None = None) -> Config:
    """Alembic's config: geoapps' revisions and every installed plug-in's, one branch each."""
    cfg = Config()
    cfg.set_main_option("script_location", str(files("geoapps_db") / "migrations"))
    cfg.set_main_option("sqlalchemy.url", (url or database_url()).replace("%", "%%"))
    locations = [core_versions(), *(p.versions for p in plugin_schemas())]
    cfg.set_main_option("path_separator", "os")
    cfg.set_main_option("version_locations", os.pathsep.join(str(d) for d in locations))
    return cfg


def core_head(cfg: Config) -> str:
    """The latest geoapps revision, which a plug-in's first revision depends on."""
    script = ScriptDirectory.from_config(cfg)
    # not script.get_heads(): a revision a plug-in depends on is no longer a head to Alembic
    core = [r for r in script.walk_revisions() if Path(r.path).parent == core_versions()]
    heads = [r.revision for r in core if not r.nextrev]
    if len(heads) != 1:
        raise CommandError(f"expected one geoapps head, found {heads}")
    return heads[0]


def plugin_revision(cfg: Config, name: str, message: str) -> None:
    """Autogenerate a plug-in's next revision on its own branch, or its first one."""
    plugin = next((p for p in plugin_schemas() if p.name == name), None)
    if plugin is None:
        raise CommandError(f"no installed plug-in {name!r} has a schema")
    script = ScriptDirectory.from_config(cfg)
    try:
        script.get_revisions(f"{name}@head")
    except CommandError:
        # its first revision: a new branch that needs the geoapps schema as it is now
        script = command.revision(
            cfg,
            message=message,
            autogenerate=True,
            head="base",
            branch_label=name,
            version_path=str(plugin.versions),
            depends_on=core_head(cfg),
        )
        assert isinstance(script, Script)  # one head, one new revision
        _own_schema(Path(script.path), plugin.schema)
        return
    command.revision(cfg, message=message, autogenerate=True, head=f"{name}@head")


def _own_schema(path: Path, schema: str) -> None:
    """Make a plug-in's first revision create its schema and drop it again on downgrade.

    Autogenerate compares tables, not schemas, so it writes neither line itself.
    """
    source = path.read_text()
    upgrade = "def upgrade() -> None:\n"
    source = source.replace(
        upgrade, f'{upgrade}    op.execute("CREATE SCHEMA IF NOT EXISTS {schema}")\n', 1
    )
    source = source.rstrip("\n") + f'\n    op.execute("DROP SCHEMA IF EXISTS {schema}")\n'
    path.write_text(source)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="geoapps-db")
    sub = parser.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("upgrade")
    up.add_argument("target", nargs="?", default="heads")
    down = sub.add_parser("downgrade")
    down.add_argument("target", nargs="?", default="-1")
    rev = sub.add_parser("revision")
    rev.add_argument("-m", "--message", required=True)
    rev.add_argument("--plugin", help="write the revision on this installed plug-in's branch")
    sub.add_parser("current")
    args = parser.parse_args(argv)

    cfg = alembic_config()
    if args.cmd == "upgrade":
        command.upgrade(cfg, args.target)
    elif args.cmd == "downgrade":
        command.downgrade(cfg, args.target)
    elif args.cmd == "revision" and args.plugin:
        plugin_revision(cfg, args.plugin, args.message)
    elif args.cmd == "revision":
        command.revision(cfg, message=args.message, autogenerate=True, head=f"{core_head(cfg)}")
    elif args.cmd == "current":
        command.current(cfg, verbose=True)


if __name__ == "__main__":
    main()
