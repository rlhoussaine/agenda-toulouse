"""One file per venue, or per website for the libraries.

To add a venue, write its file and list it here.
"""

from agenda_toulouse.collectors import (
    abattoirs,
    abc,
    american_cosmograph,
    augustins,
    bemberg,
    bijou,
    bikini,
    capitole,
    chien_blanc,
    cinematheque,
    cite,
    comedie_de_toulouse,
    cratere,
    fil_a_plomb,
    garonne,
    libraries,
    metronum,
    museum,
    nougaro,
    pave,
    pont_neuf,
    quai_des_savoirs,
    rex,
    saint_raymond,
    sorano,
    utopia,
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
        abc.COLLECTOR,
        american_cosmograph.COLLECTOR,
        cratere.COLLECTOR,
        cinematheque.COLLECTOR,
        utopia.COLLECTOR,
        rex.COLLECTOR,
        comedie_de_toulouse.COLLECTOR,
        garonne.COLLECTOR,
        cite.COLLECTOR,
        bijou.COLLECTOR,
        bikini.COLLECTOR,
        bemberg.COLLECTOR,
        abattoirs.COLLECTOR,
        fil_a_plomb.COLLECTOR,
        chien_blanc.COLLECTOR,
        pont_neuf.COLLECTOR,
        *libraries.COLLECTORS,
    )
}
