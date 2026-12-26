"""The definition of the seed."""
import json
import platform
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from datoso.seed import (
    DatInfo,
    FetchContext,
    NameContext,
    NameParts,
    SeedDefinition,
    SeedFetchError,
    SeedOption,
    Source,
)

from datoso_seed_vpinmame import __description__, __version__

RELEASES = 'https://api.github.com/repos/vpinball/pinmame/releases'
BUILDS = {  # System: (start of the zip's name, program in it)
    'win-x64': ('PinMAME-', 'PinMAME.exe'),
    'win-x86': ('PinMAME-', 'PinMAME.exe'),
    'linux-x64': ('xpinmame-', 'xpinmame'),
    'osx-x64': ('xpinmame-', 'xpinmame'),
}
TIMEOUT = 600
GAME = ('name', 'cloneof', 'romof')
TEXTS = ('description', 'year', 'manufacturer')
ROM = ('name', 'merge', 'size', 'crc', 'sha1')


def name(dat: DatInfo, _ctx: NameContext) -> NameParts:
    """Name the DAT of VPinMAME."""
    system = 'VPinMAME' if (dat.name or '').startswith('VPinMAME') else dat.name
    return NameParts(system=system, date=dat.header.get('date'), version=dat.header.get('version'))


def default_system() -> str:
    """Return the build that runs here; WSL runs the Windows one, which every release has."""
    if platform.system() == 'Darwin':
        return 'osx-x64'
    wsl = any(Path('/proc/sys/fs/binfmt_misc').glob('WSLInterop*'))
    return 'win-x64' if platform.system() == 'Windows' or wsl else 'linux-x64'


def find_build(releases: list[dict], system: str) -> tuple[dict, str]:
    """Return the newest release that has the build, and the link of its zip."""
    start, _ = BUILDS[system]
    for release in sorted(releases, key=lambda one: one['published_at'] or '', reverse=True):
        for asset in release['assets']:
            if re.fullmatch(rf'{start}\d.*-{system}\.zip', asset['name']):  # not PinMAME-sc-…
                return release, asset['browser_download_url']
    msg = f'No release of PinMAME has a build for {system}'
    raise SeedFetchError(msg)


def fetch(ctx: FetchContext) -> None:
    """Make the DAT with the -listxml of the newest PinMAME; with the same release as before, take the DAT made then."""
    system = ctx.settings.get('System') or default_system()
    if system not in BUILDS:
        msg = f'System = {system}: it must be one of {", ".join(BUILDS)}'
        raise SeedFetchError(msg)
    releases = [one for one in json.loads(ctx.read(RELEASES)) if not one.get('draft')]
    release, link = find_build(releases, system)
    newest = max(releases, key=lambda one: one['published_at'] or '')
    if newest is not release:
        ctx.log.warning('PinMAME %s has no build for %s; %s is used', newest['tag_name'], system, release['tag_name'])
    version = release['tag_name'].removeprefix('v')
    output = ctx.folder() / f'VPinMAME {version}.dat'
    made = ctx.permanent('made')
    last = made / f'{version} {system} {__version__}.dat'  # a new seed may write another DAT
    if last.is_file():
        ctx.log.info('PinMAME %s: nothing new', version)
        shutil.copyfile(last, output)
        return
    folder = ctx.work / 'pinmame'
    try:
        shutil.unpack_archive(ctx.download(link), folder, 'zip')
    except (shutil.ReadError, OSError) as exc:
        msg = f'The zip of PinMAME cannot be read: {exc}'
        raise SeedFetchError(msg) from exc
    listing = ctx.work / 'listxml.xml'
    write_listxml(folder / BUILDS[system][1], listing)
    write_dat(listing, output, version, release['published_at'][:10])
    for old in made.glob('*'):
        old.unlink()
    shutil.copyfile(output, made / 'new.tmp')
    (made / 'new.tmp').replace(last)


def write_listxml(program: Path, output: Path) -> None:
    """Run ``pinmame -listxml > output``."""
    try:
        program.chmod(0o755)
        with output.open('wb') as file:
            done = subprocess.run([str(program), '-listxml'], cwd=program.parent, stdin=subprocess.DEVNULL,  # noqa: S603
                                  stdout=file, stderr=subprocess.PIPE, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        msg = f"Can't run {program.name} (a Windows build needs Windows or WSL): {exc}"
        raise SeedFetchError(msg) from exc
    if done.returncode != 0:
        msg = f'{program.name} -listxml failed ({done.returncode}): {done.stderr.decode(errors="ignore").strip()}'
        raise SeedFetchError(msg)


def write_dat(listing: Path, output: Path, version: str, date: str) -> None:
    """Write the DAT: a header, and what a DAT needs of each game (no dip switches, chips or samples)."""
    try:
        games = ET.parse(listing).getroot().findall('game')  # noqa: S314 - written by PinMAME
    except ET.ParseError as exc:
        msg = f'PinMAME wrote a listing that cannot be read: {exc}'
        raise SeedFetchError(msg) from exc
    if not games:
        msg = 'PinMAME wrote a listing with no games'
        raise SeedFetchError(msg)
    root = ET.Element('datafile')
    header = ET.SubElement(root, 'header')
    for key, value in {'name': 'VPinMAME', 'description': f'VPinMAME {version}', 'version': version, 'date': date,
                       'author': 'PinMAME', 'url': 'https://github.com/vpinball/pinmame'}.items():
        ET.SubElement(header, key).text = value
    for game in games:
        new = ET.SubElement(root, 'game', _only(game, GAME))
        for key in TEXTS:
            if text := game.findtext(key):
                ET.SubElement(new, key).text = text
        seen = set()
        for rom in game.findall('rom'):
            fields = _only(rom, ROM)
            if (status := rom.get('status', 'good')) != 'good':
                fields['status'] = status
            if (key := tuple(fields.items())) not in seen:  # a rom loaded in two regions is listed twice
                seen.add(key)
                ET.SubElement(new, 'rom', fields)
    ET.indent(root, '\t')
    ET.ElementTree(root).write(output, encoding='utf-8', xml_declaration=True)


def _only(element: ET.Element, keys: tuple[str, ...]) -> dict[str, str]:
    return {key: value for key in keys if (value := element.get(key)) is not None}


SEED = SeedDefinition(
    name='vpinmame', prefix='vpinmame', description=__description__, version=__version__,
    fetch=fetch,
    sources=(Source(folder='', namer=name),),
    rules=({'name': 'VPinMAME', 'priority': 75,  # above pleasuredome's MAME and PinMAME
            'key': 'name', 'operator': 'contains', 'value': 'VPinMAME'},),
    options=(
        SeedOption('--system', choices=tuple(BUILDS), config='System',
                   help='Build of PinMAME that makes the DAT; the default is the one that runs here'),
    ),
)
