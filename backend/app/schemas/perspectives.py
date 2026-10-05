"""The specialist perspectives of one run and the routing that chose them (`PerspectivesDataSchema`)."""

from .common import WireModel
from .routing import RoutingPlan
from .specialist_report import SpecialistReport


class PerspectivesData(WireModel):
    routing: RoutingPlan
    reports: list[SpecialistReport]
