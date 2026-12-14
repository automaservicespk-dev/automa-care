from dataclasses import dataclass


@dataclass(frozen=True)
class ClinicalState:
    recommendations_enabled: bool = False
    medication_actions_enabled: bool = False
    real_patient_monitoring_enabled: bool = False


def clinical_state() -> ClinicalState:
    # Keep all clinical actions hard-disabled in this development foundation.
    return ClinicalState()
