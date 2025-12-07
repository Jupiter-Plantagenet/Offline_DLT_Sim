"""
Metrics Collector for the Offline DLT Simulator.

Collects and stores all events during simulation for later analysis.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..core.types import LogEntry, LogicalTime, NodeId


@dataclass
class MetricsCollector:
    """
    Collects simulation events into an append-only log.
    
    The log can be used for:
    - Post-simulation analysis
    - Debugging protocol behavior
    - Computing metrics
    - Evaluating assertions
    
    Attributes:
        _log: Internal list of log entries
    """
    _log: List[LogEntry] = field(default_factory=list)
    
    def log_event(
        self,
        time: LogicalTime,
        event_type: str,
        node: Optional[NodeId],
        data: Dict[str, Any],
    ) -> None:
        """
        Log an event.
        
        Args:
            time: When the event occurred
            event_type: Type of event (e.g., "tx_created", "message_sent")
            node: Node involved (if applicable)
            data: Event-specific data
        """
        entry = LogEntry(
            time=time,
            event_type=event_type,
            node=node,
            data=data,
        )
        self._log.append(entry)
    
    def get_log(self) -> List[LogEntry]:
        """Get the complete event log."""
        return self._log.copy()
    
    def get_events_by_type(self, event_type: str) -> List[LogEntry]:
        """Get all events of a specific type."""
        return [e for e in self._log if e.event_type == event_type]
    
    def get_events_by_node(self, node: NodeId) -> List[LogEntry]:
        """Get all events for a specific node."""
        return [e for e in self._log if e.node == node]
    
    def get_events_in_range(
        self,
        start: LogicalTime,
        end: LogicalTime,
    ) -> List[LogEntry]:
        """Get all events within a time range."""
        return [e for e in self._log if start <= e.time <= end]
    
    def count_events(self, event_type: str) -> int:
        """Count events of a specific type."""
        return sum(1 for e in self._log if e.event_type == event_type)
    
    def clear(self) -> None:
        """Clear the event log."""
        self._log.clear()
