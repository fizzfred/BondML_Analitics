"""Compatibility imports for the former flat forest export module."""
from services.json_files import as_safe_json, write_json
from services.training.domain.forest import encode_single, predict_json
from services.training.infrastructure.forest_export import export_forest
