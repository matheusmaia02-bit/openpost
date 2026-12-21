"""Build an unsigned, dependency-light Finder app. No network or system changes."""
from pathlib import Path
import plistlib
import tempfile
import zipfile
import shutil
from openpost import __version__

ROOT = Path(__file__).resolve().parent
PLIST = dict(
    CFBundleExecutable="OpenPost", CFBundleIdentifier="org.openpost.local",
    CFBundleName="OpenPost", CFBundleDisplayName="OpenPost", CFBundlePackageType="APPL",
    CFBundleInfoDictionaryVersion="6.0", CFBundleShortVersionString=__version__,
    CFBundleVersion=__version__, NSHighResolutionCapable=True, CFBundleIconFile="OpenPost.icns",
    CFBundleDocumentTypes=[dict(CFBundleTypeName="Video or folder", CFBundleTypeRole="Viewer",
                                LSHandlerRank="Alternate", LSItemContentTypes=["public.movie", "public.folder",
                                "public.mpeg-4", "com.apple.quicktime-movie", "public.video"])],
)


def build(dest):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d) / ("OpenPost " + __version__)
        content = work / "OpenPost.app" / "Contents"
        resources = content / "Resources"
        (content / "MacOS").mkdir(parents=True)
        (resources / "openpost").mkdir(parents=True)
        (content / "Info.plist").write_bytes(plistlib.dumps(PLIST))
        start = content / "MacOS" / "OpenPost"
        shutil.copyfile(ROOT / "launch-mac.command", start)
        start.chmod(0o755)
        for p in sorted((ROOT / "openpost").glob("*.py")):
            shutil.copyfile(p, resources / "openpost" / p.name)
        shutil.copyfile(ROOT / "OpenPost.icns", resources / "OpenPost.icns")
        shutil.copyfile(ROOT / "LICENSE", work / "LICENSE.txt")
        shutil.copyfile(ROOT / "MAC.md", work / "LEIA-ME.txt")
        with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for item in sorted(work.rglob("*")):
                archive.write(item, item.relative_to(d))
    return dest


if __name__ == "__main__":
    print(build(ROOT / "dist" / f"OpenPost-{__version__}-macOS.zip"))
