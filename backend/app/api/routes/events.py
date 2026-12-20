import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_customer
from app.db.session import get_db
from app.models.user import User
from app.schemas.event import (
    EventCreateRequest,
    EventOut,
    EventRequirementOut,
    EventRequirementsUpdateRequest,
    EventUpdateRequest,
)
from app.schemas.optimization import OptimizationRunOut, OptimizationRunRequest
from app.services import event_service, ga_optimizer

router = APIRouter()


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> EventOut:
    """Create a new event with required vendor categories for the authenticated customer."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    return event_service.create_event(db, profile, payload)


@router.get("", response_model=list[EventOut])
def list_events(
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[EventOut]:
    """List all events belonging to the authenticated customer."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    return event_service.list_customer_events(db, profile)


@router.get("/{event_id}", response_model=EventOut)
def get_event_detail(
    event_id: uuid.UUID,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> EventOut:
    """Retrieve a single event owned by the authenticated customer."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    return event_service.get_event_detail(db, profile, event_id)


@router.patch("/{event_id}", response_model=EventOut)
@router.put("/{event_id}", response_model=EventOut)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> EventOut:
    """Update event details and optionally replace required vendor categories."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    return event_service.update_event(db, profile, event_id, payload)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: uuid.UUID,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an event owned by the authenticated customer."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    event_service.delete_event(db, profile, event_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{event_id}/requirements", response_model=list[EventRequirementOut])
def get_event_requirements(
    event_id: uuid.UUID,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[EventRequirementOut]:
    """List required vendor categories for an owned event."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    return event_service.get_event_detail(db, profile, event_id).requirements


@router.put("/{event_id}/requirements", response_model=list[EventRequirementOut])
def update_event_requirements(
    event_id: uuid.UUID,
    payload: EventRequirementsUpdateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[EventRequirementOut]:
    """Replace required vendor categories for an owned event."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    return event_service.update_event_requirements(
        db, profile, event_id, payload.required_categories
    )


# --- Part 9: Genetic Algorithm Bundle Optimization ---


@router.post(
    "/{event_id}/optimize",
    response_model=OptimizationRunOut,
    status_code=status.HTTP_200_OK,
)
def optimize_event_bundles(
    event_id: uuid.UUID,
    payload: OptimizationRunRequest | None = None,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> OptimizationRunOut:
    """Run the TAG-VB Genetic Algorithm to generate ranked feasible vendor bundles for an event."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    event = event_service.get_owned_event_or_404(db, profile, event_id)
    if not event.requirements:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Event must have at least one required vendor category before optimization.",
        )
    return ga_optimizer.execute_and_persist_optimization(db, event, payload)


@router.get("/{event_id}/optimization-runs", response_model=list[OptimizationRunOut])
def list_optimization_runs(
    event_id: uuid.UUID,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[OptimizationRunOut]:
    """Retrieve historical GA optimization runs and bundles for an owned event."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    event = event_service.get_owned_event_or_404(db, profile, event_id)
    return ga_optimizer.list_event_optimization_runs(db, event.id)


@router.get("/{event_id}/optimization-runs/{run_id}", response_model=OptimizationRunOut)
def get_optimization_run_detail(
    event_id: uuid.UUID,
    run_id: uuid.UUID,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> OptimizationRunOut:
    """Retrieve a specific persisted optimization run for an owned event."""
    profile = event_service.get_customer_profile_or_404(db, current_user)
    event = event_service.get_owned_event_or_404(db, profile, event_id)
    runs = ga_optimizer.list_event_optimization_runs(db, event.id)
    for run in runs:
        if run.id == run_id:
            return run
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Optimization run not found for this event.",
    )
