import base64, functools, glob, json, mimetypes, os, re, subprocess
import urllib.parse, urllib.request
from pathlib import Path
import webview

DATA = Path(os.environ.get("APPDATA", Path.home())) / "Shelf" / "library.json"
JUNK = re.compile(r"uninstall|readme|help|manual|documentation|release notes|website|"
                  r"redistributable|steamworks|proton|license|repair", re.I)
window = None

def read(path):
    return Path(path).read_text(encoding="utf-8", errors="ignore")

def entry(name, target, source, kind, art=""):
    return {"name": name, "target": target, "source": source, "kind": kind, "art": art}

def steam_games():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            root = winreg.QueryValueEx(k, "SteamPath")[0]
        libs = {root}
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        libs |= {p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', read(vdf))}
    except (ImportError, OSError):
        return []
    out = []
    for lib in libs:
        for f in glob.glob(os.path.join(glob.escape(lib), "steamapps", "appmanifest_*.acf")):
            text = read(f)
            i = re.search(r'"appid"\s+"(\d+)"', text)
            n = re.search(r'"name"\s+"([^"]+)"', text)
            if i and n and not JUNK.search(n[1]):
                art = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{i[1]}/library_600x900.jpg"
                out.append(entry(n[1], f"steam://rungameid/{i[1]}", "Steam", "game", art))
    return out

def epic_games():
    folder = os.path.join(os.environ.get("PROGRAMDATA", ""), "Epic", "EpicGamesLauncher", "Data", "Manifests")
    out = []
    for f in glob.glob(os.path.join(folder, "*.item")):
        try:
            m = json.loads(read(f))
            url = f"com.epicgames.launcher://apps/{m['AppName']}?action=launch&silent=true"
            out.append(entry(m["DisplayName"], url, "Epic", "game"))
        except (ValueError, KeyError, OSError):
            pass
    return out

def windows_apps():
    """Start menu and Store apps. Packages with a game config are Xbox games."""
    script = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$games = @(Get-AppxPackage | Where-Object { $_.InstallLocation -and (Test-Path (Join-Path $_.InstallLocation 'MicrosoftGame.config')) } | ForEach-Object PackageFamilyName)
@{ games = $games; apps = @(Get-StartApps) } | ConvertTo-Json -Depth 3 -Compress
"""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True,
                           encoding="utf-8", timeout=90,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    out = []
    for a in data.get("apps", []):
        name, appid = a.get("Name", ""), a.get("AppID", "")
        if not name or not appid or JUNK.search(name) or appid.startswith(("http", "steam:", "com.epic")):
            continue
        xbox = appid.split("!")[0] in data.get("games", [])
        out.append(entry(name, "shell:AppsFolder\\" + appid,
                         "Xbox" if xbox else "Windows", "game" if xbox else "app"))
    return out

def clean(name):
    name = re.sub(r"[™®©]", "", name.casefold())
    name = re.sub(r"\b(for )?(windows( 10| 11)?( edition)?|pc edition)\b|\(pc\)", "", name)
    return re.sub(r"[^a-z0-9]", "", name)

def steam_cover(name):
    """Cover URL for an exact title match, "" for no match, None if the search failed."""
    term = re.sub(r"[™®©]", "", name)
    query = urllib.parse.urlencode({"term": term, "l": "english", "cc": "GB"})
    try:
        with urllib.request.urlopen("https://store.steampowered.com/api/storesearch/?" + query, timeout=10) as r:
            items = json.load(r).get("items", [])
    except (OSError, ValueError):
        return None
    for i in items:
        if clean(i.get("name", "")) == clean(name):
            return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{i['id']}/library_600x900.jpg"
    return ""

@functools.lru_cache(maxsize=None)
def package_folders():
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "Get-AppxPackage | Select-Object PackageFamilyName,InstallLocation | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True,
                           encoding="utf-8", timeout=90,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {p["PackageFamilyName"]: p["InstallLocation"] for p in json.loads(r.stdout)}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return {}

def xbox_logo(target):
    """The game's own tile image from its install folder, as a data URI."""
    if not target.startswith("shell:AppsFolder\\") or "!" not in target:
        return ""
    folder = package_folders().get(target.split("\\", 1)[1].split("!")[0])
    if not folder:
        return ""
    for config in ("MicrosoftGame.config", "AppxManifest.xml"):
        try:
            text = read(os.path.join(folder, config))
        except OSError:
            continue
        for key in ("Square480x480Logo", "Square310x310Logo", "Square150x150Logo", "StoreLogo"):
            m = re.search(key + r'="([^"]+)"', text)
            if not m:
                continue
            path = Path(folder, m[1].replace("\\", os.sep))
            files = [f for f in path.parent.glob(glob.escape(path.stem) + "*" + path.suffix)
                     if f.stat().st_size < 4_000_000]
            if files:
                best = max(files, key=lambda f: f.stat().st_size)
                mime = mimetypes.guess_type(best.name)[0] or "image/png"
                return f"data:{mime};base64," + base64.b64encode(best.read_bytes()).decode()
    return ""

def pick(label, patterns):
    mode = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
    if mode is None:
        mode = webview.OPEN_DIALOG
    result = window.create_file_dialog(mode, file_types=(f"{label} ({patterns})",))
    return result[0] if result else None

class Api:
    def load(self):
        try:
            return json.loads(read(DATA))
        except FileNotFoundError:
            return []
        except ValueError:
            DATA.replace(DATA.with_suffix(".broken.json"))
            return []

    def save(self, items):
        DATA.parent.mkdir(parents=True, exist_ok=True)
        tmp = DATA.with_suffix(".tmp")
        tmp.write_text(json.dumps(items), encoding="utf-8")
        tmp.replace(DATA)

    def scan(self):
        found, seen = [], set()
        for item in steam_games() + epic_games() + windows_apps():
            key = item["name"].casefold()
            if key not in seen:
                seen.add(key)
                found.append(item)
        return sorted(found, key=lambda i: (i["kind"] != "game", i["name"].casefold()))

    def find_art(self, name, target):
        cover = steam_cover(name)
        return {"art": cover or "", "logo": xbox_logo(target), "checked": cover is not None}

    def browse(self):
        p = pick("Programs and shortcuts", "*.exe;*.lnk;*.url;*.bat")
        return entry(Path(p).stem, p, "Added by you", "app") if p else None

    def pick_icon(self):
        p = pick("Images", "*.png;*.jpg;*.jpeg;*.webp;*.gif;*.ico")
        if not p or os.path.getsize(p) > 4_000_000:
            return "too_big" if p else None
        mime = mimetypes.guess_type(p)[0] or "image/x-icon"
        return f"data:{mime};base64," + base64.b64encode(Path(p).read_bytes()).decode()

    def launch(self, target):
        try:
            if target.startswith("shell:"):
                subprocess.Popen(["explorer.exe", target])
            elif os.path.isfile(target):
                os.startfile(target, cwd=os.path.dirname(target))
            else:
                os.startfile(target)
            return True
        except OSError:
            return False

if __name__ == "__main__":
    window = webview.create_window("Shelf", str(Path(__file__).with_name("ui.html")), js_api=Api(),
                                   width=1200, height=780, min_size=(820, 560),
                                   background_color="#000000")
    webview.start()
