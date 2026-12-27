# Extraction link regression tests

Build the console and SFX bundles using the repository makefiles, then run:

```sh
make -C CPP/7zip/Bundles/Alone2 -j2 -f ../../cmpl_gcc.mak
make -C CPP/7zip/Bundles/SFXCon -j2 -f ../../cmpl_gcc.mak
python3 tests/extraction_links.py \
  --binary CPP/7zip/Bundles/Alone2/b/g/7zz \
  --sfx-module CPP/7zip/Bundles/SFXCon/b/g/7zCon \
  --work-dir /path/to/test-work \
  --require-symlinks
```

Python 3.8 or later is sufficient. The tests create only disposable files and
in-tree link targets inside a temporary directory beneath `--work-dir`.
They check normal files, relative links and terminal link chains, relative and
absolute output paths, overwrite/skip/auto-rename modes, duplicate archive
names, regular hard links, placeholder cleanup, ordinary anti-item behavior,
rejection of a pre-existing in-tree file link, and an SFX round trip.
The directory-link cases check regular output, archive-link target validation,
and anti-item handling. Windows additionally runs the same checks with NTFS
junctions. Targets stay inside the disposable output tree, and the tests assert
rejection, preserved existing contents, and absence of unexpected new output.

On Windows, pass the Windows `7zz.exe` and `7zCon.exe` builds. Creating symbolic
links requires the corresponding Windows permission. Without it, the default
run reports the affected cases as skipped; `--require-symlinks` makes that a
failure instead. Do not report a skipped case as tested. Omitting `--sfx-module`
skips the SFX check.

The workflow runs both Ubuntu GCC and Windows MSVC builds. Its Windows job uses
the repository's native `nmake` files for x64 console and SFX binaries and passes
`--require-symlinks`. It also runs on `ci/extraction-links-*` staging branches,
so a fork can validate a candidate before updating an existing pull request.
There are 23 applicable tests on POSIX and 26 on Windows; the three additional
Windows cases cover junctions.

These are functional regression checks. They do not establish race resistance
against concurrent filesystem changes. The current archive-link exception is
limited to a validated, successfully created link at the final target component;
intermediate directory links remain restricted.
