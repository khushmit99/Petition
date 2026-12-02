"""
PETITION-automation — File Hash Registry
Tracks SHA-256 hashes of input PDFs across runs to detect duplicates,
prevent accidental reprocessing, and preserve complete provenance.
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)


class HashRegistry:
    """
    Manages persistent record of processed PDF hashes.
    """

    def __init__(self, registry_file: Path):
        self.registry_file = Path(registry_file)
        self.registry_file.parent.mkdir(parents=True, exist_ok=True)
        self._registry: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if self.registry_file.exists():
            try:
                with open(self.registry_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Error loading hash registry {self.registry_file}: {e}")
                return {}
        return {}

    def _save(self) -> None:
        try:
            with open(self.registry_file, "w", encoding="utf-8") as f:
                json.dump(self._registry, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error saving hash registry {self.registry_file}: {e}")

    @staticmethod
    def calculate_sha256(file_path: Path) -> str:
        """Calculates SHA-256 hash without modifying or moving file."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest().upper()

    def check_duplicate(self, file_hash: str) -> Optional[Dict[str, Any]]:
        """Returns previous record if file has been processed, else None."""
        return self._registry.get(file_hash)

    def register_file(
        self,
        file_path: Path,
        file_hash: str,
        run_id: str,
        doc_id: str,
        status: str
    ) -> None:
        """Records file in registry."""
        self._registry[file_hash] = {
            "sha256": file_hash,
            "filename": Path(file_path).name,
            "last_run_id": run_id,
            "doc_id": doc_id,
            "status": status,
            "timestamp": datetime.now().isoformat()
        }
        self._save()
