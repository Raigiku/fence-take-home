"""Hardcoded facility registry with instances for A, B, and C."""

from lib.facilities.internal.educa import EducaFacility
from lib.facilities.internal.nomina import NominaFacility
from lib.facilities.internal.payearly import PayEarlyFacility
from lib.facilities.facility import Facility

FACILITIES: dict[str, Facility] = {
    "facility-a": EducaFacility(),
    "facility-b": PayEarlyFacility(),
    "facility-c": NominaFacility(),
}