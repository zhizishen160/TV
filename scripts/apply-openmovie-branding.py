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

# Harden TVBox subscription import: isolate malformed config sections, sites and Spider JAR failures.
vod_config = root / "app/src/main/java/com/fongmi/android/tv/api/config/VodConfig.java"
vod_text = vod_config.read_text(encoding="utf-8")
old_parse = """    private void parseConfig(Config config, JsonObject object) {
        initList(object);
        initLive(config, object);
        initWall(config, object);
        initSite(config, object);
        initParse(config, object);
        config.setLogo(Json.safeString(object, "logo"));
        config.setNotice(Json.safeString(object, "notice"));
        config.setDanmaku(Json.safeString(object, "danmaku"));
        config.setService(Service.objectFrom(object.get("service")));
    }"""
new_parse = """    private void safeConfigStep(String name, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException | LinkageError error) {
            com.github.catvod.crawler.SpiderDebug.log(TAG, "Skip invalid config section %s: %s", name, error.toString());
        }
    }

    private void parseConfig(Config config, JsonObject object) {
        safeConfigStep("headers/proxy/rules", () -> initList(object));
        safeConfigStep("live", () -> initLive(config, object));
        safeConfigStep("wallpaper", () -> initWall(config, object));
        safeConfigStep("sites", () -> initSite(config, object));
        safeConfigStep("parses", () -> initParse(config, object));
        safeConfigStep("metadata", () -> {
            config.setLogo(Json.safeString(object, "logo"));
            config.setNotice(Json.safeString(object, "notice"));
            config.setDanmaku(Json.safeString(object, "danmaku"));
            config.setService(Service.objectFrom(object.get("service")));
        });
    }"""
old_site = """    private void initSite(Config config, JsonObject object) {
        String spider = Json.safeString(object, "spider");
        BaseLoader.get().parseJar(spider, true);
        setSites(Json.safeListElement(object, "sites").stream().map(e -> Site.objectFrom(e, spider)).distinct().collect(Collectors.toCollection(ArrayList::new)));
        Map<String, Site> items = Site.findAll().stream().collect(Collectors.toMap(Site::getKey, Function.identity()));
        getSites().forEach(site -> site.sync(items.get(site.getKey())));
        CustomCspSetting.Result custom = CustomCspSetting.inject(getSites());
        Site home = !custom.home().isEmpty() ? custom.home() : getSites().stream().filter(item -> item.getKey().equals(config.getHome())).findFirst().orElse(getSites().isEmpty() ? new Site() : getSites().get(0));
        setHome(config, home, false);
    }"""
new_site = """    private void initSite(Config config, JsonObject object) {
        String spider = Json.safeString(object, "spider");
        List<Site> parsed = new ArrayList<>();
        for (com.google.gson.JsonElement element : Json.safeListElement(object, "sites")) {
            try {
                Site site = Site.objectFrom(element, spider);
                if (site != null && !site.isEmpty() && !TextUtils.isEmpty(site.getApi())) parsed.add(site);
            } catch (RuntimeException | LinkageError error) {
                com.github.catvod.crawler.SpiderDebug.log(TAG, "Skip malformed site: %s", error.toString());
            }
        }
        setSites(parsed.stream().distinct().collect(Collectors.toCollection(ArrayList::new)));
        try {
            if (!TextUtils.isEmpty(spider)) BaseLoader.get().parseJar(spider, true);
        } catch (RuntimeException | LinkageError error) {
            com.github.catvod.crawler.SpiderDebug.log(TAG, "Spider JAR unavailable during import: %s", error.toString());
        }
        Map<String, Site> items = Site.findAll().stream().collect(Collectors.toMap(Site::getKey, Function.identity(), (first, ignored) -> first));
        getSites().forEach(site -> site.sync(items.get(site.getKey())));
        CustomCspSetting.Result custom = CustomCspSetting.inject(getSites());
        Site home = !custom.home().isEmpty() ? custom.home() : getSites().stream().filter(item -> item.getKey().equals(config.getHome())).findFirst().orElse(getSites().isEmpty() ? new Site() : getSites().get(0));
        setHome(config, home, false);
    }"""
if old_parse not in vod_text:
    raise SystemExit("Could not locate parseConfig block; aborting.")
if old_site not in vod_text:
    raise SystemExit("Could not locate initSite block; aborting.")
vod_text = vod_text.replace(old_parse, new_parse, 1)
vod_text = vod_text.replace(old_site, new_site, 1)
vod_config.write_text(vod_text, encoding="utf-8")
print(f"OpenMovie branding and isolated subscription import patch applied; app_name resources={updated}")
