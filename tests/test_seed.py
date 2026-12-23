"""The 2.0 definition (there is no golden file: no download was at hand)."""
from datoso.seed import DatInfo
from datoso.testing import check_definition, name_info

from datoso_seed_vpinmame.seed import SEED


def test_definition():
    assert check_definition(SEED) == []


def test_name():
    parts, calculated = name_info(SEED, DatInfo('VPinMAME 3.7', header={'version': '3.7'}))
    assert (parts.system, parts.version) == ('VPinMAME', '3.7')
    assert calculated.path == 'Pinball/VPinMAME'
