"""Client-facing DOCX and PDF sales proposal generator package."""

from app.tools.document_generator.calculators import (
    calculate_pricing,
    calculate_roi,
    calculate_valid_until,
    format_currency,
    format_indian_number,
)
from app.tools.document_generator.generator import (
    ProposalDocumentGenerator,
    find_proposal_document_paths,
    next_version_for_proposal,
)
from app.tools.document_generator.qa import DocumentQAFailedError, run_qa_checks
from app.tools.document_generator.schemas import (
    CaseStudyInput,
    ClientInfo,
    DocumentGenerationResult,
    DocumentROIInputs,
    DocumentROISummary,
    DocumentValidationError,
    PricingBreakdown,
    PricingInput,
    PricingLineItem,
    ProposalInput,
    QAReport,
    RequirementItem,
    SelectedSolution,
    SolutionModule,
    proposal_input_from_stored_proposal,
    validate_proposal_input,
)

__all__ = [
    "CaseStudyInput",
    "ClientInfo",
    "DocumentGenerationResult",
    "DocumentQAFailedError",
    "DocumentROIInputs",
    "DocumentROISummary",
    "DocumentValidationError",
    "PricingBreakdown",
    "PricingInput",
    "PricingLineItem",
    "ProposalDocumentGenerator",
    "ProposalInput",
    "QAReport",
    "RequirementItem",
    "SelectedSolution",
    "SolutionModule",
    "calculate_pricing",
    "calculate_roi",
    "calculate_valid_until",
    "find_proposal_document_paths",
    "format_currency",
    "format_indian_number",
    "next_version_for_proposal",
    "proposal_input_from_stored_proposal",
    "run_qa_checks",
    "validate_proposal_input",
]
