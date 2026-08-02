"""Ortak yardımcılar: yollar, slug üretimi, atomik JSON yazma."""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SHORTS_DIR = DATA_DIR / "shorts"
INDEX_DIR = DATA_DIR / "index"
CATALOG_PATH = DATA_DIR / "catalog.json"
ERRORS_PATH = DATA_DIR / "errors.json"

CHANNEL_SHORTS_URL = "https://www.youtube.com/@Hubeyb/shorts"
COOKIES_PATH = PROJECT_ROOT / "cookies.txt"


def ensure_js_runtime() -> str | None:
    """deno'yu PATH'e ekler.

    yt-dlp, YouTube'un 'n challenge' JS'ini çözmek için bir JS runtime'a ihtiyaç
    duyar; olmadan ses/video formatlarının hiçbiri görünmez (yalnızca storyboard
    resimleri listelenir). winget deno'yu PATH'e ekler ama yalnızca yeni
    kabuklarda geçerli olur, bu yüzden burada da arıyoruz.
    """
    if shutil.which("deno"):
        return "deno"
    candidates = [
        Path(os.environ.get("USERPROFILE", "")) / ".deno" / "bin" / "deno.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "deno.exe",
    ]
    winget_pkgs = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget_pkgs.exists():
        candidates.extend(winget_pkgs.glob("DenoLand.Deno*/deno.exe"))
    for c in candidates:
        if c and c.exists():
            os.environ["PATH"] = f"{c.parent}{os.pathsep}{os.environ.get('PATH', '')}"
            return str(c)
    return None


def ydl_base_opts(cookies: str | None = None, cookies_from_browser: str | None = None) -> dict:
    """Tüm yt-dlp çağrılarında kullanılan ortak seçenekler.

    - Kimlik: açık --cookies > --cookies-from-browser > proje kökündeki cookies.txt
    - remote_components: yt-dlp'nin EJS challenge çözücüsünü GitHub'dan çekmesine
      izin verir. Bu olmadan deno kurulu olsa bile 'n challenge' çözülemez.
    """
    opts: dict = {"remote_components": ["ejs:github"]}
    if cookies:
        opts["cookiefile"] = cookies
    elif cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    elif COOKIES_PATH.exists():
        opts["cookiefile"] = str(COOKIES_PATH)
    return opts


# Geriye dönük ad
ydl_auth_opts = ydl_base_opts

# Türkçe karakterler -> ASCII. unicodedata.normalize 'ı' ve 'ğ' için güvenilir
# sonuç vermediğinden açık eşleme kullanıyoruz.
_TR_MAP = str.maketrans(
    {
        "ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
        "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
        "â": "a", "Â": "a", "î": "i", "Î": "i", "û": "u", "Û": "u",
    }
)


def slugify(text: str, max_len: int = 60) -> str:
    """Başlığı dosya adı için güvenli, ASCII bir slug'a çevirir."""
    text = (text or "").translate(_TR_MAP)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > max_len:
        text = text[:max_len].rsplit("-", 1)[0]
    return text or "isimsiz"


def video_dir(upload_date: str | None, video_id: str, title: str) -> Path:
    """data/shorts/<yıl>/<YYYY-MM-DD>__<id>__<slug>/ yolunu üretir.

    upload_date yt-dlp'den 'YYYYMMDD' biçiminde gelir. Yoksa 'bilinmeyen' altına düşer.
    """
    if upload_date and len(upload_date) == 8 and upload_date.isdigit():
        year = upload_date[:4]
        date_str = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}"
    else:
        year = "bilinmeyen"
        date_str = "0000-00-00"
    return SHORTS_DIR / year / f"{date_str}__{video_id}__{slugify(title)}"


def write_json(path: Path, obj) -> None:
    """Atomik JSON yazımı: yarım kalan çalışmada bozuk dosya bırakmaz."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_api_key() -> str | None:
    """GROQ_API_KEY'i .env'den, ortamdan veya eski grok_api.txt'ten okur."""
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("GROQ_API_KEY=") and not line.startswith("#"):
                key = line.split("=", 1)[1].strip().strip("\"'")
                if key:
                    return key
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"].strip()
    legacy = PROJECT_ROOT / "grok_api.txt"
    if legacy.exists():
        key = legacy.read_text(encoding="utf-8").strip()
        if key:
            return key
    return None
