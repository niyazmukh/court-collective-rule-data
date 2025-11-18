import json
import os
from datetime import date
from typing import Any, Dict, Optional

from logger import logger


class PipelineStateManager:
    """Persist lightweight iteration metadata so the scraper can resume safely."""

    def __init__(self, state_path: Optional[str] = None):
        if state_path and os.path.isabs(state_path):
            self.state_path = state_path
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            filename = state_path or "pipeline_state.json"
            self.state_path = os.path.join(base_dir, filename)

    def load_state(self) -> Optional[Dict[str, Any]]:
        """Return the currently recorded iteration state, if any."""
        try:
            if not os.path.exists(self.state_path):
                return None
            with open(self.state_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if not data or not data.get("in_progress"):
                return None
            return data
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to load pipeline state: %s", exc)
            return None

    def start_iteration(
        self,
        iteration: int,
        start_offset: Optional[int],
        end_offset: Optional[int],
        days_back: Optional[int],
        run_date: Optional[str] = None,
    ) -> None:
        """Record the beginning of an iteration so crashes can resume."""
        payload: Dict[str, Any] = {
            "iteration": iteration,
            "start_offset": start_offset,
            "end_offset": end_offset,
            "days_back": days_back,
            "in_progress": True,
            # Anchor this iteration to a specific run date and window size
            "run_date": run_date or date.today().isoformat(),
            "window_size": days_back,
        }
        self._write_state(payload)

    def complete_iteration(self) -> None:
        """Clear the checkpoint once an iteration finishes."""
        self.clear_state()

    def clear_state(self) -> None:
        """Remove the persisted state file, ignoring missing files."""
        try:
            if os.path.exists(self.state_path):
                os.remove(self.state_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to clear pipeline state: %s", exc)

    def _write_state(self, payload: Dict[str, Any]) -> None:
        try:
            with open(self.state_path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to persist pipeline state: %s", exc)
