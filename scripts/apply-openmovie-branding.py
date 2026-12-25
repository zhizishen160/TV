#!/usr/bin/env python3
"""Apply the OpenMovie product identity to the pinned WebHomeTV source checkout."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
gradle = root / "app/build.gradle"
text = gradle.read_text(encoding="utf-8")

replacements = [
    (r'applicationId\s+"com\.silent\.android\.webhtv"', 'applicationId "com.openmovie.app"'),
    (r'versionCode\s+560', 'versionCode 100'),
    (r'versionName\s+"5\.6\.0"', 'versionName "1.0.0"'),
]
for pattern, replacement in replacements:
    text, count = re.subn(pattern, replacement, text, count=1)
    if count != 1:
        raise SystemExit(f"Branding patch failed: expected one match for {pattern!r}, got {count}")
gradle.write_text(text, encoding="utf-8")

resource_root = root / "app/src/main/res"
updated = 0
for path in resource_root.glob("values*/strings.xml"):
    content = path.read_text(encoding="utf-8")
    patched, count = re.subn(
        r'(<string\s+name="app_name"[^>]*>).*?(</string>)',
        r'\1OpenMovie\2',
        content,
        count=1,
        flags=re.DOTALL,
    )
    if count:
        path.write_text(patched, encoding="utf-8")
        updated += 1
if not updated:
    raise SystemExit("Branding patch failed: app_name resource was not found")

settings = root / "settings.gradle"
content = settings.read_text(encoding="utf-8")
content, count = re.subn(r'rootProject\.name\s*=\s*"[^"]+"', 'rootProject.name = "OpenMovie"', content, count=1)
if count:
    settings.write_text(content, encoding="utf-8")

readme = root / "README.md"
if readme.exists():
    content = readme.read_text(encoding="utf-8")
    content = re.sub(r"^# WebHomeTV\s*$", "# OpenMovie", content, count=1, flags=re.MULTILINE)
    readme.write_text(content, encoding="utf-8")

print(f"OpenMovie branding applied: applicationId=com.openmovie.app, version=1.0.0, app_name resources={updated}")
