#!/usr/bin/env python3
"""Exercise actual frontends against disposable package roots, never the host DB."""
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Lab:
    def __init__(self, directory, binaries):
        self.base = Path(directory)
        self.root = self.base / 'root'
        self.db = self.root / 'var/lib/pkg/db'
        self.db.parent.mkdir(parents=True)
        self.db.write_text('')
        self.config = self.root / 'etc/pkgadd.conf'
        self.config.parent.mkdir()
        self.config.write_text('')
        self.binaries = binaries

    def path(self, relative):
        return self.root / relative

    def archive(self, name, version, entries):
        path = self.base / (name + '#' + version + '.pkg.tar.gz')
        with tarfile.open(path, 'w:gz', format=tarfile.PAX_FORMAT) as out:
            for kind, filename, payload in entries:
                entry = tarfile.TarInfo(filename)
                entry.mode = 0o755 if kind == 'dir' else 0o644
                if kind == 'dir':
                    entry.type = tarfile.DIRTYPE
                    out.addfile(entry)
                elif kind == 'link':
                    entry.type = tarfile.SYMTYPE
                    entry.linkname = payload
                    out.addfile(entry)
                elif kind == 'hardlink':
                    entry.type = tarfile.LNKTYPE
                    entry.linkname = payload
                    out.addfile(entry)
                else:
                    content = payload.encode()
                    entry.size = len(content)
                    out.addfile(entry, io.BytesIO(content))
        return path

    def run(self, program, *args, success=True, use_root=True):
        command = [self.binaries[program]]
        if use_root:
            command += ['-r', str(self.root)]
        command += [str(arg) for arg in args]
        result = subprocess.run(command, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=20)
        if (result.returncode == 0) != success:
            raise AssertionError(f'{command}: exit {result.returncode}\n'
                                 f'{result.stdout}\n{result.stderr}')
        return result.stdout

    def installed(self, expected):
        actual = set(self.run('pkginfo', '-i').splitlines())
        require(actual == set(expected), f'installed: {actual!r} != {expected!r}')

    def manifest(self, name, expected):
        actual = set(self.run('pkginfo', '-l', name).splitlines())
        require(actual == set(expected), f'{name} manifest: {actual!r} != {expected!r}')


def lifecycle(lab):
    """Shared directories, cross-package links, policy, upgrade and removal."""
    first = lab.archive('target', '1', [('dir', 'usr/', ''),
        ('dir', 'usr/share/', ''), ('file', 'usr/share/value', 'target'),
        ('hardlink', 'usr/share/value-copy', 'usr/share/value')])
    second = lab.archive('links', '1', [('dir', 'usr/', ''),
        ('dir', 'usr/share/', ''), ('link', 'usr/share/alias', 'value')])
    footprint = lab.run('pkginfo', '-f', second, use_root=False)
    require('usr/share/alias -> value' in footprint, 'symlink footprint changed')
    lab.run('pkgadd', second)
    require(lab.path('usr/share/alias').is_symlink(), 'dangling link not installed')
    lab.run('pkgadd', first)
    require(lab.path('usr/share/alias').read_text() == 'target', 'link target')
    require(os.stat(lab.path('usr/share/value')).st_ino ==
            os.stat(lab.path('usr/share/value-copy')).st_ino, 'hardlink not preserved')
    output = lab.run('pkgchk', '-av', 'links')
    require('WARNING:' in output and 'target' in output and '(broken)' not in output,
            f'expected cross-package ownership diagnostic: {output}')
    lab.config.write_text('INSTALL ^etc/skip$ NO\nUPGRADE ^etc/keep$ NO\n')
    v1 = lab.archive('app', '1', [('dir', 'etc/', ''),
        ('file', 'etc/keep', 'old'), ('file', 'etc/skip', 'excluded'),
        ('file', 'etc/stale', 'old')])
    lab.run('pkgadd', v1)
    require(not lab.path('etc/skip').exists(), 'INSTALL NO ignored')
    lab.manifest('app', ['etc/', 'etc/keep', 'etc/stale'])
    lab.path('etc/keep').write_text('local customization')
    v2 = lab.archive('app', '2', [('dir', 'etc/', ''),
        ('file', 'etc/keep', 'new'), ('file', 'etc/skip', 'excluded'),
        ('file', 'etc/new', 'new')])
    lab.run('pkgadd', '-u', v2)
    require(lab.path('etc/keep').read_text() == 'local customization', 'protected file lost')
    require(lab.path('var/lib/pkg/rejected/etc/keep').read_text() == 'new', 'rejected version missing')
    require(not lab.path('etc/stale').exists(), 'stale file not removed')
    require(lab.path('etc/new').read_text() == 'new', 'new file missing')
    lab.manifest('app', ['etc/', 'etc/keep', 'etc/new'])
    lab.installed(['app 2', 'links 1', 'target 1'])
    lab.run('pkgrm', 'target')
    require(lab.path('usr/share/alias').is_symlink() and not lab.path('usr/share/alias').exists(),
            'target removal must leave dangling link')
    output = lab.run('pkgchk', '-l', 'links')
    require('(broken)' in output, f'dangling link not diagnosed: {output}')
    lab.run('pkgadd', first)
    lab.run('pkgrm', 'links')
    require(lab.path('usr/share/value').read_text() == 'target', 'link removal removed target')
    lab.run('pkgrm', 'target')
    lab.run('pkgrm', 'app')
    lab.installed([])


def failed_install(lab):
    """A late extraction failure must not publish the new package."""
    archive = lab.archive('bad', '1', [('dir', 'opt/', ''),
        ('file', 'opt/first', 'partial'), ('hardlink', 'opt/last', 'opt/missing')])
    before = lab.db.read_bytes()
    lab.run('pkgadd', archive, success=False)
    require(lab.db.read_bytes() == before, 'failed install committed DB')
    require(lab.path('opt/first').read_text() == 'partial', 'fixture did not reach mutation')
    lab.installed([])


def failed_upgrade(lab):
    """An extraction failure must not replace the last committed version."""
    v1 = lab.archive('app', '1', [('dir', 'opt/', ''), ('file', 'opt/old', 'old')])
    lab.run('pkgadd', v1)
    before = lab.db.read_bytes()
    v2 = lab.archive('app', '2', [('dir', 'opt/', ''), ('file', 'opt/new', 'new'),
                                  ('hardlink', 'opt/last', 'opt/missing')])
    lab.run('pkgadd', '-u', v2, success=False)
    require(lab.db.read_bytes() == before, 'failed upgrade committed DB')
    lab.installed(['app 1'])
    require(lab.path('opt/new').read_text() == 'new', 'fixture did not reach extraction')


def force_conflict(lab):
    """Failed forced install must not transfer persisted ownership."""
    old = lab.archive('old', '1', [('dir', 'opt/', ''), ('file', 'opt/value', 'old')])
    lab.run('pkgadd', old)
    before = lab.db.read_bytes()
    bad = lab.archive('new', '1', [('dir', 'opt/', ''), ('file', 'opt/value', 'new'),
                                   ('hardlink', 'opt/last', 'opt/missing')])
    lab.run('pkgadd', bad, success=False)
    require(lab.db.read_bytes() == before and lab.path('opt/value').read_text() == 'old',
            'unforced conflict mutated state')
    lab.run('pkgadd', '-f', bad, success=False)
    require(lab.db.read_bytes() == before, 'failed forced install transferred ownership')
    lab.installed(['old 1'])
    good = lab.archive('new', '2', [('dir', 'opt/', ''), ('file', 'opt/value', 'new')])
    lab.run('pkgadd', '-f', good)
    lab.manifest('new', ['opt/', 'opt/value'])
    lab.manifest('old', ['opt/'])
    lab.run('pkgrm', 'old')
    require(lab.path('opt/value').read_text() == 'new', 'old owner removed transferred file')


def policy(lab):
    """Alternate-root default and explicit config override; empty manifest refused."""
    lab.config.write_text('INSTALL .* NO\n')
    archive = lab.archive('app', '1', [('file', 'value', 'payload')])
    before = lab.db.read_bytes()
    lab.run('pkgadd', archive, success=False)
    require(lab.db.read_bytes() == before and not lab.path('value').exists(),
            'all-excluded install mutated state')
    override = lab.base / 'override.conf'
    override.write_text('INSTALL .* YES\n')
    lab.run('pkgadd', '-c', override, archive)
    lab.manifest('app', ['value'])
    require(lab.path('value').read_text() == 'payload', 'explicit config ignored')


def failed_commit(lab):
    """A database write failure is not success, even after extraction."""
    before = lab.db.read_bytes()
    (lab.db.parent / 'db.incomplete_transaction').mkdir()
    archive = lab.archive('app', '1', [('file', 'value', 'payload')])
    lab.run('pkgadd', archive, success=False)
    require(lab.db.read_bytes() == before, 'failed commit changed DB')
    require(lab.path('value').read_text() == 'payload', 'fixture did not reach extraction')
    lab.installed([])


def obsolete_protected(lab):
    """Protection applies to the old manifest, including policy-excluded paths."""
    lab.config.write_text('UPGRADE ^etc/.* NO\n')
    v1 = lab.archive('app', '1', [('dir', 'etc/', ''),
        ('file', 'etc/old', 'original'), ('file', 'etc/excluded', 'old excluded'),
        ('file', 'etc/missing', 'missing'), ('link', 'etc/alias', '/some/target'),
        ('file', 'etc/shared', 'shared'), ('file', 'etc/unprotected', 'delete')])
    lab.run('pkgadd', v1)
    lab.path('etc/old').write_text('local customization')
    lab.path('etc/old').chmod(0o600)
    old_inode = lab.path('etc/old').stat().st_ino
    lab.path('etc/missing').unlink()
    # Historical databases can contain shared file ownership. Seed that
    # state directly; normal pkgadd rejects conflicting non-directory paths.
    with lab.db.open('a') as db:
        db.write('other\n1\netc/shared\n\n')
    lab.config.write_text('UPGRADE ^etc/.* NO\nUPGRADE ^etc/unprotected$ YES\nINSTALL ^etc/excluded$ NO\n')
    v2 = lab.archive('app', '2', [('dir', 'etc/', ''),
        ('file', 'etc/new', 'replacement'), ('file', 'etc/excluded', 'new excluded')])
    lab.run('pkgadd', '-u', v2)
    rejected = lab.path('var/lib/pkg/rejected/etc')
    require((rejected / 'old').read_text() == 'local customization', 'obsolete config lost')
    require((rejected / 'old').stat().st_ino == old_inode and
            (rejected / 'old').stat().st_mode & 0o777 == 0o600, 'staged inode or mode changed')
    require((rejected / 'excluded').read_text() == 'old excluded', 'policy-excluded old file lost')
    require((rejected / 'alias').is_symlink() and os.readlink(rejected / 'alias') == '/some/target',
            'staged symlink changed')
    require(not (rejected / 'missing').exists() and not (rejected / 'unprotected').exists(),
            'missing or unprotected entry staged')
    require(not lab.path('etc/old').exists() and not lab.path('etc/excluded').exists() and
            not lab.path('etc/alias').is_symlink() and not lab.path('etc/unprotected').exists(),
            'obsolete objects left at original locations')
    require(lab.path('etc/shared').read_text() == 'shared' and not (rejected / 'shared').exists(),
            'shared path moved away from remaining owner')
    lab.manifest('app', ['etc/', 'etc/new'])
    lab.manifest('other', ['etc/shared'])
    lab.installed(['app 2', 'other 1'])
    lab.run('pkgrm', 'app')
    require((rejected / 'old').read_text() == 'local customization' and
            lab.path('etc/shared').read_text() == 'shared', 'package removal lost independent state')


def failed_staging(lab):
    """Never overwrite an earlier rejection, or publish a failed upgrade."""
    lab.config.write_text('UPGRADE ^etc/old$ NO\n')
    v1 = lab.archive('app', '1', [('dir', 'etc/', ''), ('file', 'etc/old', 'local'),
                                  ('file', 'etc/unprotected', 'old')])
    lab.run('pkgadd', v1)
    rejected = lab.path('var/lib/pkg/rejected/etc/old')
    rejected.parent.mkdir(parents=True)
    rejected.write_text('previous rejection')
    before = lab.db.read_bytes()
    v2 = lab.archive('app', '2', [('dir', 'etc/', ''), ('file', 'etc/new', 'new')])
    lab.run('pkgadd', '-u', v2, success=False)
    require(lab.db.read_bytes() == before and rejected.read_text() == 'previous rejection' and
            lab.path('etc/old').read_text() == 'local', 'failed staging lost state')
    require(lab.path('etc/unprotected').read_text() == 'old' and not lab.path('etc/new').exists(),
            'removal/extraction started before staging completed')
    lab.installed(['app 1'])
    # Operator resolves the collision and retries.
    rejected.rename(rejected.with_name('old.saved'))
    lab.run('pkgadd', '-u', v2)
    require(rejected.read_text() == 'local' and rejected.with_name('old.saved').read_text() == 'previous rejection',
            'retry lost preserved data')
    lab.installed(['app 2'])


def retry_staged_upgrade(lab):
    """After failed extraction, a retry must retain the already staged original."""
    lab.config.write_text('UPGRADE ^etc/old$ NO\n')
    v1 = lab.archive('app', '1', [('dir', 'etc/', ''), ('file', 'etc/old', 'local')])
    lab.run('pkgadd', v1)
    before = lab.db.read_bytes()
    bad = lab.archive('app', '2', [('dir', 'etc/', ''), ('hardlink', 'etc/bad', 'etc/missing')])
    lab.run('pkgadd', '-u', bad, success=False)
    rejected = lab.path('var/lib/pkg/rejected/etc/old')
    require(lab.db.read_bytes() == before and rejected.read_text() == 'local' and
            not lab.path('etc/old').exists(), 'failed upgrade lost staged original or DB')
    good = lab.archive('app', '2', [('dir', 'etc/', ''), ('file', 'etc/new', 'new')])
    lab.run('pkgadd', '-u', good)
    require(rejected.read_text() == 'local', 'retry discarded staged original')
    lab.installed(['app 2'])


def retained_directories(lab, bind_mount=False):
    """Keep retained directory objects, not their old metadata or stale children."""
    dirs = ['usr/', 'usr/src/', 'var/', 'var/cache/', 'var/cache/pkgmk/',
            'var/cache/pkgmk/work/', 'opt/', 'opt/obsolete/']
    v1 = lab.archive('layout', '1', [('dir', d, '') for d in dirs] +
                     [('file', 'opt/old', 'old')])
    lab.run('pkgadd', v1)
    work = lab.path('var/cache/pkgmk/work')
    src = lab.path('usr/src')
    work.chmod(0o700)
    mounted = False
    fds = []
    try:
        if bind_mount:
            source = lab.base / 'bind-source'
            source.mkdir()
            (source / 'sentinel').write_text('not package-owned')
            subprocess.run(['mount', '--bind', str(source), str(src)], check=True)
            mounted = True
        # Keep the old inodes alive so an allocator cannot recycle them and
        # accidentally make a delete/recreate operation look like retention.
        for path in (work, src):
            fds.append(os.open(path, os.O_RDONLY | os.O_DIRECTORY))
        def check_retained():
            for path, fd in zip((work, src), fds):
                require(path.is_dir(), f'retained directory disappeared: {path}')
                a, b = path.stat(), os.fstat(fd)
                require((a.st_dev, a.st_ino) == (b.st_dev, b.st_ino),
                        f'retained directory was replaced: {path}')

        remaining = [d for d in dirs if d != 'opt/obsolete/']
        entries = [('dir', d, '') for d in remaining] + [
            ('file', 'opt/new', 'new')]
        before = lab.db.read_bytes()
        # A failure before the first directory entry must not remove the
        # directories on which subsequent build/recovery operations depend.
        bad = lab.archive('layout', '2', [('hardlink', 'opt/bad', 'opt/missing')] + entries)
        lab.run('pkgadd', '-u', bad, success=False)
        require(lab.db.read_bytes() == before, 'failed upgrade committed DB')
        require(not lab.path('opt/old').exists(), 'fixture did not reach removal')
        check_retained()
        require(work.stat().st_mode & 0o777 == 0o700, 'failed upgrade changed directory mode')
        good = lab.archive('layout', '2', entries)
        lab.run('pkgadd', '-u', good)
        check_retained()
        require(work.stat().st_mode & 0o777 == 0o755, 'incoming directory mode not applied')
        require(not lab.path('opt/obsolete').exists(), 'obsolete directory not removed')
        require(not lab.path('opt/old').exists(), 'obsolete file not removed')
        lab.manifest('layout', remaining + ['opt/new'])
        lab.installed(['layout 2'])
        if mounted:
            require((src / 'sentinel').read_text() == 'not package-owned', 'mount contents changed')
            # Genuine uninstallation still fails when it reaches a mounted
            # directory; do not turn EBUSY into silent success globally.
            before = lab.db.read_bytes()
            lab.run('pkgrm', 'layout', success=False)
            require(lab.db.read_bytes() == before, 'failed removal committed DB')
            require((src / 'sentinel').read_text() == 'not package-owned', 'mount contents changed')
    finally:
        for fd in fds:
            os.close(fd)
        if mounted:
            subprocess.run(['umount', str(src)], check=True)


CASES = (lifecycle, failed_install, failed_upgrade, force_conflict, policy, failed_commit,
         obsolete_protected, failed_staging, retry_staged_upgrade, retained_directories)


def main():
    if os.getuid() != 0:
        print('pkgadd/pkgrm require real UID 0; run this integration test as root')
        return 77
    mounted = len(sys.argv) == 6 and sys.argv[5] == '--mounted-directories'
    if len(sys.argv) != 5 and not mounted:
        raise SystemExit('usage: package_lifecycle.py pkgadd pkgrm pkginfo pkgchk [--mounted-directories]')
    binaries = dict(zip(('pkgadd', 'pkgrm', 'pkginfo', 'pkgchk'),
                        map(os.path.abspath, sys.argv[1:5])))
    if mounted:
        with tempfile.TemporaryDirectory(prefix='pkgutils-mount-') as temp:
            retained_directories(Lab(temp, binaries), bind_mount=True)
        print('PASS: mounted retained directories', flush=True)
        return 0
    for case in CASES:
        with tempfile.TemporaryDirectory(prefix='pkgutils-lifecycle-') as temp:
            case(Lab(temp, binaries))
        print('PASS:', case.__name__, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
