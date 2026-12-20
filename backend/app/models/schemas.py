from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


# ---------- Shared / Dashboard ----------
class ActivityItem(BaseModel):
    id: str
    module: Literal["privacy", "interpretation", "integration", "reports"]
    action: str
    detail: str
    timestamp: str
    duration_ms: float = 0.0


class DashboardStats(BaseModel):
    total_datasets_processed: int
    total_records_analysed: int
    privacy_risk_reduction_pct: float
    medical_entities_extracted: int
    images_processed: int
    duplicate_images_detected: int
    ai_readiness_score: float
    recent_activities: List[ActivityItem]
    disclaimer: str


# ---------- Module 1: Privacy & Anonymisation ----------
ColumnRole = Literal["direct_identifier", "quasi_identifier", "sensitive", "other"]


class ColumnClassificationItem(BaseModel):
    column: str
    role: ColumnRole
    confidence: float
    reason: str


class DatasetUploadResponse(BaseModel):
    dataset_id: str
    filename: str
    format: str
    row_count: int
    columns: List[str]
    preview: List[Dict[str, Any]]
    classifications: List[ColumnClassificationItem]
    is_synthetic_sample: bool = False


class ColumnRoleUpdateRequest(BaseModel):
    dataset_id: str
    classifications: Dict[str, ColumnRole]


class PrivacyRiskRequest(BaseModel):
    dataset_id: str
    selected_columns: Optional[List[str]] = None
    classifications: Optional[Dict[str, ColumnRole]] = None


class GroupSizeBucket(BaseModel):
    bucket: str
    count: int


class PrivacyRiskResponse(BaseModel):
    dataset_id: str
    record_count: int
    quasi_identifiers: List[str]
    unique_qid_combinations: int
    unique_records_count: int
    unique_records_pct: float
    min_group_size: int
    max_group_size: int
    avg_group_size: float
    reidentification_risk_level: Literal["Low", "Medium", "High", "Critical"]
    reidentification_risk_score: float
    group_size_distribution: List[GroupSizeBucket]


class AnonymiseRequest(BaseModel):
    dataset_id: str
    k_value: int = Field(default=3, ge=2, le=50)
    l_value: int = Field(default=2, ge=1, le=20)
    t_threshold: float = Field(default=0.35, ge=0.05, le=1.0)
    age_bin_size: int = Field(default=10, ge=5, le=25)
    zip_prefix_length: int = Field(default=3, ge=1, le=5)
    suppress_outliers: bool = True
    selected_columns: Optional[List[str]] = None
    classifications: Optional[Dict[str, ColumnRole]] = None


class DistributionItem(BaseModel):
    label: str
    original: float
    anonymised: float


class PrivacyVerificationResult(BaseModel):
    k_requested: int
    k_satisfied: bool
    actual_min_k: int
    l_requested: int
    l_satisfied: Optional[bool] = None
    actual_min_l: Optional[int] = None
    t_threshold: float
    t_satisfied: Optional[bool] = None
    actual_max_t: Optional[float] = None
    sensitive_column_checked: Optional[str] = None
    notes: List[str]


class UtilityComparison(BaseModel):
    records_retained: int
    records_suppressed: int
    retention_pct: float
    missing_values_original: int
    missing_values_anonymised: int
    age_distribution: List[DistributionItem]
    diagnosis_distribution: List[DistributionItem]
    mean_numeric_shift: Dict[str, float]


class AnonymiseResponse(BaseModel):
    dataset_id: str
    original_risk: PrivacyRiskResponse
    anonymised_risk: PrivacyRiskResponse
    verification: PrivacyVerificationResult
    utility: UtilityComparison
    preview_anonymised: List[Dict[str, Any]]
    removed_columns: List[str]
    generalised_columns: List[str]
    compliance_note: str
    processing_duration_ms: float


# ---------- Module 2: Clinical Interpretation ----------
class ClinicalTextRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=25000)


class ExtractedEntity(BaseModel):
    text: str
    category: Literal["disease", "symptom", "medicine", "procedure", "body_part", "age", "gender"]
    assertion: Literal["Present", "Absent", "Possible"]
    severity: Optional[Literal["Mild", "Moderate", "Severe", "Acute", "Chronic"]] = None
    evidence_span: str
    start: int
    end: int


class StructuredMedicalForm(BaseModel):
    patient_age: str
    age_evidence: str
    gender: str
    gender_evidence: str
    main_diagnosis: str
    diagnosis_evidence: str
    symptoms: List[str]
    symptoms_evidence: str
    treatments: List[str]
    treatments_evidence: str
    outcome: str
    outcome_evidence: str


class ConfirmedDiagnosisItem(BaseModel):
    condition: str
    evidence: str
    status: str = "Confirmed / Explicitly Stated"


class PossibleExplanationItem(BaseModel):
    explanation: str
    source: str
    rationale: str
    supporting_evidence: List[str]
    missing_information: List[str]


class ClinicalExplanations(BaseModel):
    confirmed_diagnoses: List[ConfirmedDiagnosisItem]
    possible_explanations: List[PossibleExplanationItem]
    missing_information: List[str]
    note: str


class ClinicalAnalysisResponse(BaseModel):
    analysis_id: str
    entities: List[ExtractedEntity]
    summary_counts: Dict[str, int]
    assertion_counts: Dict[str, int]
    severity_terms: List[str]
    structured_form: StructuredMedicalForm
    explanations: ClinicalExplanations
    processing_method: str
    disclaimer: str
    processing_duration_ms: float


class SimilarCaseQuery(BaseModel):
    query: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class SimilarCaseResult(BaseModel):
    case_id: str
    title: str
    text: str
    similarity_score: float
    matched_terms: List[str]
    is_synthetic: bool


class SimilarCaseResponse(BaseModel):
    method: str
    results: List[SimilarCaseResult]


class ImageAnalysisResponse(BaseModel):
    image_id: str
    filename: str
    image_type: str
    predicted_category: str
    generated_caption: str
    confidence: Optional[float] = None
    width: int
    height: int
    color_mode: str
    features: Dict[str, Any]
    processing_method: str
    non_diagnostic_notice: str
    processing_duration_ms: float


class ImageTextMatchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)


class ImageTextMatchItem(BaseModel):
    image_id: str
    filename: str
    label: str
    caption: str
    similarity_score: float
    matched_keywords: List[str]
    preview_url: str


class ImageTextMatchResponse(BaseModel):
    query: str
    results: List[ImageTextMatchItem]
    non_diagnostic_notice: str


# ---------- Module 3: Medical Data Integration & AI/ML Readiness ----------
class ImageManifestItem(BaseModel):
    image_id: str
    filename: str
    storage_ref: str
    label: str
    snomed_code: str = ""
    icd_o_code: str = ""
    width: int
    height: int
    format: str
    color_mode: str
    file_size_bytes: int
    is_corrupted: bool
    error: Optional[str] = None
    sha256: Optional[str] = None
    phash: Optional[str] = None
    duplicate_group_id: Optional[str] = None
    standardised: bool = False
    standardised_size: Optional[str] = None
    preview_url: str = ""


class StandardiseRequest(BaseModel):
    target_width: int = Field(default=224, ge=32, le=1024)
    target_height: int = Field(default=224, ge=32, le=1024)
    target_format: Literal["PNG", "JPEG"] = "PNG"
    convert_to_rgb: bool = True


class LabelMappingItem(BaseModel):
    original_label: str
    new_label: str
    snomed_code: str = ""
    icd_o_code: str = ""


class LabelUpdateRequest(BaseModel):
    mappings: List[LabelMappingItem]


class SplitRequest(BaseModel):
    train_ratio: float = Field(default=0.70, ge=0.1, le=0.9)
    val_ratio: float = Field(default=0.15, ge=0.05, le=0.5)
    test_ratio: float = Field(default=0.15, ge=0.05, le=0.5)
    seed: int = 42


class SplitSummary(BaseModel):
    train_count: int
    val_count: int
    test_count: int
    total_valid: int
    duplicate_groups_count: int
    leakage_detected: bool
    leakage_details: str
    split_assignments: Dict[str, List[str]]


class ChecklistItem(BaseModel):
    name: str
    passed: bool
    detail: str


class AIReadinessReport(BaseModel):
    total_images: int
    valid_images: int
    corrupted_images: int
    valid_image_pct: float
    exact_duplicates: int
    near_duplicates: int
    total_duplicate_images: int
    missing_labels_count: int
    class_distribution: Dict[str, int]
    class_imbalance_ratio: Optional[float]
    standardisation_complete: bool
    standardised_count: int
    label_mapping_complete: bool
    leakage_verified: bool
    readiness_score: float
    checklist: List[ChecklistItem]
    split_summary: Optional[SplitSummary] = None
    disclaimer: str
