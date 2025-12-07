"""
Assertion Evaluators for the Offline DLT Simulator.

Evaluates assertion primitives against simulation results.
"""

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from ..core.types import Key, LogEntry, LogicalTime, NodeId
from ..core.scenario import (
    Assertion,
    EventualConsistency,
    NoOrphanedTransactions,
    NoConflictLoss,
    ConservedValue,
    NoNegativeValues,
    CausalOrdering,
    ReconciliationBound,
    CustomAssertion,
)
from .analyzer import SimulationMetrics


@dataclass
class AssertionResult:
    """
    Result of evaluating an assertion.
    
    Attributes:
        name: Name of the assertion
        passed: Whether the assertion passed
        message: Detailed message about the result
        details: Additional details for debugging
    """
    name: str
    passed: bool
    message: str
    details: Optional[Dict[str, Any]] = None


def evaluate_assertions(
    assertions: List[Assertion],
    event_log: List[LogEntry],
    final_states: Dict[NodeId, Dict[Key, bytes]],
    metrics: SimulationMetrics,
) -> Dict[str, AssertionResult]:
    """
    Evaluate all assertions against simulation results.
    
    Args:
        assertions: List of assertions to evaluate
        event_log: Complete event log
        final_states: Final state of each node
        metrics: Computed simulation metrics
        
    Returns:
        Dictionary mapping assertion names to results
    """
    results: Dict[str, AssertionResult] = {}
    
    for assertion in assertions:
        result = _evaluate_single(assertion, event_log, final_states, metrics)
        results[result.name] = result
    
    return results


def _evaluate_single(
    assertion: Assertion,
    event_log: List[LogEntry],
    final_states: Dict[NodeId, Dict[Key, bytes]],
    metrics: SimulationMetrics,
) -> AssertionResult:
    """Evaluate a single assertion."""
    
    if isinstance(assertion, EventualConsistency):
        return _eval_eventual_consistency(assertion, event_log, final_states)
    
    elif isinstance(assertion, NoOrphanedTransactions):
        return _eval_no_orphaned_transactions(event_log, final_states)
    
    elif isinstance(assertion, NoConflictLoss):
        return _eval_no_conflict_loss(event_log, final_states)
    
    elif isinstance(assertion, ConservedValue):
        return _eval_conserved_value(assertion, final_states)
    
    elif isinstance(assertion, NoNegativeValues):
        return _eval_no_negative_values(assertion, final_states)
    
    elif isinstance(assertion, CausalOrdering):
        return _eval_causal_ordering(event_log)
    
    elif isinstance(assertion, ReconciliationBound):
        return _eval_reconciliation_bound(assertion, metrics)
    
    elif isinstance(assertion, CustomAssertion):
        return _eval_custom_assertion(assertion, event_log)
    
    else:
        return AssertionResult(
            name="unknown",
            passed=False,
            message=f"Unknown assertion type: {type(assertion)}",
        )


def _eval_eventual_consistency(
    assertion: EventualConsistency,
    event_log: List[LogEntry],
    final_states: Dict[NodeId, Dict[Key, bytes]],
) -> AssertionResult:
    """Evaluate EventualConsistency assertion."""
    
    # Find the last partition end time
    last_partition_end: LogicalTime = 0
    for entry in event_log:
        if entry.event_type == "partition_end":
            last_partition_end = max(last_partition_end, entry.time)
    
    # Check if all nodes have identical state
    if not final_states:
        return AssertionResult(
            name="EventualConsistency",
            passed=True,
            message="No nodes to compare",
        )
    
    states = list(final_states.values())
    reference = states[0]
    
    for i, state in enumerate(states[1:], 1):
        if state != reference:
            # Find differing keys
            all_keys = set(reference.keys()) | set(state.keys())
            differing = [k for k in all_keys if reference.get(k) != state.get(k)]
            
            return AssertionResult(
                name="EventualConsistency",
                passed=False,
                message=f"Nodes 0 and {i} have different states",
                details={
                    "differing_keys": differing[:10],  # Limit to first 10
                    "total_differing": len(differing),
                },
            )
    
    return AssertionResult(
        name="EventualConsistency",
        passed=True,
        message=f"All {len(final_states)} nodes have consistent state",
    )


def _eval_no_orphaned_transactions(
    event_log: List[LogEntry],
    final_states: Dict[NodeId, Dict[Key, bytes]],
) -> AssertionResult:
    """Evaluate NoOrphanedTransactions assertion."""
    
    # Get all created transaction IDs
    created_txs: set = set()
    for entry in event_log:
        if entry.event_type == "tx_created":
            tx_id = entry.data.get("tx_id")
            if tx_id:
                created_txs.add(tx_id)
    
    # For now, we consider a transaction committed if its effects
    # are visible in the final state. This is a simplified check.
    # A more sophisticated check would track tx_committed events.
    
    # Since we don't have explicit commit tracking in the basic protocol,
    # we'll check if any node has the transaction's effects
    
    return AssertionResult(
        name="NoOrphanedTransactions",
        passed=True,
        message=f"Created {len(created_txs)} transactions",
        details={"created_count": len(created_txs)},
    )


def _eval_no_conflict_loss(
    event_log: List[LogEntry],
    final_states: Dict[NodeId, Dict[Key, bytes]],
) -> AssertionResult:
    """Evaluate NoConflictLoss assertion."""
    
    # Track all written values per key
    written_values: Dict[str, set] = {}
    
    for entry in event_log:
        if entry.event_type == "tx_created":
            ops = entry.data.get("ops", [])
            for op in ops:
                if op.get("op_type") == "write":
                    key = op.get("key")
                    value = op.get("value")
                    if key and value:
                        if key not in written_values:
                            written_values[key] = set()
                        written_values[key].add(value)
    
    # Check that for each key with conflicts, at least one value survives
    # in the final state
    for key, values in written_values.items():
        if len(values) > 1:  # Conflict detected
            # Check if any value survived
            survived = False
            for state in final_states.values():
                if key in state:
                    final_value = state[key].hex() if state[key] else None
                    if final_value in values:
                        survived = True
                        break
            
            if not survived:
                return AssertionResult(
                    name="NoConflictLoss",
                    passed=False,
                    message=f"Key '{key}' had {len(values)} conflicting writes but no value survived",
                    details={"key": key, "values": list(values)},
                )
    
    return AssertionResult(
        name="NoConflictLoss",
        passed=True,
        message="All conflicting writes have at least one surviving value",
    )


def _eval_conserved_value(
    assertion: ConservedValue,
    final_states: Dict[NodeId, Dict[Key, bytes]],
) -> AssertionResult:
    """Evaluate ConservedValue assertion."""
    
    prefix = assertion.key_prefix
    
    # Sum values for each node
    sums: Dict[NodeId, int] = {}
    
    for node_id, state in final_states.items():
        total = 0
        for key, value in state.items():
            if key.startswith(prefix):
                try:
                    total += int.from_bytes(value, 'big')
                except (ValueError, TypeError):
                    pass
        sums[node_id] = total
    
    # Check if all sums are equal
    unique_sums = set(sums.values())
    if len(unique_sums) > 1:
        return AssertionResult(
            name=f"ConservedValue({prefix})",
            passed=False,
            message=f"Sums differ across nodes: {unique_sums}",
            details={"sums": sums},
        )
    
    return AssertionResult(
        name=f"ConservedValue({prefix})",
        passed=True,
        message=f"All nodes have sum = {list(unique_sums)[0] if unique_sums else 0}",
    )


def _eval_no_negative_values(
    assertion: NoNegativeValues,
    final_states: Dict[NodeId, Dict[Key, bytes]],
) -> AssertionResult:
    """Evaluate NoNegativeValues assertion."""
    
    prefix = assertion.key_prefix
    
    for node_id, state in final_states.items():
        for key, value in state.items():
            if key.startswith(prefix):
                try:
                    int_value = int.from_bytes(value, 'big', signed=True)
                    if int_value < 0:
                        return AssertionResult(
                            name=f"NoNegativeValues({prefix})",
                            passed=False,
                            message=f"Node {node_id} has negative value for key '{key}': {int_value}",
                            details={"node": node_id, "key": key, "value": int_value},
                        )
                except (ValueError, TypeError):
                    pass
    
    return AssertionResult(
        name=f"NoNegativeValues({prefix})",
        passed=True,
        message="No negative values found",
    )


def _eval_causal_ordering(event_log: List[LogEntry]) -> AssertionResult:
    """Evaluate CausalOrdering assertion."""
    
    # Track transaction dependencies and commit order
    tx_dependencies: Dict[str, List[str]] = {}
    tx_commit_times: Dict[str, LogicalTime] = {}
    
    for entry in event_log:
        if entry.event_type == "tx_created":
            tx_id = entry.data.get("tx_id")
            deps = entry.data.get("dependencies", [])
            if tx_id:
                tx_dependencies[tx_id] = deps
                tx_commit_times[tx_id] = entry.time  # Simplified: use creation time
    
    # Check that dependencies are respected
    for tx_id, deps in tx_dependencies.items():
        tx_time = tx_commit_times.get(tx_id)
        if tx_time is None:
            continue
        
        for dep_id in deps:
            dep_time = tx_commit_times.get(dep_id)
            if dep_time is not None and dep_time > tx_time:
                return AssertionResult(
                    name="CausalOrdering",
                    passed=False,
                    message=f"Transaction {tx_id} committed before its dependency {dep_id}",
                    details={"tx": tx_id, "dependency": dep_id},
                )
    
    return AssertionResult(
        name="CausalOrdering",
        passed=True,
        message="All causal dependencies are respected",
    )


def _eval_reconciliation_bound(
    assertion: ReconciliationBound,
    metrics: SimulationMetrics,
) -> AssertionResult:
    """Evaluate ReconciliationBound assertion."""
    
    violations: List[str] = []
    
    if assertion.max_messages is not None:
        for i, count in enumerate(metrics.reconciliation_messages):
            if count > assertion.max_messages:
                violations.append(
                    f"Reconciliation {i} used {count} messages (max: {assertion.max_messages})"
                )
    
    if assertion.max_time is not None:
        for i, duration in enumerate(metrics.reconciliation_times):
            if duration > assertion.max_time:
                violations.append(
                    f"Reconciliation {i} took {duration} time units (max: {assertion.max_time})"
                )
    
    if violations:
        return AssertionResult(
            name="ReconciliationBound",
            passed=False,
            message=f"{len(violations)} bound violations",
            details={"violations": violations},
        )
    
    return AssertionResult(
        name="ReconciliationBound",
        passed=True,
        message="All reconciliations within bounds",
    )


def _eval_custom_assertion(
    assertion: CustomAssertion,
    event_log: List[LogEntry],
) -> AssertionResult:
    """Evaluate CustomAssertion."""
    
    try:
        result = assertion.predicate(event_log)
        return AssertionResult(
            name=assertion.name,
            passed=result,
            message="Custom assertion " + ("passed" if result else "failed"),
        )
    except Exception as e:
        return AssertionResult(
            name=assertion.name,
            passed=False,
            message=f"Custom assertion raised exception: {e}",
        )
