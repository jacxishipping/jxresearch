"""License classification enforcing strict training-eligibility rules."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from research_engine.core.config import load_yaml_config


class LicenseCategory(StrEnum):
    TRAINING_ELIGIBLE = "training_eligible"
    RETRIEVAL_ONLY = "retrieval_only"
    RESTRICTED = "restricted"
    UNKNOWN_LICENSE = "unknown_license"


@dataclass(frozen=True)
class LicenseAssessment:
    spdx_id: str
    category: LicenseCategory
    requires_human_override_for_training: bool
    reason: str


DEFAULT_ELIGIBLE = {
    "MIT",
    "APACHE-2.0",
    "BSD-2-CLAUSE",
    "BSD-3-CLAUSE",
    "ISC",
    "CC0-1.0",
    "CC-BY-4.0",
    "UNLICENSE",
    "0BSD",
    "PYTHON-2.0",
    "ZLIB",
}

DEFAULT_RETRIEVAL_ONLY = {
    "CC-BY-SA-4.0",
    "CC-BY-SA-3.0",
    "GPL-2.0",
    "GPL-3.0",
    "LGPL-3.0",
    "MPL-2.0",
    "EPL-2.0",
}

DEFAULT_RESTRICTED = {
    "AGPL-3.0",
    "CC-BY-NC-4.0",
    "CC-BY-NC-SA-4.0",
    "PROPRIETARY",
    "ALL RIGHTS RESERVED",
}


class LicenseClassifier:
    """Classifies source/document licenses into training vs retrieval eligibility."""

    def __init__(self) -> None:
        cfg = load_yaml_config("license_policy.yaml").get("license_policy", {})
        self.eligible = {x.upper() for x in cfg.get("training_eligible_allowlist", DEFAULT_ELIGIBLE)}
        self.retrieval_only = {x.upper() for x in cfg.get("retrieval_only_licenses", DEFAULT_RETRIEVAL_ONLY)}
        self.restricted = {x.upper() for x in cfg.get("restricted_licenses", DEFAULT_RESTRICTED)}

    def classify(self, license_str: str | None) -> LicenseAssessment:
        """Determine dataset eligibility from an SPDX identifier or license string."""
        if not license_str or not license_str.strip():
            return LicenseAssessment(
                spdx_id="UNKNOWN",
                category=LicenseCategory.UNKNOWN_LICENSE,
                requires_human_override_for_training=True,
                reason="Missing license metadata; blocked from training export until verified.",
            )

        normalized = license_str.strip().upper()
        if normalized in self.eligible:
            return LicenseAssessment(
                spdx_id=license_str.strip(),
                category=LicenseCategory.TRAINING_ELIGIBLE,
                requires_human_override_for_training=False,
                reason="Permissive license on training-eligible allowlist.",
            )
        if normalized in self.retrieval_only:
            return LicenseAssessment(
                spdx_id=license_str.strip(),
                category=LicenseCategory.RETRIEVAL_ONLY,
                requires_human_override_for_training=True,
                reason="Copyleft/share-alike license restricted to retrieval corpus unless approved.",
            )
        if normalized in self.restricted:
            return LicenseAssessment(
                spdx_id=license_str.strip(),
                category=LicenseCategory.RESTRICTED,
                requires_human_override_for_training=True,
                reason="Restricted or non-commercial license prohibited from training without override.",
            )

        return LicenseAssessment(
            spdx_id=license_str.strip(),
            category=LicenseCategory.UNKNOWN_LICENSE,
            requires_human_override_for_training=True,
            reason=f"Unrecognized license '{license_str.strip()}' defaults to unknown_license.",
        )
