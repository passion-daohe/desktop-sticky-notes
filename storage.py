import json
import os
import sys
import uuid
import winreg
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def get_data_dir() -> Path:
    app_dir = get_app_dir()
    if getattr(sys, "frozen", False):
        if (app_dir / "portable.flag").exists():
            return app_dir
        appdata = os.environ.get("APPDATA")
        data_dir = (Path(appdata) if appdata else Path.home()) / "DesktopStickyNotes"
        data_dir.mkdir(parents=True, exist_ok=True)
        return data_dir
    return app_dir


APP_DIR = get_app_dir()
DATA_DIR = get_data_dir()
DATA_FILE = DATA_DIR / "data.json"
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_REG_NAME = "DesktopStickyNotesApp"


def today_str() -> str:
    return date.today().strftime("%Y-%m-%d")


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def default_data() -> Dict[str, Any]:
    today = today_str()
    now = now_str()
    return {
        "last_reset_date": today,
        "settings": {
            "theme": "warm_paper",
            "opacity": 0.96,
            "always_on_top": True,
            "geometry": [None, None, 370, 560],
            "collapsed": False,
            "active_tab": "all",
            "hotkey": "ctrl_alt_n",
        },
        "tasks": [
            {
                "id": uuid.uuid4().hex[:10],
                "text": "早上花 5 分钟确认今天最重要的 3 件事",
                "done": False,
                "recurring": True,
                "created_at": now,
                "completed_count": 0,
            },
            {
                "id": uuid.uuid4().hex[:10],
                "text": "睡前回顾今天记下的闪念灵感",
                "done": False,
                "recurring": True,
                "created_at": now,
                "completed_count": 0,
            },
        ],
        "notes": [
            {
                "id": uuid.uuid4().hex[:10],
                "text": "欢迎使用桌面闪念便签！按窗口左下角显示的快捷键（Alt+Q 或 Ctrl+Alt+N）随时呼出记录灵感，也可以点「转任务」把想法变成今日待办。",
                "created_at": now,
                "pinned": True,
            }
        ],
        "archived_tasks": [],
    }


class StorageManager:
    def __init__(self, data_path: Path = DATA_FILE):
        self.data_path = data_path
        self.data: Dict[str, Any] = self._load()
        self.check_daily_reset()

    def _load(self) -> Dict[str, Any]:
        if not self.data_path.exists():
            data = default_data()
            self._write_atomic(data)
            return data
        try:
            with open(self.data_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            base = default_data()
            # Merge missing top-level keys safely
            for key, val in base.items():
                if key not in loaded:
                    loaded[key] = val
            for k, v in base["settings"].items():
                if k not in loaded["settings"]:
                    loaded["settings"][k] = v
            return loaded
        except Exception:
            # Backup corrupted file and start fresh
            backup = self.data_path.with_suffix(".bak.json")
            try:
                if self.data_path.exists():
                    self.data_path.replace(backup)
            except Exception:
                pass
            data = default_data()
            self._write_atomic(data)
            return data

    def _write_atomic(self, payload: Dict[str, Any]) -> None:
        tmp_path = self.data_path.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.data_path)

    def save(self) -> None:
        self._write_atomic(self.data)

    def check_daily_reset(self) -> bool:
        """Reset recurring daily tasks on a new day; archive completed one-off tasks."""
        today = today_str()
        if self.data.get("last_reset_date") == today:
            return False

        remaining_tasks: List[Dict[str, Any]] = []
        archived = self.data.setdefault("archived_tasks", [])

        for task in self.data.get("tasks", []):
            if task.get("recurring", False):
                task["done"] = False
                remaining_tasks.append(task)
            else:
                if task.get("done", False):
                    task["archived_at"] = self.data.get("last_reset_date", today)
                    archived.insert(0, task)
                else:
                    # Carry over unfinished one-off tasks
                    remaining_tasks.append(task)

        # Keep archive list bounded
        self.data["archived_tasks"] = archived[:200]
        self.data["tasks"] = remaining_tasks
        self.data["last_reset_date"] = today
        self.save()
        return True

    # ---- Tasks ----
    def get_tasks(self) -> List[Dict[str, Any]]:
        tasks = self.data.get("tasks", [])
        # Undone first, recurring before one-off
        return sorted(
            tasks,
            key=lambda t: (bool(t.get("done", False)), not bool(t.get("recurring", False))),
        )

    def add_task(self, text: str, recurring: bool = True) -> Dict[str, Any]:
        task = {
            "id": uuid.uuid4().hex[:10],
            "text": text.strip(),
            "done": False,
            "recurring": recurring,
            "created_at": now_str(),
            "completed_count": 0,
        }
        self.data["tasks"].insert(0, task)
        self.save()
        return task

    def toggle_task(self, task_id: str) -> None:
        for task in self.data["tasks"]:
            if task["id"] == task_id:
                new_state = not bool(task.get("done", False))
                task["done"] = new_state
                if new_state:
                    task["completed_count"] = int(task.get("completed_count", 0)) + 1
                else:
                    task["completed_count"] = max(0, int(task.get("completed_count", 0)) - 1)
                self.save()
                return

    def toggle_task_recurring(self, task_id: str) -> None:
        for task in self.data["tasks"]:
            if task["id"] == task_id:
                task["recurring"] = not bool(task.get("recurring", False))
                self.save()
                return

    def update_task_text(self, task_id: str, new_text: str) -> None:
        for task in self.data["tasks"]:
            if task["id"] == task_id:
                task["text"] = new_text.strip()
                self.save()
                return

    def delete_task(self, task_id: str) -> None:
        self.data["tasks"] = [t for t in self.data["tasks"] if t["id"] != task_id]
        self.save()

    # ---- Notes ----
    def get_notes(self, query: str = "") -> List[Dict[str, Any]]:
        notes = self.data.get("notes", [])
        q = query.strip().lower()
        if q:
            notes = [n for n in notes if q in n.get("text", "").lower()]
        # Pinned first, then newest first (insertion order)
        return sorted(notes, key=lambda n: not bool(n.get("pinned", False)))

    def add_note(self, text: str) -> Dict[str, Any]:
        note = {
            "id": uuid.uuid4().hex[:10],
            "text": text.strip(),
            "created_at": now_str(),
            "pinned": False,
        }
        self.data["notes"].insert(0, note)
        self.save()
        return note

    def update_note_text(self, note_id: str, new_text: str) -> None:
        for note in self.data["notes"]:
            if note["id"] == note_id:
                note["text"] = new_text.strip()
                self.save()
                return

    def toggle_note_pin(self, note_id: str) -> None:
        for note in self.data["notes"]:
            if note["id"] == note_id:
                note["pinned"] = not bool(note.get("pinned", False))
                self.save()
                return

    def delete_note(self, note_id: str) -> None:
        self.data["notes"] = [n for n in self.data["notes"] if n["id"] != note_id]
        self.save()

    # ---- Settings ----
    def get_setting(self, key: str, default: Any = None) -> Any:
        return self.data.get("settings", {}).get(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        self.data.setdefault("settings", {})[key] = value
        self.save()

    # ---- Export ----
    def export_markdown(self, target_path: Path) -> Path:
        lines = [
            f"# 桌面便签与每日任务导出 ({today_str()})",
            "",
            "## 每日与待办任务",
            "",
        ]
        for t in self.get_tasks():
            mark = "x" if t.get("done") else " "
            tag = " `[每日重复]`" if t.get("recurring") else " `[单次]`"
            lines.append(f"- [{mark}] {t['text']}{tag}")

        lines.extend(["", "## 闪念灵感记录", ""])
        for n in self.get_notes():
            pin = "📌 " if n.get("pinned") else ""
            lines.append(f"- **{n.get('created_at', '')}** {pin}{n['text']}")

        target_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return target_path


# ---- Windows Autostart Helper ----
def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_REG_NAME)
            return True
    except FileNotFoundError:
        return False
    except Exception:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    python_exe = Path(sys.executable)
                    pythonw = python_exe.with_name("pythonw.exe")
                    launcher = str(pythonw if pythonw.exists() else python_exe)
                    main_script = str(APP_DIR / "main.py")
                    cmd = f'"{launcher}" "{main_script}"'
                winreg.SetValueEx(key, APP_REG_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, APP_REG_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False
