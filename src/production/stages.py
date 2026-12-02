"""
PETITION-automation — Production Stages and Checkpointing
Defines independent lifecycle stages and per-document checkpoint recovery.
"""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class DocumentStage(str, Enum):
    STAGE_1_INPUT_VERIFIED = "1_INPUT_VERIFIED"
    STAGE_2_EXTRACTION_COMPLETED = "2_EXTRACTION_COMPLETED"
    STAGE_3_VALIDATION_COMPLETED = "3_VALIDATION_COMPLETED"
    STAGE_4_HUMAN_REVIEW_REQUIRED = "4_HUMAN_REVIEW_REQUIRED"
    STAGE_5_LETTER_GENERATED = "5_LETTER_GENERATED"
    STAGE_6_RENDERING_VERIFIED = "6_RENDERING_VERIFIED"
    STAGE_7_FINAL_ACCEPTED = "7_FINAL_ACCEPTED"
    STAGE_7_FINAL_REJECTED = "7_FINAL_REJECTED"


@dataclass
class StageRecord:
    stage: str
    timestamp: str
    status: str  # "SUCCESS", "FAILED", "PENDING_REVIEW"
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DocumentCheckpoint:
    doc_id: str
    source_file: str
    sha256: str
    current_stage: str
    completed_stages: List[Dict[str, Any]] = field(default_factory=list)
    extraction_json_path: Optional[str] = None
    generated_docx_path: Optional[str] = None
    generated_pdf_path: Optional[str] = None
    rendered_image_path: Optional[str] = None
    review_decisions: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def record_stage(self, stage: DocumentStage, status: str, details: Optional[Dict[str, Any]] = None):
        self.current_stage = stage.value
        rec = {
            "stage": stage.value,
            "timestamp": datetime.now().isoformat(),
            "status": status,
            "details": details or {}
        }
        self.completed_stages.append(rec)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentCheckpoint":
        return cls(**data)


class CheckpointManager:
    """
    Manages atomic writing and loading of run checkpoints.
    """

    def __init__(self, checkpoint_file: Path):
        self.checkpoint_file = Path(checkpoint_file)
        self.checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
        self.checkpoints: Dict[str, DocumentCheckpoint] = self._load()

    def _load(self) -> Dict[str, DocumentCheckpoint]:
        if self.checkpoint_file.exists():
            try:
                with open(self.checkpoint_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return {k: DocumentCheckpoint.from_dict(v) for k, v in data.items()}
            except Exception:
                return {}
        return {}

    def save_checkpoint(self, checkpoint: DocumentCheckpoint) -> None:
        self.checkpoints[checkpoint.doc_id] = checkpoint
        data = {k: v.to_dict() for k, v in self.checkpoints.items()}
        with open(self.checkpoint_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_checkpoint(self, doc_id: str) -> Optional[DocumentCheckpoint]:
        return self.checkpoints.get(doc_id)
