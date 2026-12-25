"""TAG-VB Genetic Algorithm Vendor-Bundle Optimizer (Part 9).

Implements the constrained multi-objective bundle fitness function from the TAG-VB paper:
    F(B) = w_T * T(B) + w_Q * Q(B) + w_C * C(B) - w_P * P(B) - w_R * R(B)

Where all 5 components are normalized to [0, 1] and weights sum to 1.0:
  - T(B): Average bundle trust score (vendors below min_trust_threshold=0.60 excluded pre-GA).
  - Q(B): Average vendor service_quality score from Trust Engine.
  - C(B): Bundle pairwise compatibility score from Compatibility Engine.
  - P(B): Normalized total cost = total_cost / event_budget (<= 1.0 for feasible bundles).
  - R(B): Operational risk score = 1 - min(trust, reliability, data_completeness_weighted).

Hard constraints enforced strictly (invalid bundles are NEVER returned as valid recommendations):
  - Every required category is covered by exactly one candidate gene.
  - Vendors are approved, active, accepting bookings, and meet min_trust_threshold (default 0.60).
  - Vendor is available on event_date (no unavailable/booked slot overlap).
  - Offering capacity supports guest_count when capacity bounds are specified.
  - Total bundle cost <= event total_budget.
  - Duplicate vendor selection prevented across categories when distinct vendors exist.
"""

import hashlib
import json
import logging
import math
import random
import time as perf_time
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import Settings, get_settings
from app.models.enums import (
    AccountStatus,
    AvailabilityStatus,
    EventStatus,
    OptimizationStatus,
    PricingUnit,
    VendorVerificationStatus,
)
from app.models.event import Event, EventRequirement
from app.models.optimization import (
    OptimizationBundle,
    OptimizationBundleItem,
    OptimizationRun,
)
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.optimization import (
    OptimizationBundleItemOut,
    OptimizationBundleOut,
    OptimizationRunOut,
    OptimizationRunRequest,
)
from app.services import blockchain_service
from app.services.compatibility_engine import build_compatibility_matrix
from app.services.ledger_db import LedgerError, LedgerNotConfiguredError, get_ledger_db
from app.services.trust_engine import calculate_and_persist_vendor_trust

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FitnessWeights:
    trust: float
    quality: float
    compatibility: float
    cost: float
    risk: float

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "FitnessWeights":
        s = settings or get_settings()
        weights = cls(
            trust=s.GA_W_TRUST,
            quality=s.GA_W_QUALITY,
            compatibility=s.GA_W_COMPATIBILITY,
            cost=s.GA_W_COST,
            risk=s.GA_W_RISK,
        )
        weights.validate()
        return weights

    def validate(self) -> None:
        total = self.trust + self.quality + self.compatibility + self.cost + self.risk
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"GA fitness weights must sum to 1.0 (got {total:.6f}).")

    def as_dict(self) -> dict[str, float]:
        return {
            "wT_trust": self.trust,
            "wQ_quality": self.quality,
            "wC_compatibility": self.compatibility,
            "wP_cost": self.cost,
            "wR_risk": self.risk,
        }


@dataclass(frozen=True)
class CandidateOffering:
    """Single gene option: a verified vendor offering covering one required category."""

    vendor_id: uuid.UUID
    vendor: VendorProfile
    category_id: uuid.UUID
    category_name: str
    offering_type: str  # "service" | "package"
    offering_id: uuid.UUID
    offering_title: str
    unit_price: Decimal
    pricing_unit: str
    estimated_price: Decimal
    trust_score: float
    quality_score: float
    reliability_score: float
    data_completeness: float
    duration_hours: float | None = None


@dataclass
class EvaluatedChromosome:
    genes: tuple[CandidateOffering, ...]
    is_valid: bool
    fitness: float
    trust_score: float
    quality_score: float
    compatibility_score: float
    normalized_cost: float
    operational_risk: float
    total_cost: Decimal
    remaining_budget: Decimal
    constraint_results: dict[str, Any]
    score_explanation: dict[str, Any]


def _estimate_offering_price(
    unit_price: Decimal, pricing_unit: str, guest_count: int, duration_hours: Decimal | None
) -> Decimal:
    if pricing_unit == PricingUnit.PER_GUEST.value:
        return (unit_price * Decimal(guest_count)).quantize(Decimal("0.01"))
    if pricing_unit == PricingUnit.PER_HOUR.value:
        hours = duration_hours if duration_hours and duration_hours > 0 else Decimal("4")
        return (unit_price * hours).quantize(Decimal("0.01"))
    return unit_price.quantize(Decimal("0.01"))


def _is_vendor_available_on_event(vendor: VendorProfile, event: Event) -> tuple[bool, str]:
    day_slots = [s for s in (vendor.availability_slots or []) if s.available_date == event.event_date]
    if not day_slots:
        # No published block means no known conflict; risk penalty reflects unconfirmed availability
        return True, "unconfirmed_no_block"

    for slot in day_slots:
        overlaps = True
        if event.start_time and event.end_time:
            overlaps = event.start_time < slot.end_time and event.end_time > slot.start_time
        if not overlaps:
            continue
        if slot.status in (AvailabilityStatus.UNAVAILABLE, AvailabilityStatus.BOOKED):
            return False, f"conflict_{slot.status.value}"
        if slot.status == AvailabilityStatus.AVAILABLE:
            return True, "confirmed_available"

    return True, "unconfirmed_partial_window"


def _capacity_supports_guests(
    min_cap: int | None, max_cap: int | None, guest_count: int
) -> bool:
    if min_cap is not None and guest_count < min_cap:
        return False
    if max_cap is not None and guest_count > max_cap:
        return False
    return True


def _build_candidates_by_category(
    db: Session,
    event: Event,
    min_trust_threshold: float,
    *,
    use_cached_trust: bool = True,
) -> tuple[dict[uuid.UUID, list[CandidateOffering]], int, int, list[str]]:
    """Load eligible vendors, apply trust threshold & hard filters, and group by category."""
    diagnostics: list[str] = []
    req_cat_ids = [req.category_id for req in event.requirements]
    req_cat_set = set(req_cat_ids)
    req_cat_names = {
        req.category_id: (req.category.name if req.category else str(req.category_id))
        for req in event.requirements
    }

    vendors = (
        db.execute(
            select(VendorProfile)
            .join(User, User.id == VendorProfile.user_id)
            .options(
                joinedload(VendorProfile.user),
                joinedload(VendorProfile.category),
                selectinload(VendorProfile.services).joinedload(VendorService.category),
                selectinload(VendorProfile.packages).joinedload(VendorPackage.category),
                selectinload(VendorProfile.verification_documents),
                selectinload(VendorProfile.portfolio_images),
                selectinload(VendorProfile.availability_slots),
                joinedload(VendorProfile.trust_metric),
            )
            .where(
                VendorProfile.verification_status == VendorVerificationStatus.APPROVED,
                User.account_status == AccountStatus.ACTIVE,
                VendorProfile.is_accepting_bookings.is_(True),
            )
        )
        .scalars()
        .unique()
        .all()
    )

    eligible_vendor_ids: set[uuid.UUID] = set()
    filtered_out_trust = 0
    candidates_by_cat: dict[uuid.UUID, list[CandidateOffering]] = {cid: [] for cid in req_cat_ids}

    for vendor in vendors:
        # Skip vendors with no active offerings in any requested category when pre-filtering
        if use_cached_trust:
            has_relevant_offering = any(
                (s.is_active and s.category_id in req_cat_set) for s in vendor.services
            ) or any(
                (p.is_active and p.category_id in req_cat_set) for p in vendor.packages
            )
            if not has_relevant_offering:
                continue

        # Reuse persisted trust_metric when available instead of re-querying DB per vendor
        existing_tm = vendor.trust_metric if use_cached_trust else None
        if existing_tm is not None:
            t_score = float(existing_tm.composite_trust_score)
            q_score = float(existing_tm.service_quality_score)
            r_score = float(existing_tm.reliability_score)
            comp_ratio = float(existing_tm.data_completeness_ratio)
        else:
            trust_out = calculate_and_persist_vendor_trust(
                db, vendor.id, min_threshold=min_trust_threshold
            )
            t_score = float(trust_out.composite_trust_score)
            q_score = float(trust_out.service_quality_score)
            r_score = float(trust_out.reliability_score)
            comp_ratio = float(trust_out.data_completeness_ratio)

        if t_score < min_trust_threshold:
            filtered_out_trust += 1
            continue

        is_avail, _ = _is_vendor_available_on_event(vendor, event)
        if not is_avail:
            continue

        for svc in vendor.services:
            if not svc.is_active or svc.category_id not in candidates_by_cat:
                continue
            if not _capacity_supports_guests(svc.min_capacity, svc.max_capacity, event.guest_count):
                continue
            est_price = _estimate_offering_price(
                svc.price, svc.pricing_unit.value, event.guest_count, svc.duration_hours
            )
            candidates_by_cat[svc.category_id].append(
                CandidateOffering(
                    vendor_id=vendor.id,
                    vendor=vendor,
                    category_id=svc.category_id,
                    category_name=req_cat_names[svc.category_id],
                    offering_type="service",
                    offering_id=svc.id,
                    offering_title=svc.title,
                    unit_price=svc.price,
                    pricing_unit=svc.pricing_unit.value,
                    estimated_price=est_price,
                    trust_score=t_score,
                    quality_score=q_score,
                    reliability_score=r_score,
                    data_completeness=comp_ratio,
                    duration_hours=float(svc.duration_hours) if svc.duration_hours else None,
                )
            )
            eligible_vendor_ids.add(vendor.id)

        for pkg in vendor.packages:
            if not pkg.is_active or pkg.category_id not in candidates_by_cat:
                continue
            if not _capacity_supports_guests(pkg.min_guests, pkg.max_guests, event.guest_count):
                continue
            est_price = pkg.price.quantize(Decimal("0.01"))
            candidates_by_cat[pkg.category_id].append(
                CandidateOffering(
                    vendor_id=vendor.id,
                    vendor=vendor,
                    category_id=pkg.category_id,
                    category_name=req_cat_names[pkg.category_id],
                    offering_type="package",
                    offering_id=pkg.id,
                    offering_title=pkg.title,
                    unit_price=pkg.price,
                    pricing_unit=PricingUnit.PER_EVENT.value,
                    estimated_price=est_price,
                    trust_score=t_score,
                    quality_score=q_score,
                    reliability_score=r_score,
                    data_completeness=comp_ratio,
                    duration_hours=float(pkg.duration_hours) if pkg.duration_hours else None,
                )
            )
            eligible_vendor_ids.add(vendor.id)

    missing_cats = [req_cat_names[cid] for cid, opts in candidates_by_cat.items() if not opts]
    if missing_cats:
        diagnostics.append(
            f"No eligible verified vendors (trust >= {min_trust_threshold:.2f}, available, sufficient capacity) "
            f"found for category/categories: {', '.join(missing_cats)}."
        )

    return candidates_by_cat, len(eligible_vendor_ids), filtered_out_trust, diagnostics


def evaluate_chromosome(
    genes: tuple[CandidateOffering, ...],
    event: Event,
    required_category_ids: list[uuid.UUID],
    compat_matrix: dict[tuple[uuid.UUID, uuid.UUID], Any],
    weights: FitnessWeights,
    min_trust_threshold: float,
) -> EvaluatedChromosome:
    """Evaluate a candidate bundle chromosome against hard constraints and TAG-VB fitness F(B)."""
    total_cost = sum((g.estimated_price for g in genes), Decimal("0.00"))
    budget = event.total_budget
    remaining_budget = budget - total_cost

    covered_cats = {g.category_id for g in genes}
    all_categories_covered = covered_cats == set(required_category_ids) and len(genes) == len(
        required_category_ids
    )
    budget_ok = total_cost <= budget
    trust_ok = all(g.trust_score >= min_trust_threshold for g in genes)
    unique_vendors = len({g.vendor_id for g in genes}) == len(genes)

    # Pairwise compatibility across bundle
    if len(genes) == 1:
        compat_score = 0.85
        blocking_conflicts: list[str] = []
    else:
        pair_scores: list[float] = []
        blocking_conflicts = []
        for i in range(len(genes)):
            for j in range(i + 1, len(genes)):
                pair = compat_matrix.get((genes[i].vendor_id, genes[j].vendor_id))
                if pair is None:
                    pair_scores.append(0.50)
                else:
                    pair_scores.append(float(pair.overall_compatibility_score))
                    if not pair.is_compatible and genes[i].vendor_id != genes[j].vendor_id:
                        blocking_conflicts.extend(pair.conflict_flags)
        compat_score = sum(pair_scores) / len(pair_scores) if pair_scores else 0.0

    # Average Trust T(B) and Quality Q(B)
    avg_trust = sum(g.trust_score for g in genes) / len(genes) if genes else 0.0
    avg_quality = sum(g.quality_score for g in genes) / len(genes) if genes else 0.0
    avg_reliability = sum(g.reliability_score for g in genes) / len(genes) if genes else 0.0
    avg_completeness = sum(g.data_completeness for g in genes) / len(genes) if genes else 0.0

    # Normalized cost P(B)
    norm_cost = float(total_cost / budget) if budget > 0 else 1.0
    norm_cost_clamped = min(1.0, max(0.0, norm_cost))

    # Operational risk R(B) in [0, 1] (lower is better)
    base_risk = 1.0 - (0.40 * avg_reliability + 0.30 * avg_trust + 0.30 * avg_completeness)
    conflict_penalty = min(0.25, 0.10 * len(blocking_conflicts))
    risk_score = max(0.0, min(1.0, base_risk + conflict_penalty))

    # TAG-VB Fitness Equation: F(B) = wT*T + wQ*Q + wC*C - wP*P - wR*R
    raw_fitness = (
        weights.trust * avg_trust
        + weights.quality * avg_quality
        + weights.compatibility * compat_score
        - weights.cost * norm_cost_clamped
        - weights.risk * risk_score
    )

    # Hard constraint check
    is_valid = all_categories_covered and budget_ok and trust_ok and unique_vendors
    if not is_valid:
        # Apply strong penalty internally during GA evolution to guide search toward feasible space
        penalty = 0.0
        if not budget_ok:
            penalty += 1.0 + min(2.0, max(0.0, norm_cost - 1.0))
        if not all_categories_covered:
            penalty += 2.0
        if not trust_ok:
            penalty += 2.0
        if not unique_vendors:
            penalty += 1.5
        fitness = raw_fitness - penalty
    else:
        fitness = raw_fitness

    constraint_results = {
        "all_categories_covered": all_categories_covered,
        "within_budget": budget_ok,
        "meets_trust_threshold": trust_ok,
        "unique_vendors": unique_vendors,
        "compatibility_conflicts": blocking_conflicts,
    }
    score_explanation = {
        "formula": "F(B) = wT*T(B) + wQ*Q(B) + wC*C(B) - wP*P(B) - wR*R(B)",
        "contributions": {
            "trust": round(weights.trust * avg_trust, 4),
            "quality": round(weights.quality * avg_quality, 4),
            "compatibility": round(weights.compatibility * compat_score, 4),
            "cost_penalty": round(-weights.cost * norm_cost_clamped, 4),
            "risk_penalty": round(-weights.risk * risk_score, 4),
        },
        "summary": (
            f"Covers {len(covered_cats)}/{len(required_category_ids)} required categories "
            f"for {total_cost} of {budget} budget ({remaining_budget} remaining). "
            f"Avg trust {avg_trust:.2f}, quality {avg_quality:.2f}, compatibility {compat_score:.2f}."
        ),
    }

    return EvaluatedChromosome(
        genes=genes,
        is_valid=is_valid,
        fitness=round(fitness, 4),
        trust_score=round(avg_trust, 3),
        quality_score=round(avg_quality, 3),
        compatibility_score=round(compat_score, 3),
        normalized_cost=round(norm_cost_clamped, 3),
        operational_risk=round(risk_score, 3),
        total_cost=total_cost,
        remaining_budget=remaining_budget,
        constraint_results=constraint_results,
        score_explanation=score_explanation,
    )


def _crossover(
    parent_a: tuple[CandidateOffering, ...],
    parent_b: tuple[CandidateOffering, ...],
    rng: random.Random,
) -> tuple[tuple[CandidateOffering, ...], tuple[CandidateOffering, ...]]:
    n = len(parent_a)
    if n <= 1:
        return parent_a, parent_b
    point = rng.randint(1, n - 1)
    child_a = parent_a[:point] + parent_b[point:]
    child_b = parent_b[:point] + parent_a[point:]
    return child_a, child_b


def _mutate(
    genes: tuple[CandidateOffering, ...],
    ordered_cat_ids: list[uuid.UUID],
    candidates_by_cat: dict[uuid.UUID, list[CandidateOffering]],
    mutation_prob: float,
    rng: random.Random,
) -> tuple[CandidateOffering, ...]:
    mutated = list(genes)
    for idx, cat_id in enumerate(ordered_cat_ids):
        options = candidates_by_cat[cat_id]
        if len(options) > 1 and rng.random() < mutation_prob:
            mutated[idx] = rng.choice(options)
    return tuple(mutated)


def _tournament_select(
    evaluated: list[EvaluatedChromosome], rng: random.Random, k: int = 3
) -> EvaluatedChromosome:
    sample_size = min(k, len(evaluated))
    contenders = rng.sample(evaluated, sample_size)
    return max(contenders, key=lambda c: (c.is_valid, c.fitness))


def _chromosome_key(genes: tuple[CandidateOffering, ...]) -> tuple[uuid.UUID, ...]:
    return tuple(g.offering_id for g in genes)


def run_genetic_algorithm(
    event: Event,
    ordered_cat_ids: list[uuid.UUID],
    candidates_by_cat: dict[uuid.UUID, list[CandidateOffering]],
    compat_matrix: dict[tuple[uuid.UUID, uuid.UUID], Any],
    *,
    population_size: int = 50,
    generations: int = 100,
    crossover_prob: float = 0.8,
    mutation_prob: float = 0.1,
    elitism_count: int = 4,
    top_k: int = 5,
    min_trust_threshold: float = 0.60,
    weights: FitnessWeights | None = None,
    random_seed: int | None = None,
    enable_fitness_cache: bool = True,
    early_stopping: bool = False,
    early_stop_min_gen: int = 30,
    early_stop_patience: int = 20,
    early_stop_min_delta: float = 1e-4,
    metrics_out: dict[str, Any] | None = None,
) -> tuple[list[EvaluatedChromosome], list[dict[str, Any]]]:
    """Pure, reusable Genetic Algorithm loop returning ranked UNIQUE feasible bundles."""
    w = weights or FitnessWeights.from_settings()
    w.validate()
    rng = random.Random(random_seed)

    # Check every category has at least one candidate
    if not ordered_cat_ids or any(not candidates_by_cat.get(cid) for cid in ordered_cat_ids):
        if metrics_out is not None:
            metrics_out.update(
                {
                    "generations_completed": 0,
                    "total_fitness_requests": 0,
                    "actual_fitness_computations": 0,
                    "cache_hits": 0,
                    "cache_hit_rate": 0.0,
                    "best_fitness": None,
                    "early_stopped": False,
                }
            )
        return [], []

    # Generate initial population (guaranteed category coverage)
    population: list[tuple[CandidateOffering, ...]] = []
    for _ in range(population_size):
        chosen: list[CandidateOffering] = []
        used_vendors: set[uuid.UUID] = set()
        for cid in ordered_cat_ids:
            opts = candidates_by_cat[cid]
            non_dup = [o for o in opts if o.vendor_id not in used_vendors]
            pick = rng.choice(non_dup if non_dup else opts)
            chosen.append(pick)
            used_vendors.add(pick.vendor_id)
        population.append(tuple(chosen))

    best_valid_archive: dict[tuple[uuid.UUID, ...], EvaluatedChromosome] = {}
    convergence_history: list[dict[str, Any]] = []
    fitness_cache: dict[tuple[uuid.UUID, ...], EvaluatedChromosome] = {}
    total_fitness_requests = 0
    actual_fitness_computations = 0
    cache_hits = 0

    best_tracked_fitness: float | None = None
    no_improve_streak = 0
    generations_completed = 0
    early_stopped = False

    for gen in range(1, generations + 1):
        generations_completed = gen
        evaluated: list[EvaluatedChromosome] = []
        for g in population:
            total_fitness_requests += 1
            if enable_fitness_cache:
                key = _chromosome_key(g)
                cached = fitness_cache.get(key)
                if cached is not None:
                    cache_hits += 1
                    evaluated.append(cached)
                    continue
                actual_fitness_computations += 1
                ev_res = evaluate_chromosome(
                    g, event, ordered_cat_ids, compat_matrix, w, min_trust_threshold
                )
                fitness_cache[key] = ev_res
                evaluated.append(ev_res)
            else:
                actual_fitness_computations += 1
                evaluated.append(
                    evaluate_chromosome(
                        g, event, ordered_cat_ids, compat_matrix, w, min_trust_threshold
                    )
                )

        evaluated.sort(key=lambda c: (c.is_valid, c.fitness), reverse=True)

        for cand in evaluated:
            if cand.is_valid:
                key = _chromosome_key(cand.genes)
                if key not in best_valid_archive or cand.fitness > best_valid_archive[key].fitness:
                    best_valid_archive[key] = cand

        best_gen = evaluated[0]
        avg_fit = sum(c.fitness for c in evaluated) / len(evaluated)

        # Track convergence for optional early stopping
        current_best = (
            max(c.fitness for c in best_valid_archive.values())
            if best_valid_archive
            else best_gen.fitness
        )
        if best_tracked_fitness is None or (current_best - best_tracked_fitness) > early_stop_min_delta:
            best_tracked_fitness = current_best
            no_improve_streak = 0
        else:
            no_improve_streak += 1

        will_early_stop = (
            early_stopping
            and gen >= early_stop_min_gen
            and no_improve_streak >= early_stop_patience
        )

        if gen == 1 or gen % 10 == 0 or gen == generations or will_early_stop:
            convergence_history.append(
                {
                    "generation": gen,
                    "best_fitness": round(best_gen.fitness, 4),
                    "avg_fitness": round(avg_fit, 4),
                    "best_is_valid": best_gen.is_valid,
                    "feasible_archive_size": len(best_valid_archive),
                }
            )

        if will_early_stop:
            early_stopped = True
            break

        # Elitism
        next_pop: list[tuple[CandidateOffering, ...]] = [
            c.genes for c in evaluated[: min(elitism_count, population_size)]
        ]
        while len(next_pop) < population_size:
            p1 = _tournament_select(evaluated, rng)
            p2 = _tournament_select(evaluated, rng)
            if rng.random() < crossover_prob:
                c1, c2 = _crossover(p1.genes, p2.genes, rng)
            else:
                c1, c2 = p1.genes, p2.genes
            c1 = _mutate(c1, ordered_cat_ids, candidates_by_cat, mutation_prob, rng)
            next_pop.append(c1)
            if len(next_pop) < population_size:
                c2 = _mutate(c2, ordered_cat_ids, candidates_by_cat, mutation_prob, rng)
                next_pop.append(c2)

        population = next_pop

    ranked_valid = sorted(
        best_valid_archive.values(), key=lambda c: c.fitness, reverse=True
    )[:top_k]

    if metrics_out is not None:
        metrics_out.update(
            {
                "generations_completed": generations_completed,
                "total_fitness_requests": total_fitness_requests,
                "actual_fitness_computations": actual_fitness_computations,
                "cache_hits": cache_hits,
                "cache_hit_rate": round(
                    (cache_hits / total_fitness_requests) if total_fitness_requests else 0.0,
                    4,
                ),
                "best_fitness": round(ranked_valid[0].fitness, 4) if ranked_valid else None,
                "early_stopped": early_stopped,
                "fitness_cache_enabled": enable_fitness_cache,
                "early_stopping_enabled": early_stopping,
            }
        )

    return ranked_valid, convergence_history


def _compute_request_fingerprint(
    event: Event,
    pop: int,
    gens: int,
    cx: float,
    mut: float,
    min_trust: float,
    seed: int | None,
    use_optimizations: bool = True,
    early_stopping: bool = False,
) -> str:
    payload = {
        "event_id": str(event.id),
        "event_date": str(event.event_date),
        "guest_count": event.guest_count,
        "total_budget": str(event.total_budget),
        "categories": sorted(str(r.category_id) for r in event.requirements),
        "pop": pop,
        "gens": gens,
        "cx": cx,
        "mut": mut,
        "min_trust": min_trust,
        "seed": seed,
        "use_optimizations": use_optimizations,
        "early_stopping": early_stopping,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def serialize_optimization_run(
    run: OptimizationRun,
    performance_metrics: dict[str, Any] | None = None,
    blockchain: dict[str, Any] | None = None,
) -> OptimizationRunOut:
    bundles_out: list[OptimizationBundleOut] = []
    for b in sorted(run.bundles, key=lambda x: x.rank):
        items_out = [
            OptimizationBundleItemOut(
                id=item.id,
                vendor_id=item.vendor_id,
                vendor_name=item.vendor.business_name if item.vendor else "",
                vendor_city=item.vendor.city if item.vendor else None,
                category_id=item.category_id,
                category_name=item.category.name if item.category else "",
                offering_type=item.offering_type,
                offering_id=item.offering_id,
                offering_title=item.offering_title,
                unit_price=item.unit_price,
                pricing_unit=item.pricing_unit,
                estimated_price=item.estimated_price,
                vendor_trust_score=item.vendor.trust_score if item.vendor else None,
                vendor_rating=(
                    item.vendor.average_rating
                    if item.vendor and item.vendor.total_reviews > 0
                    else None
                ),
            )
            for item in b.items
        ]
        bundles_out.append(
            OptimizationBundleOut(
                id=b.id,
                rank=b.rank,
                fitness_score=b.fitness_score,
                trust_score=b.trust_score,
                quality_score=b.quality_score,
                compatibility_score=b.compatibility_score,
                normalized_cost=b.normalized_cost,
                operational_risk=b.operational_risk,
                total_cost=b.total_cost,
                remaining_budget=b.remaining_budget,
                is_valid=b.is_valid,
                constraint_results=dict(b.constraint_results or {}),
                score_explanation=dict(b.score_explanation or {}),
                items=items_out,
            )
        )

    effective_blockchain = blockchain
    if effective_blockchain is None and run.blockchain_status is not None:
        effective_blockchain = {
            "recorded": run.blockchain_status == "confirmed",
            "status": run.blockchain_status,
            "block_index": run.blockchain_block_index,
            "hash": run.blockchain_hash,
            "transaction_type": "GA_OPTIMIZATION",
        }

    return OptimizationRunOut(
        id=run.id,
        event_id=run.event_id,
        status=run.status,
        population_size=run.population_size,
        generations=run.generations,
        crossover_prob=run.crossover_prob,
        mutation_prob=run.mutation_prob,
        min_trust_threshold=run.min_trust_threshold,
        weights_json=dict(run.weights_json or {}),
        random_seed=run.random_seed,
        execution_time_ms=run.execution_time_ms,
        eligible_vendors_count=run.eligible_vendors_count,
        filtered_out_trust_count=run.filtered_out_trust_count,
        feasible_bundles_found=run.feasible_bundles_found,
        convergence_history=list(run.convergence_history or []),
        diagnostic_message=run.diagnostic_message,
        performance_metrics=performance_metrics,
        blockchain=effective_blockchain,
        bundles=bundles_out,
        created_at=run.created_at,
    )


def _build_ga_blockchain_record(
    event: Event,
    run_out: OptimizationRunOut,
    *,
    req: OptimizationRunRequest,
    weights: FitnessWeights,
    pop_size: int,
    generations: int,
    crossover_prob: float,
    mutation_prob: float,
    min_trust: float,
    elitism_count: int,
    perf_metrics: dict[str, Any],
    ordered_cat_ids: list[uuid.UUID],
    compat_pairs_count: int,
) -> dict[str, Any]:
    """Construct non-sensitive GA optimization audit record for the blockchain ledger."""
    integrity = blockchain_service.get_ga_algorithm_integrity()
    top_bundle = run_out.bundles[0] if run_out.bundles else None
    budget = float(event.total_budget) if event.total_budget else 0.0
    total_cost = float(top_bundle.total_cost) if top_bundle else 0.0
    budget_utilization = round(total_cost / budget, 4) if budget > 0 and top_bundle else 0.0

    selected_vendor_ids = (
        [str(item.vendor_id) for item in top_bundle.items] if top_bundle else []
    )
    bundle_fingerprint_src = json.dumps(
        [
            {
                "vendor_id": str(item.vendor_id),
                "category_id": str(item.category_id),
                "offering_id": str(item.offering_id),
                "estimated_price": str(item.estimated_price),
            }
            for item in (top_bundle.items if top_bundle else [])
        ],
        sort_keys=True,
        separators=(",", ":"),
    )
    selected_bundle_hash = hashlib.sha256(bundle_fingerprint_src.encode("utf-8")).hexdigest()

    dataset_fingerprint_src = json.dumps(
        {
            "event_date": str(event.event_date),
            "guest_count": int(event.guest_count),
            "total_budget": str(event.total_budget),
            "categories": sorted(str(cid) for cid in ordered_cat_ids),
            "eligible_vendors_count": int(run_out.eligible_vendors_count),
            "filtered_out_trust_count": int(run_out.filtered_out_trust_count),
            "compat_pairs_count": int(compat_pairs_count),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    input_dataset_hash = hashlib.sha256(dataset_fingerprint_src.encode("utf-8")).hexdigest()

    ga_params = {
        "population_size": pop_size,
        "generations": generations,
        "crossover_rate": crossover_prob,
        "mutation_rate": mutation_prob,
        "trust_threshold": min_trust,
        "elitism_count": elitism_count,
        "selection_method": "tournament_k3",
        "crossover_method": "single_point",
        "mutation_method": "per_gene_uniform_random",
        "termination_criteria": (
            f"early_stopping(min_gen={req.early_stop_min_gen},patience={req.early_stop_patience},"
            f"min_delta={req.early_stop_min_delta})"
            if req.early_stopping
            else "fixed_generations"
        ),
        "random_seed": req.random_seed,
        "use_optimizations": req.use_optimizations,
        "early_stopping": req.early_stopping,
    }
    config_hash = hashlib.sha256(
        json.dumps(ga_params, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    constraint_violations = 0
    if top_bundle and top_bundle.constraint_results:
        constraint_violations = sum(
            1
            for k, v in top_bundle.constraint_results.items()
            if isinstance(v, bool) and not v
        )

    return {
        "record_type": "GA_OPTIMIZATION",
        "optimization_run_id": str(run_out.id),
        "event_id": str(event.id),
        "bundle_id": str(top_bundle.id) if top_bundle else None,
        "optimization_timestamp": blockchain_service.normalize_timestamp(run_out.created_at),
        "algorithm_version": integrity["algorithm_version"],
        "parameters": ga_params,
        "fitness_function": {
            "formula": integrity["fitness_formula"],
            "version": integrity["fitness_function_version"],
            "formula_hash": integrity["fitness_formula_hash"],
            "weights": weights.as_dict(),
        },
        "output": {
            "status": run_out.status.value,
            "best_fitness_score": float(top_bundle.fitness_score) if top_bundle else None,
            "trust_score": float(top_bundle.trust_score) if top_bundle else None,
            "compatibility_score": float(top_bundle.compatibility_score) if top_bundle else None,
            "quality_score": float(top_bundle.quality_score) if top_bundle else None,
            "total_bundle_cost": total_cost if top_bundle else None,
            "budget_utilization": budget_utilization if top_bundle else None,
            "constraint_violations": constraint_violations,
            "generations_executed": perf_metrics.get("generations_completed", generations),
            "feasible_bundles_found": int(run_out.feasible_bundles_found),
            "selected_vendor_ids": selected_vendor_ids,
            "selected_bundle_hash": selected_bundle_hash,
            "input_dataset_hash": input_dataset_hash,
        },
        "integrity": {
            "algorithm_source_hash": integrity["algorithm_source_hash"],
            "algorithm_version": integrity["algorithm_version"],
            "configuration_hash": config_hash,
            "fitness_formula_hash": integrity["fitness_formula_hash"],
        },
    }


def _record_ga_run_on_ledger(record: dict[str, Any]) -> dict[str, Any]:
    """Persist GA audit record to the second Supabase ledger without failing the GA run."""
    try:
        saved = blockchain_service.mine_and_save_block(record)
        return {
            "recorded": True,
            "status": "confirmed",
            "block_index": saved["block_index"],
            "hash": saved["hash"],
            "previous_hash": saved["previous_hash"],
            "nonce": saved["nonce"],
            "transaction_type": "GA_OPTIMIZATION",
            "idempotent_hit": saved.get("idempotent_hit", False),
            "mining_duration_ms": saved.get("mining_duration_ms"),
            "mining_attempts": saved.get("mining_attempts"),
            "insert_duration_ms": saved.get("insert_duration_ms"),
        }
    except LedgerNotConfiguredError:
        return {
            "recorded": False,
            "status": "pending",
            "transaction_type": "GA_OPTIMIZATION",
            "detail": "Ledger Supabase project is not configured.",
        }
    except LedgerError as exc:
        logger.error("Failed to record GA run %s on blockchain ledger: %s", record.get("optimization_run_id"), exc)
        return {
            "recorded": False,
            "status": "failed",
            "transaction_type": "GA_OPTIMIZATION",
            "detail": str(exc),
        }
    except Exception as exc:
        logger.exception("Unexpected error recording GA run %s on blockchain ledger", record.get("optimization_run_id"))
        return {
            "recorded": False,
            "status": "failed",
            "transaction_type": "GA_OPTIMIZATION",
            "detail": str(exc),
        }


def execute_and_persist_optimization(
    db: Session,
    event: Event,
    request: OptimizationRunRequest | None = None,
) -> OptimizationRunOut:
    """Orchestrate trust filtering, compatibility matrix, GA execution, and DB persistence."""
    settings = get_settings()
    req = request or OptimizationRunRequest()

    pop_size = req.population_size or settings.GA_POPULATION_SIZE
    generations = req.generations or settings.GA_GENERATIONS
    crossover_prob = req.crossover_prob if req.crossover_prob is not None else settings.GA_CROSSOVER_PROB
    mutation_prob = req.mutation_prob if req.mutation_prob is not None else settings.GA_MUTATION_PROB
    min_trust = (
        req.min_trust_threshold
        if req.min_trust_threshold is not None
        else settings.MIN_TRUST_THRESHOLD
    )
    weights = FitnessWeights.from_settings(settings)

    fingerprint = _compute_request_fingerprint(
        event,
        pop_size,
        generations,
        crossover_prob,
        mutation_prob,
        min_trust,
        req.random_seed,
        use_optimizations=req.use_optimizations,
        early_stopping=req.early_stopping,
    )

    if not req.force_rerun and req.random_seed is not None:
        existing_run = (
            db.execute(
                select(OptimizationRun)
                .options(
                    selectinload(OptimizationRun.bundles)
                    .selectinload(OptimizationBundle.items)
                    .joinedload(OptimizationBundleItem.vendor),
                    selectinload(OptimizationRun.bundles)
                    .selectinload(OptimizationBundle.items)
                    .joinedload(OptimizationBundleItem.category),
                )
                .where(
                    OptimizationRun.event_id == event.id,
                    OptimizationRun.request_fingerprint == fingerprint,
                )
                .order_by(OptimizationRun.created_at.desc())
            )
            .scalars()
            .unique()
            .first()
        )
        if existing_run is not None:
            cached_blockchain: dict[str, Any] | None = None
            try:
                ledger_client = get_ledger_db()
                if ledger_client.is_configured():
                    existing_block = ledger_client.get_block_by_run_id(str(existing_run.id))
                    if existing_block is not None:
                        cached_blockchain = {
                            "recorded": True,
                            "status": "confirmed",
                            "block_index": existing_block["block_index"],
                            "hash": existing_block["hash"],
                            "previous_hash": existing_block["previous_hash"],
                            "nonce": existing_block["nonce"],
                            "transaction_type": "GA_OPTIMIZATION",
                            "idempotent_hit": True,
                        }
                    else:
                        cached_blockchain = {
                            "recorded": False,
                            "status": "pending",
                            "transaction_type": "GA_OPTIMIZATION",
                        }
            except Exception as exc:
                logger.warning("Ledger lookup failed for cached GA run %s: %s", existing_run.id, exc)
                cached_blockchain = {
                    "recorded": False,
                    "status": "failed",
                    "transaction_type": "GA_OPTIMIZATION",
                    "detail": str(exc),
                }
            return serialize_optimization_run(existing_run, blockchain=cached_blockchain)

    started = perf_time.perf_counter()
    ordered_cat_ids = [r.category_id for r in event.requirements]

    candidates_by_cat, eligible_count, filtered_out_trust, diagnostics = (
        _build_candidates_by_category(
            db, event, min_trust, use_cached_trust=req.use_optimizations
        )
    )

    # Deduplicate eligible vendor objects for compatibility matrix
    unique_vendors_map: dict[uuid.UUID, VendorProfile] = {}
    for opts in candidates_by_cat.values():
        for o in opts:
            unique_vendors_map[o.vendor_id] = o.vendor

    compat_matrix = build_compatibility_matrix(
        list(unique_vendors_map.values()),
        event_date=event.event_date,
        event_start_time=event.start_time,
        event_end_time=event.end_time,
        event_city=event.city,
        event_state=event.state,
        guest_count=event.guest_count,
    )

    ranked_bundles: list[EvaluatedChromosome] = []
    convergence_history: list[dict[str, Any]] = []
    perf_metrics: dict[str, Any] = {}

    if diagnostics:
        status_enum = OptimizationStatus.NO_FEASIBLE_BUNDLE
        diag_message = " ".join(diagnostics)
    else:
        ranked_bundles, convergence_history = run_genetic_algorithm(
            event,
            ordered_cat_ids,
            candidates_by_cat,
            compat_matrix,
            population_size=pop_size,
            generations=generations,
            crossover_prob=crossover_prob,
            mutation_prob=mutation_prob,
            elitism_count=settings.GA_ELITISM_COUNT,
            top_k=settings.GA_TOP_K_BUNDLES,
            min_trust_threshold=min_trust,
            weights=weights,
            random_seed=req.random_seed,
            enable_fitness_cache=req.use_optimizations,
            early_stopping=req.early_stopping,
            early_stop_min_gen=req.early_stop_min_gen,
            early_stop_patience=req.early_stop_patience,
            early_stop_min_delta=req.early_stop_min_delta,
            metrics_out=perf_metrics,
        )
        if ranked_bundles:
            status_enum = OptimizationStatus.COMPLETED
            diag_message = (
                f"Found {len(ranked_bundles)} feasible vendor bundle(s) "
                f"satisfying all hard constraints."
            )
            event.status = EventStatus.OPTIMIZED
        else:
            status_enum = OptimizationStatus.NO_FEASIBLE_BUNDLE
            cheapest_possible = sum(
                min(o.estimated_price for o in candidates_by_cat[cid])
                for cid in ordered_cat_ids
            )
            if cheapest_possible > event.total_budget:
                diag_message = (
                    f"No feasible bundle fits the event budget of {event.total_budget}. "
                    f"Lowest eligible combination costs {cheapest_possible}."
                )
            else:
                diag_message = (
                    "No feasible vendor bundle satisfied all constraints "
                    "(unique vendors per category, budget, trust threshold, availability)."
                )

    elapsed_ms = Decimal(f"{(perf_time.perf_counter() - started) * 1000:.2f}")
    logger.info(
        "TAG-VB GA run event=%s status=%s eligible=%d filtered_trust=%d feasible=%d time_ms=%s",
        event.id,
        status_enum.value,
        eligible_count,
        filtered_out_trust,
        len(ranked_bundles),
        elapsed_ms,
    )

    run = OptimizationRun(
        event_id=event.id,
        request_fingerprint=fingerprint,
        status=status_enum,
        population_size=pop_size,
        generations=generations,
        crossover_prob=Decimal(f"{crossover_prob:.3f}"),
        mutation_prob=Decimal(f"{mutation_prob:.3f}"),
        min_trust_threshold=Decimal(f"{min_trust:.3f}"),
        weights_json=weights.as_dict(),
        random_seed=req.random_seed,
        execution_time_ms=elapsed_ms,
        eligible_vendors_count=eligible_count,
        filtered_out_trust_count=filtered_out_trust,
        feasible_bundles_found=len(ranked_bundles),
        convergence_history=convergence_history,
        diagnostic_message=diag_message,
    )
    db.add(run)
    db.flush()

    for idx, bundle in enumerate(ranked_bundles, start=1):
        b_row = OptimizationBundle(
            run_id=run.id,
            rank=idx,
            fitness_score=Decimal(f"{bundle.fitness:.4f}"),
            trust_score=Decimal(f"{bundle.trust_score:.3f}"),
            quality_score=Decimal(f"{bundle.quality_score:.3f}"),
            compatibility_score=Decimal(f"{bundle.compatibility_score:.3f}"),
            normalized_cost=Decimal(f"{bundle.normalized_cost:.3f}"),
            operational_risk=Decimal(f"{bundle.operational_risk:.3f}"),
            total_cost=bundle.total_cost,
            remaining_budget=bundle.remaining_budget,
            is_valid=bundle.is_valid,
            constraint_results=bundle.constraint_results,
            score_explanation=bundle.score_explanation,
        )
        db.add(b_row)
        db.flush()
        for gene in bundle.genes:
            db.add(
                OptimizationBundleItem(
                    bundle_id=b_row.id,
                    vendor_id=gene.vendor_id,
                    category_id=gene.category_id,
                    offering_type=gene.offering_type,
                    offering_id=gene.offering_id,
                    offering_title=gene.offering_title,
                    unit_price=gene.unit_price,
                    pricing_unit=gene.pricing_unit,
                    estimated_price=gene.estimated_price,
                )
            )

    db.commit()
    run_out = get_optimization_run(db, run.id, performance_metrics=perf_metrics or None)
    ledger_record = _build_ga_blockchain_record(
        event,
        run_out,
        req=req,
        weights=weights,
        pop_size=pop_size,
        generations=generations,
        crossover_prob=crossover_prob,
        mutation_prob=mutation_prob,
        min_trust=min_trust,
        elitism_count=settings.GA_ELITISM_COUNT,
        perf_metrics=perf_metrics,
        ordered_cat_ids=ordered_cat_ids,
        compat_pairs_count=len(compat_matrix),
    )
    blockchain_meta = _record_ga_run_on_ledger(ledger_record)
    run.blockchain_hash = blockchain_meta.get("hash")
    run.blockchain_block_index = blockchain_meta.get("block_index")
    run.blockchain_status = blockchain_meta.get("status")
    db.commit()
    return run_out.model_copy(update={"blockchain": blockchain_meta})


def get_optimization_run(
    db: Session,
    run_id: uuid.UUID,
    performance_metrics: dict[str, Any] | None = None,
    blockchain: dict[str, Any] | None = None,
) -> OptimizationRunOut:
    run = (
        db.execute(
            select(OptimizationRun)
            .options(
                selectinload(OptimizationRun.bundles)
                .selectinload(OptimizationBundle.items)
                .joinedload(OptimizationBundleItem.vendor),
                selectinload(OptimizationRun.bundles)
                .selectinload(OptimizationBundle.items)
                .joinedload(OptimizationBundleItem.category),
            )
            .where(OptimizationRun.id == run_id)
        )
        .scalars()
        .unique()
        .one()
    )
    return serialize_optimization_run(
        run, performance_metrics=performance_metrics, blockchain=blockchain
    )


def list_event_optimization_runs(db: Session, event_id: uuid.UUID) -> list[OptimizationRunOut]:
    runs = (
        db.execute(
            select(OptimizationRun)
            .options(
                selectinload(OptimizationRun.bundles)
                .selectinload(OptimizationBundle.items)
                .joinedload(OptimizationBundleItem.vendor),
                selectinload(OptimizationRun.bundles)
                .selectinload(OptimizationBundle.items)
                .joinedload(OptimizationBundleItem.category),
            )
            .where(OptimizationRun.event_id == event_id)
            .order_by(OptimizationRun.created_at.desc())
        )
        .scalars()
        .unique()
        .all()
    )
    return [serialize_optimization_run(r) for r in runs]
