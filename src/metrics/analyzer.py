"""
Metrics Analyzer for the Offline DLT Simulator.

Computes simulation metrics from the event log and final states.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from ..core.types import Key, LogEntry, LogicalTime, NodeId
from ..core.world_config import WorldConfig


@dataclass
class SimulationMetrics:
    """
    Computed metrics from a simulation run.
    
    Attributes:
        total_transactions_created: Number of transactions created
        total_transactions_committed: Number of transactions committed
        total_messages_sent: Number of messages sent
        total_messages_delivered: Number of messages delivered
        total_messages_dropped: Number of messages dropped (lost)
        final_consistency: Whether all nodes have identical state
        consistency_timeline: Timeline of consistency checks
        state_divergence_max: Maximum state divergence observed
        write_write_conflicts: Number of write-write conflicts
        read_write_conflicts: Number of read-write conflicts
        dependency_conflicts: Number of dependency conflicts
        reconciliation_times: List of reconciliation durations
        reconciliation_messages: List of messages per reconciliation
        throughput_timeline: Throughput over time
        offline_transactions_created: Transactions created while offline
        offline_transactions_committed: Offline transactions that committed
        offline_transactions_orphaned: Offline transactions that were lost
        assertion_results: Results of assertion evaluations
    """
    # Basic counts
    total_transactions_created: int = 0
    total_transactions_committed: int = 0
    total_messages_sent: int = 0
    total_messages_delivered: int = 0
    total_messages_dropped: int = 0
    
    # Consistency
    final_consistency: bool = False
    consistency_timeline: List[Tuple[LogicalTime, bool]] = field(default_factory=list)
    state_divergence_max: float = 0.0
    
    # Conflicts
    write_write_conflicts: int = 0
    read_write_conflicts: int = 0
    dependency_conflicts: int = 0
    
    # Performance
    reconciliation_times: List[int] = field(default_factory=list)
    reconciliation_messages: List[int] = field(default_factory=list)
    throughput_timeline: List[Tuple[LogicalTime, float]] = field(default_factory=list)
    
    # Partition-specific
    offline_transactions_created: int = 0
    offline_transactions_committed: int = 0
    offline_transactions_orphaned: int = 0
    
    # Assertion results
    assertion_results: Dict[str, bool] = field(default_factory=dict)


def compute_metrics(
    event_log: List[LogEntry],
    final_states: Dict[NodeId, Dict[Key, bytes]],
    world_config: WorldConfig,
) -> SimulationMetrics:
    """
    Compute simulation metrics from event log and final states.
    
    Args:
        event_log: Complete event log from simulation
        final_states: Final key-value state of each node
        world_config: World configuration used
        
    Returns:
        Computed SimulationMetrics
    """
    metrics = SimulationMetrics()
    
    # Count basic events
    for entry in event_log:
        if entry.event_type == "tx_created":
            metrics.total_transactions_created += 1
        elif entry.event_type == "message_sent":
            metrics.total_messages_sent += 1
        elif entry.event_type == "message_delivered":
            metrics.total_messages_delivered += 1
        elif entry.event_type == "message_dropped":
            metrics.total_messages_dropped += 1
    
    # Compute final consistency
    metrics.final_consistency = _check_consistency(final_states)
    
    # Compute state divergence
    metrics.state_divergence_max = _compute_divergence(final_states)
    
    # Track partition periods and offline transactions
    partition_periods = _extract_partition_periods(event_log)
    offline_nodes = _get_offline_nodes_during_partitions(event_log, partition_periods)
    
    for entry in event_log:
        if entry.event_type == "tx_created" and entry.node is not None:
            if _is_node_offline_at_time(entry.node, entry.time, offline_nodes):
                metrics.offline_transactions_created += 1
    
    # Compute reconciliation metrics
    reconciliation_events = _extract_reconciliation_events(event_log)
    for start_time, end_time, message_count in reconciliation_events:
        metrics.reconciliation_times.append(end_time - start_time)
        metrics.reconciliation_messages.append(message_count)
    
    # Compute throughput timeline
    metrics.throughput_timeline = _compute_throughput_timeline(event_log, world_config.max_time)
    
    return metrics


def _check_consistency(final_states: Dict[NodeId, Dict[Key, bytes]]) -> bool:
    """Check if all nodes have identical state."""
    if not final_states:
        return True
    
    states = list(final_states.values())
    reference = states[0]
    
    for state in states[1:]:
        if state != reference:
            return False
    
    return True


def _compute_divergence(final_states: Dict[NodeId, Dict[Key, bytes]]) -> float:
    """
    Compute maximum state divergence as a percentage.
    
    Divergence is the percentage of keys that differ between any two nodes.
    """
    if len(final_states) < 2:
        return 0.0
    
    max_divergence = 0.0
    nodes = list(final_states.keys())
    
    for i, node_a in enumerate(nodes):
        for node_b in nodes[i + 1:]:
            state_a = final_states[node_a]
            state_b = final_states[node_b]
            
            all_keys = set(state_a.keys()) | set(state_b.keys())
            if not all_keys:
                continue
            
            differing = 0
            for key in all_keys:
                if state_a.get(key) != state_b.get(key):
                    differing += 1
            
            divergence = differing / len(all_keys)
            max_divergence = max(max_divergence, divergence)
    
    return max_divergence


def _extract_partition_periods(
    event_log: List[LogEntry],
) -> List[Tuple[LogicalTime, LogicalTime, Dict[str, Any]]]:
    """Extract partition periods from event log."""
    periods: List[Tuple[LogicalTime, LogicalTime, Dict[str, Any]]] = []
    active_partitions: Dict[str, Tuple[LogicalTime, Dict[str, Any]]] = {}
    
    for entry in event_log:
        if entry.event_type == "partition_start":
            key = str(entry.data)
            active_partitions[key] = (entry.time, entry.data)
        elif entry.event_type == "partition_end":
            key = str(entry.data)
            if key in active_partitions:
                start_time, data = active_partitions.pop(key)
                periods.append((start_time, entry.time, data))
    
    return periods


def _get_offline_nodes_during_partitions(
    event_log: List[LogEntry],
    partition_periods: List[Tuple[LogicalTime, LogicalTime, Dict[str, Any]]],
) -> Dict[NodeId, List[Tuple[LogicalTime, LogicalTime]]]:
    """Get time periods when each node was offline."""
    offline_periods: Dict[NodeId, List[Tuple[LogicalTime, LogicalTime]]] = {}
    
    for start, end, data in partition_periods:
        partition_type = data.get("type", "")
        nodes: List[NodeId] = []
        
        if partition_type == "isolate":
            nodes = data.get("nodes", [])
        elif partition_type == "churn":
            node = data.get("node")
            if node is not None:
                nodes = [node]
        elif partition_type == "staggered_rejoin":
            nodes = data.get("nodes", [])
        
        for node in nodes:
            if node not in offline_periods:
                offline_periods[node] = []
            offline_periods[node].append((start, end))
    
    return offline_periods


def _is_node_offline_at_time(
    node: NodeId,
    time: LogicalTime,
    offline_periods: Dict[NodeId, List[Tuple[LogicalTime, LogicalTime]]],
) -> bool:
    """Check if a node was offline at a specific time."""
    if node not in offline_periods:
        return False
    
    for start, end in offline_periods[node]:
        if start <= time <= end:
            return True
    
    return False


def _extract_reconciliation_events(
    event_log: List[LogEntry],
) -> List[Tuple[LogicalTime, LogicalTime, int]]:
    """
    Extract reconciliation events (start, end, message_count).
    
    A reconciliation is detected when a reconnect event is followed
    by sync messages until state stabilizes.
    """
    reconciliations: List[Tuple[LogicalTime, LogicalTime, int]] = []
    
    # Find reconnect events
    reconnect_times: List[LogicalTime] = []
    for entry in event_log:
        if entry.event_type == "reconnect":
            reconnect_times.append(entry.time)
    
    # For each reconnect, count messages until next reconnect or end
    for i, start_time in enumerate(reconnect_times):
        end_time = reconnect_times[i + 1] if i + 1 < len(reconnect_times) else None
        
        message_count = 0
        last_message_time = start_time
        
        for entry in event_log:
            if entry.time < start_time:
                continue
            if end_time is not None and entry.time >= end_time:
                break
            
            if entry.event_type in ("message_sent", "message_delivered"):
                message_count += 1
                last_message_time = entry.time
        
        reconciliations.append((start_time, last_message_time, message_count))
    
    return reconciliations


def _compute_throughput_timeline(
    event_log: List[LogEntry],
    max_time: LogicalTime,
    window_size: int = 100,
) -> List[Tuple[LogicalTime, float]]:
    """Compute transaction throughput over time."""
    timeline: List[Tuple[LogicalTime, float]] = []
    
    # Count transactions in each window
    for window_start in range(0, max_time, window_size):
        window_end = window_start + window_size
        count = 0
        
        for entry in event_log:
            if entry.event_type == "tx_created":
                if window_start <= entry.time < window_end:
                    count += 1
        
        throughput = count / window_size
        timeline.append((window_start, throughput))
    
    return timeline
