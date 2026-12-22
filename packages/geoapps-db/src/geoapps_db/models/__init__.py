"""geoapps tables, one module per Postgres schema (docs/design/03-data-model.md).

core         runs, ETLs, jobs, datasets, assertions
ref          sensors, sources, facilities, reference areas, external ids
review       detections, labels, drafts, label sets       (app 1)
attribution  source → facility links, assets, orgs, roles  (app 2)
monitor      locations, observations, events, persistence, coverage  (apps 3, 4 and the Explorer)
notify       watches, alerts, outbox, feedback             (app 3)
lineage      recipes, snapshots, products, run I/O, model versions and tags
"""

from geoapps_db.models.attribution import (
    ROLES,
    Asset,
    FacilityAsset,
    FacilityGovernment,
    Org,
    OrgAsset,
    OrgRelation,
    SourceFacility,
)
from geoapps_db.models.base import NAMING, SCHEMAS, Base
from geoapps_db.models.core import JOB_STATES, Assertion, Dataset, Etl, Job, Run
from geoapps_db.models.lineage import (
    RUN_IO_ROLES,
    ModelTag,
    ModelVersion,
    Product,
    Recipe,
    RunIO,
    Snapshot,
)
from geoapps_db.models.monitor import (
    CatalogScene,
    CoverageDay,
    CoverageExtent,
    Event,
    Location,
    LocationStatus,
    LookEstimate,
    Observation,
    PersistenceEstimate,
)
from geoapps_db.models.notify import ALERT_STATES, Alert, Feedback, Outbox, Watch
from geoapps_db.models.ref import (
    AREA_KINDS,
    Facility,
    RefArea,
    Sensor,
    Source,
    SourceMove,
    Xref,
)
from geoapps_db.models.review import (
    RELATIONS,
    RUNGS,
    STATUSES,
    VERDICTS,
    Detection,
    DetectionRelation,
    Draft,
    Label,
    LabelSet,
    LabelSetMember,
)

__all__ = [
    "ALERT_STATES",
    "AREA_KINDS",
    "JOB_STATES",
    "NAMING",
    "RELATIONS",
    "ROLES",
    "RUNGS",
    "RUN_IO_ROLES",
    "SCHEMAS",
    "STATUSES",
    "VERDICTS",
    "Alert",
    "Assertion",
    "Asset",
    "Base",
    "CatalogScene",
    "CoverageDay",
    "CoverageExtent",
    "Dataset",
    "Detection",
    "DetectionRelation",
    "Draft",
    "Etl",
    "Event",
    "Facility",
    "FacilityAsset",
    "FacilityGovernment",
    "Feedback",
    "Job",
    "Label",
    "LabelSet",
    "LabelSetMember",
    "Location",
    "LocationStatus",
    "LookEstimate",
    "ModelTag",
    "ModelVersion",
    "Observation",
    "Org",
    "OrgAsset",
    "OrgRelation",
    "Outbox",
    "PersistenceEstimate",
    "Product",
    "Recipe",
    "RefArea",
    "Run",
    "RunIO",
    "Sensor",
    "Snapshot",
    "Source",
    "SourceFacility",
    "SourceMove",
    "Watch",
    "Xref",
]
