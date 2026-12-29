"""Builds a release's three files into dist/release/v<world version>/.

    python tools/package_release.py
    python tools/package_release.py --check    (before publishing the GitHub release)

- FFRArchipelago.zip: the mod folder (enabled.txt, Scripts, Assets), to extract into ue4ss\\Mods.
- ff_resonance.apworld: built by tools/build_apworld.py.
- Final Fantasy Resonance.yaml: the template player yaml.

The folder also holds the release's notes (release_notes.md), written after packaging; packaging
again keeps them.

It stops when the shipped files (FFRArchipelago/ and apworld/) have changes that are not committed,
so every release is a commit. It prints the versions, the builds and the release's title, and the
commands that push the commit and tag it.

--check compares the tag on GitHub with this checkout: the tag must exist and ship the same mod and
apworld files. v0.32.0 was published before its commit was pushed, so GitHub put the tag on an
older commit (ed5c027, not c9588fc).
"""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

import build_apworld

ROOT = build_apworld.ROOT
MOD = ROOT / "FFRArchipelago"
TEMPLATE = ROOT / "apworld" / "Final Fantasy Resonance.yaml"
# The release notes live beside the files they describe, out of the repository (decided 2026-12-14).
NOTES_NAME = "release_notes.md"
MOD_SCRIPTS = ("main.lua", "game.lua", "bridge.lua", "field_items.lua", "quests.lua", "gifts.lua", "cards.lua", "shops.lua",
               "deathlink.lua", "skill_checks.lua", "skills.lua", "music.lua", "awakening.lua", "mastery_list.lua", "libra.lua", "scans.lua", "traps.lua")   # B.SCRIPTS in bridge.lua


def mod_build(folder: Path) -> str:
    """The mod's build as bridge.build makes it: FNV-1a over its scripts, carriage returns left out."""
    h = 2166136261
    for name in MOD_SCRIPTS:
        for byte in (folder / "Scripts" / name).read_bytes().replace(b"\r", b""):
            h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
    return f"{h:08x}"


def mod_version() -> str:
    return re.search(r'local VERSION = "([^"]+)"', (MOD / "Scripts" / "main.lua").read_text(encoding="utf-8")).group(1)


def world_version() -> str:
    return json.loads((build_apworld.SRC / "archipelago.json").read_text(encoding="utf-8"))["world_version"]


SHIPPED = ("FFRArchipelago", "apworld")


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check, cwd=ROOT)


def uncommitted() -> list[str]:
    return git("status", "--porcelain", "--", *SHIPPED).stdout.splitlines()


def ships_same(a: str, b: str) -> bool:
    """True when commits a and b hold the same mod and apworld files."""
    return git("diff", "--quiet", a, b, "--", *SHIPPED, check=False).returncode == 0


def remote_tag(tag: str) -> str | None:
    """The commit the tag points at on origin, or None when origin has no such tag."""
    lines = git("ls-remote", "origin", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}").stdout.splitlines()
    refs = dict(reversed(line.split("\t")) for line in lines)
    return refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")


def check(world: str) -> int:
    commit = remote_tag(world)
    if not commit:
        print(f"GitHub has no tag {world} yet. Push the commit, then: git tag {world} <commit>; git push origin {world}")
        return 1
    if git("cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode != 0:
        git("fetch", "--no-tags", "origin", f"refs/tags/{world}")
    if not ships_same(commit, "HEAD"):
        print(f"Tag {world} on GitHub is {commit[:7]}, which ships different files from this checkout "
              f"({git('rev-parse', '--short', 'HEAD').stdout.strip()}). Move the tag before publishing.")
        return 1
    print(f"Tag {world} on GitHub is {commit[:7]} and ships the same files as this checkout: ok")
    return 0


def package(out: Path) -> dict[str, str]:
    """Writes the three files into `out` and returns the versions and builds they carry."""
    out.mkdir(parents=True, exist_ok=True)
    mod_files = [MOD / "enabled.txt", *sorted((MOD / "Scripts").glob("*.lua")), *sorted((MOD / "Assets").iterdir())]
    with zipfile.ZipFile(out / "FFRArchipelago.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for file in mod_files:
            z.write(file, Path("FFRArchipelago") / file.relative_to(MOD))
    build_apworld.main()
    shutil.copy2(build_apworld.OUT, out / build_apworld.OUT.name)
    shutil.copy2(TEMPLATE, out / TEMPLATE.name)
    with zipfile.ZipFile(out / build_apworld.OUT.name) as z:
        world_build = json.loads(z.read("ff_resonance/archipelago.json"))["build"]
    return {"world": world_version(), "world_build": world_build, "mod": mod_version(), "mod_build": mod_build(MOD)}


def main() -> int:
    if "--check" in sys.argv[1:]:
        return check(world_version())
    changed = uncommitted()
    if changed:
        print("Commit these first, so the release is a commit:\n  " + "\n  ".join(changed))
        return 1
    world = world_version()
    out = build_apworld.DIST / "release" / f"v{world}"
    # Only the shipped files are written again: the folder also keeps the release notes.
    release = package(out)
    print(f"Release v{release['world']} (apworld {release['world']}, mod {release['mod']}) -> {out}")
    print(f"  apworld build {release['world_build']}, mod build {release['mod_build']}")
    if not (out / NOTES_NAME).exists():
        print(f"  no release notes yet: {out / NOTES_NAME}")
    # The template comes from the Launcher's "Generate Template Options", which writes the world's
    # version into its requires block; an older one means it was not made again for this release.
    if f"Final Fantasy Resonance: {world} " not in TEMPLATE.read_text(encoding="utf-8-sig"):
        print(f"  the template yaml does not require world {world}: generate it again from the Launcher")
    commit = git("rev-parse", "--short", "HEAD").stdout.strip()
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    pushed = bool(git("branch", "-r", "--contains", commit).stdout.strip())
    print(f"Packaged from {commit} on {branch}" + ("" if pushed else ", not pushed yet") + ". Before the GitHub release:")
    if not pushed:
        print(f"  git push origin {branch}")
    print(f"  git tag {world} {commit}")
    print(f"  git push origin {world}")
    print("  python tools/package_release.py --check")
    print(f"  then make the release from the existing tag {world}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
