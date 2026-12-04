"""Загрузка неизменяемого выпуска открытых данных и исходных SVG Lucide."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw"
ICONS = ROOT / "resources" / "icons"
DATA_REPO = "pavlshe/kurs-radar.pro"
ICON_REPO = "lucide-icons/lucide"
ICON_ALIASES = {"building-2": "building-complex", "circle-help": "circle-question-mark",
                "trash-2": "trash", "filter": "funnel", "circle-alert": "circle-exclamation-point"}
FILES = {
    "courses.csv": "data/courses.csv",
    "prices_daily.csv": "data/history/prices_daily.csv",
    "schools.csv": "data/schools.csv",
    "directions.csv": "data/directions.csv",
    "SOURCE_README.md": "README.md",
}
NAMES = (
    "chart-no-axes-combined", "layout-dashboard", "list", "building-2",
    "import", "chart-line", "git-compare", "brain-circuit", "target",
    "chart-scatter", "file-chart-column", "user-round", "shield-check",
    "settings", "circle-help", "search", "refresh-cw", "plus", "pencil",
    "trash-2", "download", "log-out", "folder-open", "arrow-right",
    "database", "check", "external-link", "clock", "book-open",
    "filter", "save", "arrow-up-down", "chevron-down", "chevron-up", "chevron-right",
    "x", "info", "circle-alert", "panel-left", "flask-conical",
)


def fetch(url):
    request = Request(url, headers={"User-Agent": "CoursePrice-academic-data"})
    with urlopen(request, timeout=60) as response:
        return response.read()


def revision(repo):
    payload = json.loads(fetch(f"https://api.github.com/repos/{repo}/commits/main"))
    return payload["sha"]


def acquire_data(commit):
    DATA.mkdir(parents=True, exist_ok=True)
    entries = []
    for local_name, repo_name in FILES.items():
        url = f"https://raw.githubusercontent.com/{DATA_REPO}/{commit}/{repo_name}"
        payload = fetch(url)
        path = DATA / local_name
        path.write_bytes(payload)
        entries.append({
            "file": local_name,
            "url": url,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
        })
    manifest = {
        "source": "https://kurs-radar.pro/",
        "repository": f"https://github.com/{DATA_REPO}",
        "commit": commit,
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "files": entries,
    }
    (DATA / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    print("Данные:", commit, len(entries), "файлов")


def acquire_icons(commit):
    ICONS.mkdir(parents=True, exist_ok=True)
    base = f"https://raw.githubusercontent.com/{ICON_REPO}/{commit}"

    def save(name):
        body = fetch(f"{base}/icons/{ICON_ALIASES.get(name, name)}.svg")
        if b"<svg" not in body:
            raise ValueError(f"Некорректный SVG {name}")
        (ICONS / f"{name}.svg").write_bytes(body)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(save, NAMES))
    (ICONS / "LICENSE.txt").write_bytes(fetch(f"{base}/LICENSE"))
    (ICONS / "ORIGIN.txt").write_text(f"https://github.com/{ICON_REPO}\n{commit}\n", encoding="utf-8")
    print("Lucide:", commit, len(NAMES), "иконок")


def acquire_fonts():
    folder = ROOT / "resources" / "fonts"
    folder.mkdir(parents=True, exist_ok=True)
    base = "https://raw.githubusercontent.com/google/fonts/main/ofl/ptsans/"
    for name in ("PT_Sans-Web-Regular.ttf", "PT_Sans-Web-Bold.ttf", "OFL.txt"):
        (folder / name).write_bytes(fetch(base + name))


def theme_arrows():
    """Два цветовых варианта настоящих иконок для псевдоэлементов QSS."""
    for name in ("chevron-down", "chevron-up"):
        icon = ICONS / f"{name}.svg"
        source = icon.read_text(encoding="utf-8")
        for theme, color in (("light", "#4E656C"), ("dark", "#B6C8CE")):
            (ICONS / f"{name}-{theme}.svg").write_text(source.replace("currentColor",color),
                                                      encoding="utf-8")
    check=(ICONS/"check.svg").read_text(encoding="utf-8")
    for mode,color in (("light","#FFFFFF"),("dark","#152D30")):
        (ICONS/f"check-{mode}.svg").write_text(check.replace("currentColor",color),encoding="utf-8")


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(acquire_data, revision(DATA_REPO)),
                pool.submit(acquire_icons, revision(ICON_REPO))]
        for job in jobs:
            job.result()
    acquire_fonts()
    theme_arrows()
