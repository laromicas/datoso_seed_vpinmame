"""The 2.0 definition, and whole runs with no network: a script takes the place of PinMAME."""
import json
import xml.etree.ElementTree as ET
import zipfile

import pytest
from datoso.seed import DatInfo, SeedFetchError
from datoso.testing import check_definition, name_info, run_offline

from datoso_seed_vpinmame.seed import RELEASES, SEED, default_system, find_build

LISTING = """<?xml version="1.0"?>
<!DOCTYPE mame [
<!ELEMENT mame (game+)>
]>
<mame>
<game name="bios" sourcefile="a.c"><description>System</description><year>1977</year>
<rom name="b.bin" size="4" crc="00000001" sha1="01" region="cpu1" offset="0"/></game>
<game name="child" sourcefile="a.c" cloneof="top" romof="bios"><description>Child</description>
<rom name="b.bin" merge="b.bin" size="4" crc="00000001" sha1="01" region="cpu1" offset="0"/>
<rom name="b.bin" merge="b.bin" size="4" crc="00000001" sha1="01" region="cpu2" offset="0"/>
<rom name="x.bin" size="4" region="cpu1" status="nodump" offset="0"/>
<sample name="knocker.wav"/><chip type="cpu" name="M6502"/><dipswitch name="Balls"/></game>
</mame>
"""


def test_definition():
    assert check_definition(SEED) == []


def test_name():
    parts, calculated = name_info(SEED, DatInfo('VPinMAME', header={'version': '3.7', 'date': '2026-12-07'}))
    assert (parts.system, parts.version, parts.date) == ('VPinMAME', '3.7', '2026-12-07')
    assert calculated.path == 'Pinball/VPinMAME'


def release(tag, day, *systems):
    names = [f'{start}-{tag[1:]}-{system}.zip' for system in systems
             for start in (('xpinmame', 'libpinmame') if system == 'linux-x64' else ('PinMAME-sc', 'PinMAME'))]
    return {'tag_name': tag, 'published_at': f'{day}T19:11:29Z', 'draft': False,
            'assets': [{'name': name, 'browser_download_url': f'https://x.test/{name}'} for name in names]}


NEW, OLD = release('v3.7.0-1262-a', '2026-12-07', 'win-x64'), release('v3.7.0-477-b', '2026-09-02', 'win-x64', 'linux-x64')


def test_the_newest_release_with_the_build():
    assert find_build([OLD, NEW], 'win-x64') == (NEW, 'https://x.test/PinMAME-3.7.0-1262-a-win-x64.zip')
    assert find_build([NEW, OLD], 'linux-x64') == (OLD, 'https://x.test/xpinmame-3.7.0-477-b-linux-x64.zip')
    with pytest.raises(SeedFetchError, match='osx-x64'):
        find_build([NEW, OLD], 'osx-x64')


@pytest.mark.parametrize(('system', 'wsl', 'build'), [
    ('Darwin', False, 'osx-x64'), ('Windows', False, 'win-x64'), ('Linux', True, 'win-x64'),
    ('Linux', False, 'linux-x64')])
def test_default_system(monkeypatch, system, wsl, build):
    monkeypatch.setattr('platform.system', lambda: system)
    monkeypatch.setattr('pathlib.Path.glob', lambda *_: iter(['WSLInterop'] if wsl else []))
    assert default_system() == build


@pytest.fixture
def run(tmp_path):
    """Fetch and process with this script as the program."""
    def run(script, system='linux-x64'):
        site = tmp_path / 'site'
        site.mkdir(exist_ok=True)
        (site / 'releases.json').write_text(json.dumps([NEW, OLD]))
        with zipfile.ZipFile(site / 'x.zip', 'w') as opened:
            if script is not None:
                opened.writestr('xpinmame', f'#!/bin/sh\n{script}\n')
        link = OLD['assets'][2]['browser_download_url']
        (site / 'responses.json').write_text(json.dumps({'responses': [
            {'url': RELEASES, 'status': 200, 'body': 'releases.json'}, {'url': link, 'status': 200, 'body': 'x.zip'}]}))
        return run_offline(SEED, site, tmp_path, {('VPINMAME', 'System'): system})
    return run


def test_run(run, tmp_path):
    done = run(f'[ "$1" = -listxml ] && cat <<"END"\n{LISTING}END')
    assert (done.fetched.result, done.placed) == ('ok', ['Pinball/VPinMAME/VPinMAME 3.7.0-477-b.dat'])
    root = ET.parse(next(tmp_path.rglob('Pinball/VPinMAME/*.dat'))).getroot()  # noqa: S314
    header = {child.tag: child.text for child in root.find('header')}
    assert (header['name'], header['version'], header['date']) == ('VPinMAME', '3.7.0-477-b', '2026-09-02')
    _, child = root.findall('game')
    assert (child.attrib, [one.tag for one in child]) == (
        {'name': 'child', 'cloneof': 'top', 'romof': 'bios'}, ['description', 'rom', 'rom'])
    assert [rom.attrib for rom in child.findall('rom')] == [
        {'name': 'b.bin', 'merge': 'b.bin', 'size': '4', 'crc': '00000001', 'sha1': '01'},
        {'name': 'x.bin', 'size': '4', 'status': 'nodump'}]


def test_the_same_release_is_not_downloaded_again(run, monkeypatch):
    good = f'cat <<"END"\n{LISTING}END'
    first = run(good)
    second = run('exit 3')  # it would fail if it ran
    assert (second.fetched.result, second.fetched.changed) == ('ok', False)
    assert (second.placed, second.downloaded) == (first.placed, first.downloaded)
    assert [str(one.action) for one in second.processed.results] == ['Unchanged']
    monkeypatch.setitem(OLD, 'tag_name', 'v3.7.0-478-c')  # a new release: it runs
    assert run('exit 3').fetched.result == 'failed'
    assert run(good).placed == ['Pinball/VPinMAME/VPinMAME 3.7.0-478-c.dat']


@pytest.mark.parametrize(('script', 'system'), [
    ('echo broken >&2; exit 3', 'linux-x64'), ('echo "<mame>"', 'linux-x64'), ('echo "<mame/>"', 'linux-x64'),
    (None, 'linux-x64'), ('', 'osx-x64'), ('', 'amiga')])
def test_a_failed_fetch(run, script, system):
    done = run(script, system)
    assert (done.fetched.result, done.placed) == ('failed', [])
