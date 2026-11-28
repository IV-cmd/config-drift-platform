from pathlib import Path
from typing import Literal

from pydantic import NonNegativeInt, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./control-plane.db"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    kubeconfig: str | None = None
    ansible_playbook: Path | None = None
    ansible_remediation_enabled: bool = False
    ansible_inventory: Path | None = None
    desired_state_manifest: Path | None = None
    evidence_kubeconfig: str | None = None
    trivy_critical_limit: NonNegativeInt = 0
    retention_endpoint: str | None = None
    retention_access_key: str | None = None
    retention_secret_key: SecretStr | None = None
    retention_min_age_days: NonNegativeInt = 30
