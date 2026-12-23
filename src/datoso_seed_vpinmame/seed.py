"""The 2.0 definition of the seed (datoso 2 uses it from phase 8 of the overhaul; until then the 1.x modules)."""
from datoso.seed import DatInfo, FetchContext, NameContext, NameParts, SeedDefinition, Source
from datoso_fetch_internetarchive import fetch_item

from datoso_seed_vpinmame import __description__, __version__


def name(dat: DatInfo, _ctx: NameContext) -> NameParts:
    """Name the DAT of VPinMAME."""
    system = 'VPinMAME' if (dat.name or '').startswith('VPinMAME') else dat.name
    return NameParts(system=system, date=dat.header.get('date'), version=dat.header.get('version'))


def fetch(ctx: FetchContext) -> None:
    """Download the packs of the archive.org item."""
    fetch_item(ctx, 'vpinmame', 'dat')


SEED = SeedDefinition(
    name='vpinmame', prefix='vpinmame', description=__description__, version=__version__,
    fetch=fetch,
    sources=(Source(folder='', namer=name),),
    rules=({'name': 'VPinMAME', 'priority': 75,  # above pleasuredome's MAME and PinMAME
            'key': 'name', 'operator': 'contains', 'value': 'VPinMAME'},),
)
