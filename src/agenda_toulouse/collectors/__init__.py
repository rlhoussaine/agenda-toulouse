"""One file per venue. To add a venue, write its file and list it here."""

from agenda_toulouse.collectors import (
    augustins,
    capitole,
    metronum,
    museum,
    nougaro,
    pave,
    quai_des_savoirs,
    saint_raymond,
    sorano,
)
from agenda_toulouse.collectors.base import Collector

COLLECTORS: dict[str, Collector] = {
    collector.venue.slug: collector
    for collector in (
        sorano.COLLECTOR,
        pave.COLLECTOR,
        capitole.COLLECTOR,
        metronum.COLLECTOR,
        augustins.COLLECTOR,
        saint_raymond.COLLECTOR,
        museum.COLLECTOR,
        quai_des_savoirs.COLLECTOR,
        nougaro.COLLECTOR,
    )
}
