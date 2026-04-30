"""Config management for HF Watcher."""

import json
from pathlib import Path
from typing import Optional
from datetime import datetime, timezone

DEFAULT_CONFIG_PATH = Path.home() / "hf-watcher" / "data" / "config.json"


class Config:
    def __init__(self, path: Optional[Path] = None):
        self.path = path or DEFAULT_CONFIG_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            return json.loads(self.path.read_text())
        return {"orgs": {}, "snapshots": {}}

    def _save(self):
        self.path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False))

    @property
    def orgs(self) -> list[str]:
        """List all monitored org slugs."""
        return sorted(self._data.get("orgs", {}).keys())

    def add_org(self, slug: str, name: str = "") -> bool:
        """Add an org to monitor. Returns True if newly added."""
        slug = slug.strip().lower()
        orgs = self._data.setdefault("orgs", {})
        if slug in orgs:
            return False
        orgs[slug] = {
            "name": name or slug,
            "added_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save()
        return True

    def remove_org(self, slug: str) -> bool:
        """Remove an org. Returns True if removed."""
        slug = slug.strip().lower()
        orgs = self._data.get("orgs", {})
        if slug not in orgs:
            return False
        del orgs[slug]
        self._data.get("snapshots", {}).pop(slug, None)
        self._save()
        return True

    def get_snapshot(self, org: str) -> set[str]:
        """Get the set of known model IDs for an org."""
        return set(self._data.get("snapshots", {}).get(org, []))

    def update_snapshot(self, org: str, model_ids: list[str]):
        """Update the snapshot of known models for an org."""
        snapshots = self._data.setdefault("snapshots", {})
        snapshots[org] = sorted(model_ids)
        self._save()

    def org_info(self, slug: str) -> dict | None:
        return self._data.get("orgs", {}).get(slug)

    @property
    def last_scan(self) -> str | None:
        return self._data.get("last_scan")

    @last_scan.setter
    def last_scan(self, value: str):
        self._data["last_scan"] = value
        self._save()
