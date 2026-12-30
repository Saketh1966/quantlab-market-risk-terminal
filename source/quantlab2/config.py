"""Configuration loader for QuantLab v2."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel


class DatasetConfig(BaseModel):
    name: str
    url: str
    license: str


class BacktestConfig(BaseModel):
    start_date: str = "2005-01-01"
    end_date: str = "2026-12-31"
    val_split_end: str = "2016-12-31"
    lookback_days: int = 252
    rebalance_freq_days: int = 21
    transaction_cost_bps: float = 10.0
    max_weight_cap: float = 0.30
    var_confidence: float = 0.95


class QuantLab2Config(BaseModel):
    seed: int = 42
    dataset: DatasetConfig
    backtest: BacktestConfig


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_config(config_path: str | Path | None = None) -> QuantLab2Config:
    root = get_project_root()
    path = Path(config_path or os.getenv("QUANTLAB2_CONFIG_PATH") or (root / "config" / "default.yaml"))
    if not path.is_absolute():
        path = root / path
    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return QuantLab2Config.model_validate(raw)
