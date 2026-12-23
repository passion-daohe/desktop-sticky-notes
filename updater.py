import json
import re
import urllib.error
import urllib.request
from typing import Dict, Optional, Tuple

from PyQt5 import QtCore

from version import APP_VERSION, GITHUB_RELEASES_API, GITHUB_RELEASES_PAGE


def parse_version(ver_str: str) -> Tuple[int, ...]:
    cleaned = ver_str.strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0,)


def is_newer_version(remote_ver: str, local_ver: str = APP_VERSION) -> bool:
    r = parse_version(remote_ver)
    l = parse_version(local_ver)
    max_len = max(len(r), len(l))
    r = r + (0,) * (max_len - len(r))
    l = l + (0,) * (max_len - len(l))
    return r > l


class UpdateCheckThread(QtCore.QThread):
    """Background GitHub Releases update checker using Python stdlib only."""

    update_available = QtCore.pyqtSignal(dict)
    up_to_date = QtCore.pyqtSignal(str)
    check_failed = QtCore.pyqtSignal(str)

    def __init__(self, manual: bool = False, parent=None):
        super().__init__(parent)
        self.manual = manual

    def run(self):
        try:
            req = urllib.request.Request(
                GITHUB_RELEASES_API,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": f"DesktopStickyNotes/{APP_VERSION}",
                },
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                payload = json.loads(resp.read().decode("utf-8"))

            tag = str(payload.get("tag_name", "")).strip()
            if not tag:
                if self.manual:
                    self.up_to_date.emit(APP_VERSION)
                return

            if is_newer_version(tag, APP_VERSION):
                download_url = self._pick_asset_url(payload) or payload.get("html_url", GITHUB_RELEASES_PAGE)
                info: Dict[str, str] = {
                    "current_version": APP_VERSION,
                    "latest_version": tag.lstrip("vV"),
                    "tag": tag,
                    "notes": str(payload.get("body", "")).strip() or "包含功能改进与问题修复。",
                    "download_url": download_url,
                    "release_url": str(payload.get("html_url", GITHUB_RELEASES_PAGE)),
                }
                self.update_available.emit(info)
            elif self.manual:
                self.up_to_date.emit(APP_VERSION)

        except urllib.error.HTTPError as e:
            if e.code == 404 and self.manual:
                self.up_to_date.emit(APP_VERSION)
            elif self.manual:
                self.check_failed.emit(f"检查更新失败（HTTP {e.code}），请稍后重试。")
        except Exception:
            if self.manual:
                self.check_failed.emit("无法连接到 GitHub，请检查网络或代理设置后重试。")

    @staticmethod
    def _pick_asset_url(payload: dict) -> Optional[str]:
        assets = payload.get("assets") or []
        # Prefer Windows Setup installer (.exe), then portable .zip
        for asset in assets:
            name = str(asset.get("name", "")).lower()
            if name.endswith(".exe") and "setup" in name:
                return asset.get("browser_download_url")
        for asset in assets:
            name = str(asset.get("name", "")).lower()
            if name.endswith(".exe") or name.endswith(".zip"):
                return asset.get("browser_download_url")
        return None
