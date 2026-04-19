from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


BASE14_FONT_MAP = {
    "courier": "cour",
    "courierbold": "cobo",
    "courierbolditalic": "cobi",
    "courierboldoblique": "cobi",
    "courieritalic": "coit",
    "courieroblique": "coit",
    "helvetica": "helv",
    "helveticabold": "hebo",
    "helveticabolditalic": "hebi",
    "helveticaboldoblique": "hebi",
    "helveticaitalic": "heit",
    "helveticaoblique": "heit",
    "symbol": "symb",
    "timesbold": "tibo",
    "timesbolditalic": "tibi",
    "timesitalic": "tiit",
    "timesroman": "tiro",
    "zapfdingbats": "zadb",
}
CARLITO_FONT_FILES = {
    "regular": "Carlito-Regular.ttf",
    "bold": "Carlito-Bold.ttf",
    "italic": "Carlito-Italic.ttf",
    "bolditalic": "Carlito-BoldItalic.ttf",
}
CARLITO_FONT_BASE_URL = "https://raw.githubusercontent.com/googlefonts/carlito/main/fonts/ttf"
SYSTEM_FONT_SUFFIXES = {".otc", ".otf", ".ttc", ".ttf"}


def normalize_font_key(font_name: str) -> str:
    return "".join(ch for ch in font_name.casefold() if ch.isalnum())


def strip_subset_prefix(font_name: str) -> str:
    parts = font_name.split("+", 1)
    return parts[1] if len(parts) == 2 else font_name


def candidate_font_keys(font_name: str) -> list[str]:
    raw = strip_subset_prefix(font_name).strip()
    if not raw:
        return []

    candidates = [normalize_font_key(raw)]
    family, _, style = raw.partition("-")
    if family:
        candidates.append(normalize_font_key(family))
    if family and style:
        candidates.append(normalize_font_key(f"{family}{style}"))

    common_suffixes = ("psmt", "mt", "ps")
    for key in list(candidates):
        for suffix in common_suffixes:
            if key.endswith(suffix) and len(key) > len(suffix) + 2:
                candidates.append(key[: -len(suffix)])

    deduped: list[str] = []
    seen: set[str] = set()
    for key in candidates:
        if key and key not in seen:
            deduped.append(key)
            seen.add(key)
    return deduped


def make_font_alias(font_name: str) -> str:
    alias = normalize_font_key(strip_subset_prefix(font_name))
    if not alias:
        alias = "replacementfont"
    return f"f_{alias[:40]}"


def standard_font_roots() -> tuple[Path, ...]:
    roots: list[Path] = []

    if sys.platform == "darwin":
        roots.extend(
            [
                Path("/System/Library/Fonts"),
                Path("/Library/Fonts"),
                Path.home() / "Library" / "Fonts",
            ]
        )
    elif os.name == "nt":
        windir = os.environ.get("WINDIR")
        if windir:
            roots.append(Path(windir) / "Fonts")
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            roots.append(Path(local_app_data) / "Microsoft" / "Windows" / "Fonts")
    else:
        roots.extend(
            [
                Path("/usr/share/fonts"),
                Path("/usr/local/share/fonts"),
                Path.home() / ".fonts",
                Path.home() / ".local" / "share" / "fonts",
            ]
        )
        xdg_data_home = os.environ.get("XDG_DATA_HOME")
        if xdg_data_home:
            roots.append(Path(xdg_data_home) / "fonts")

    deduped: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        if root not in seen:
            deduped.append(root)
            seen.add(root)
    return tuple(deduped)


def font_cache_dir() -> Path:
    override = os.environ.get("PDFREPLACE_FONT_CACHE_DIR")
    if override:
        return Path(override).expanduser()

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "pdfreplace" / "fonts"
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "pdfreplace" / "fonts"

    xdg_cache_home = os.environ.get("XDG_CACHE_HOME")
    if xdg_cache_home:
        return Path(xdg_cache_home) / "pdfreplace" / "fonts"
    return Path.home() / ".cache" / "pdfreplace" / "fonts"


def cached_or_downloaded_carlito_font(style: str) -> Path | None:
    cache_dir = font_cache_dir()
    fontfile = cache_dir / CARLITO_FONT_FILES[style]
    if fontfile.is_file():
        return fontfile

    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(
            f"{CARLITO_FONT_BASE_URL}/{CARLITO_FONT_FILES[style]}",
            timeout=20,
        ) as response:
            data = response.read()
    except (OSError, urllib.error.URLError):
        return None

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=cache_dir, delete=False) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)
        tmp_path.replace(fontfile)
    except OSError:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        return None

    return fontfile


def resolve_carlito_fallback(span_font: str) -> tuple[str | None, str | None]:
    keys = candidate_font_keys(span_font)
    if not any(key.startswith("calibri") for key in keys):
        return None, None

    joined_keys = " ".join(keys)
    is_bold = "bold" in joined_keys
    is_italic = "italic" in joined_keys or "oblique" in joined_keys

    if is_bold and is_italic:
        style = "bolditalic"
    elif is_bold:
        style = "bold"
    elif is_italic:
        style = "italic"
    else:
        style = "regular"

    fontfile = cached_or_downloaded_carlito_font(style)
    if fontfile is not None:
        return make_font_alias(f"Carlito-{style}"), str(fontfile)

    return None, None


@functools.lru_cache(maxsize=1)
def load_system_font_index() -> dict[str, str]:
    index: dict[str, str] = {}
    fc_list = shutil.which("fc-list")

    if fc_list:
        result = subprocess.run(
            [fc_list, "--format", "%{file}\t%{family}\t%{style}\n"],
            capture_output=True,
            check=False,
            text=True,
        )
        for line in result.stdout.splitlines():
            file_name, sep, metadata = line.partition("\t")
            if not sep or not file_name:
                continue
            family_blob, sep, style_blob = metadata.partition("\t")
            if not sep:
                continue

            family_names = [name.strip() for name in family_blob.split(",") if name.strip()]
            style_name = style_blob.split(",")[0].strip()
            style_key = normalize_font_key(style_name)

            for family_name in family_names:
                family_key = normalize_font_key(family_name)
                if not family_key:
                    continue
                index.setdefault(family_key, file_name)
                if style_key:
                    index.setdefault(f"{family_key}{style_key}", file_name)

            stem_key = normalize_font_key(Path(file_name).stem)
            if stem_key:
                index.setdefault(stem_key, file_name)

    for root in standard_font_roots():
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.casefold() not in SYSTEM_FONT_SUFFIXES:
                continue
            stem_key = normalize_font_key(path.stem)
            if stem_key:
                index.setdefault(stem_key, str(path))

    return index


def resolve_replacement_font(span_font: str | None) -> tuple[str | None, str | None]:
    if not span_font:
        return None, None

    for key in candidate_font_keys(span_font):
        base14 = BASE14_FONT_MAP.get(key)
        if base14:
            return base14, None

    system_font_index = load_system_font_index()
    for key in candidate_font_keys(span_font):
        fontfile = system_font_index.get(key)
        if fontfile:
            return make_font_alias(span_font), fontfile

    return resolve_carlito_fallback(span_font)
