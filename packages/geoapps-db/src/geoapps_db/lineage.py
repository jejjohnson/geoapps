"""Bridges from pipekit-experiment to the lineage schema (#7): a run's lineage, and a registry's tags.

``LineageTracker`` records what a run executed, pinned, read and wrote, inside the caller's
transaction, so a step's detections and their lineage commit together. ``PostgresTagStore``
is pipekit's ``TagStore`` protocol (structural; nothing here imports pipekit) over
``lineage.model_tag``: a model registry keeps the bytes, and promotion keeps its history here.
"""

from typing import Any

from sqlalchemy.orm import Session

from geoapps_db import repo
from geoapps_db.models import Product, Run, Snapshot
from geoapps_db.session import session_scope


class LineageTracker:
    """Record runs and what they used, through the session the caller commits.

    Args:
        session: The step's session: everything the tracker writes commits or rolls back with it.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def start_run(
        self,
        *,
        etl: str,
        versions: dict[str, Any] | None = None,
        recipe_hash: str | None = None,
        definition: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        model_kind: str | None = None,
        model_hash: str | None = None,
        parent: Run | None = None,
        stream: str = "nrt",
    ) -> Run:
        """A run of ``etl`` under ``parent``, executing the recipe ``recipe_hash`` and its model, if given.

        The recipe and the model version are found by their hashes and created on first sight.
        """
        recipe_id = None
        if recipe_hash is not None:
            model_version_id = None
            if model_hash is not None:
                if model_kind is None:
                    raise ValueError("model_hash needs model_kind")
                model = repo.get_or_create_model_version(
                    self.session, kind=model_kind, registry_hash=model_hash
                )
                model_version_id = model.id
            recipe = repo.get_or_create_recipe(
                self.session,
                content_hash=recipe_hash,
                definition=definition,
                params=params,
                model_version_id=model_version_id,
            )
            recipe_id = recipe.id
        elif model_hash is not None:
            raise ValueError("a model is recorded through its recipe; pass recipe_hash too")
        return repo.start_run(
            self.session,
            etl=etl,
            versions=versions or {},
            stream=stream,
            parent_id=parent.id if parent is not None else None,
            recipe_id=recipe_id,
        )

    def log_snapshot(self, run: Run, *, repo_uri: str, snapshot_id: str) -> Snapshot:
        """The run pinned ``snapshot_id`` of the data repository ``repo_uri``."""
        return repo.record_snapshot(
            self.session, repo=repo_uri, snapshot_id=snapshot_id, run_id=run.id
        )

    def log_input(self, run: Run, href: str, *, stac_item_id: str | None = None) -> Product:
        """The run read the product at ``href`` (``repo#group``)."""
        return self._log(run, href, stac_item_id, "input")

    def log_output(self, run: Run, href: str, *, stac_item_id: str | None = None) -> Product:
        """The run wrote the product at ``href`` (``repo#group``)."""
        return self._log(run, href, stac_item_id, "output")

    def _log(self, run: Run, href: str, stac_item_id: str | None, role: str) -> Product:
        product = repo.get_or_create_product(self.session, href=href, stac_item_id=stac_item_id)
        repo.link_run_product(self.session, run_id=run.id, product_id=product.id, role=role)
        return product


class PostgresTagStore:
    """pipekit's ``TagStore`` over ``lineage.model_tag``: tag names of one kind of model.

    Pass it to a registry as ``LocalModelRegistry(root, tags=PostgresTagStore("detector"))``.
    Each call is its own transaction. Moving a tag (``force=True``) closes its binding and
    opens a new one, so who promoted which model when stays queryable.

    Args:
        kind: The kind of model the registry holds ("detector", "emulator", …).
        set_by: Who the bindings are recorded as made by.
        url: The database; ``GEOAPPS_DATABASE_URL`` when ``None``.
    """

    def __init__(self, kind: str, *, set_by: str = "system", url: str | None = None) -> None:
        self.kind = kind
        self.set_by = set_by
        self.url = url

    def set(self, name: str, hash: str, *, force: bool = False) -> None:
        """Bind ``name`` to the model ``hash``.

        Raises:
            FileExistsError: ``name`` is already bound and ``force`` is false, as the protocol asks.
        """
        with session_scope(self.url) as session:
            if repo.current_model_tag(session, kind=self.kind, name=name) and not force:
                raise FileExistsError(f"tag {name!r} is already bound; pass force=True to move it")
            model = repo.get_or_create_model_version(session, kind=self.kind, registry_hash=hash)
            repo.bind_model_tag(
                session, kind=self.kind, name=name, model_version_id=model.id, set_by=self.set_by
            )

    def get(self, name: str) -> str:
        """The hash ``name`` is bound to.

        Raises:
            KeyError: ``name`` is not bound.
        """
        with session_scope(self.url) as session:
            tag = repo.current_model_tag(session, kind=self.kind, name=name)
            if tag is None:
                raise KeyError(f"unknown tag {name!r}")
            return repo.model_version_hash(session, tag.model_version_id)

    def names(self) -> list[str]:
        """Every bound tag name of this kind, sorted."""
        with session_scope(self.url) as session:
            return repo.model_tag_names(session, kind=self.kind)
