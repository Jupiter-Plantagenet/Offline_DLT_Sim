"""
Core data types for the Offline DLT Simulator.

This module defines the fundamental data structures used throughout the simulation:
- Transaction: Represents state change requests
- Message: Inter-node communication
- Event: Discrete events in the simulation
- NetworkState: Current network connectivity and in-flight messages
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Literal, Optional, Tuple, Union
import hashlib
import json

# Type aliases for clarity
NodeId = int
Key = str
LogicalTime = int


class EventType(Enum):
    """Types of events that can occur in the simulation."""
    MESSAGE_ARRIVE = auto()
    NODE_TICK = auto()
    PARTITION_START = auto()
    PARTITION_END = auto()
    TX_INJECT = auto()
    ASSERTION_CHECK = auto()
    NODE_RECONNECT = auto()
    NODE_PARTITION_DETECTED = auto()


@dataclass
class Operation:
    """
    A single operation within a transaction.
    
    Attributes:
        op_type: The type of operation (read, write, or delete)
        key: The key being operated on
        value: The value for write operations (None for read/delete)
    """
    op_type: Literal["read", "write", "delete"]
    key: Key
    value: Optional[bytes] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "op_type": self.op_type,
            "key": self.key,
            "value": self.value.hex() if self.value else None,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Operation":
        """Create from dictionary."""
        return cls(
            op_type=data["op_type"],
            key=data["key"],
            value=bytes.fromhex(data["value"]) if data.get("value") else None,
        )


@dataclass
class Transaction:
    """
    A transaction representing a state change request.
    
    The World validates structure; the Protocol validates semantics.
    
    Attributes:
        id: Hash of transaction contents (unique identifier)
        origin: Node that created the transaction
        created_at: Logical time when transaction was created
        operations: List of read/write/delete operations
        dependencies: Transaction IDs this transaction depends on
        metadata: Extensible protocol-specific data
        signature: Optional signature for byzantine scenarios
    """
    id: str
    origin: NodeId
    created_at: LogicalTime
    operations: List[Operation]
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    signature: Optional[bytes] = None
    
    @classmethod
    def create(
        cls,
        origin: NodeId,
        created_at: LogicalTime,
        operations: List[Operation],
        dependencies: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> "Transaction":
        """
        Create a new transaction with auto-generated ID.
        
        The ID is computed as a hash of the transaction contents.
        """
        deps = dependencies or []
        meta = metadata or {}
        
        # Create content for hashing
        content = {
            "origin": origin,
            "created_at": created_at,
            "operations": [op.to_dict() for op in operations],
            "dependencies": deps,
            "metadata": meta,
        }
        content_bytes = json.dumps(content, sort_keys=True).encode()
        tx_id = hashlib.sha256(content_bytes).hexdigest()[:16]
        
        return cls(
            id=tx_id,
            origin=origin,
            created_at=created_at,
            operations=operations,
            dependencies=deps,
            metadata=meta,
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "origin": self.origin,
            "created_at": self.created_at,
            "operations": [op.to_dict() for op in self.operations],
            "dependencies": self.dependencies,
            "metadata": self.metadata,
            "signature": self.signature.hex() if self.signature else None,
        }


@dataclass
class Message:
    """
    A message for inter-node communication.
    
    The World delivers messages without interpreting their contents.
    
    Attributes:
        id: Unique message identifier
        sender: Node that sent the message
        recipient: Target node or 'broadcast' for all nodes
        msg_type: Protocol-defined message type
        payload: Protocol-defined content (serialized)
        sent_at: Logical time when message was sent
    """
    id: str
    sender: NodeId
    recipient: Union[NodeId, Literal["broadcast"]]
    msg_type: str
    payload: bytes
    sent_at: LogicalTime
    
    @classmethod
    def create(
        cls,
        sender: NodeId,
        recipient: Union[NodeId, Literal["broadcast"]],
        msg_type: str,
        payload: bytes,
        sent_at: LogicalTime,
    ) -> "Message":
        """Create a new message with auto-generated ID."""
        content = f"{sender}:{recipient}:{msg_type}:{sent_at}:{payload.hex()}"
        msg_id = hashlib.sha256(content.encode()).hexdigest()[:16]
        return cls(
            id=msg_id,
            sender=sender,
            recipient=recipient,
            msg_type=msg_type,
            payload=payload,
            sent_at=sent_at,
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "sender": self.sender,
            "recipient": self.recipient,
            "msg_type": self.msg_type,
            "payload": self.payload.hex(),
            "sent_at": self.sent_at,
        }


@dataclass
class Event:
    """
    A discrete event in the simulation.
    
    Events are processed in order by logical time. The event loop
    dispatches events to the appropriate handlers.
    
    Attributes:
        time: When the event occurs (logical time)
        event_type: Type of event
        target: Target node if applicable
        data: Event-specific data
    """
    time: LogicalTime
    event_type: EventType
    target: Optional[NodeId]
    data: Any
    
    def __lt__(self, other: "Event") -> bool:
        """Enable priority queue ordering by time."""
        if self.time != other.time:
            return self.time < other.time
        # Secondary ordering by event type for determinism
        return self.event_type.value < other.event_type.value


@dataclass
class LogEntry:
    """
    An entry in the simulation event log.
    
    Used for metrics collection and post-simulation analysis.
    
    Attributes:
        time: When the event occurred
        event_type: Type of event (as string)
        node: Node involved (if applicable)
        data: Event-specific data
    """
    time: LogicalTime
    event_type: str
    node: Optional[NodeId]
    data: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "time": self.time,
            "event_type": self.event_type,
            "node": self.node,
            "data": self.data,
        }


@dataclass
class PartitionEvent:
    """
    Record of a partition event for analysis.
    
    Attributes:
        start_time: When partition began
        end_time: When partition ended (None if ongoing)
        partition_type: Type of partition
        affected_nodes: Nodes affected by the partition
    """
    start_time: LogicalTime
    end_time: Optional[LogicalTime]
    partition_type: str
    affected_nodes: List[NodeId]


@dataclass
class NetworkState:
    """
    Current state of the network.
    
    Tracks connectivity between nodes and messages in flight.
    
    Attributes:
        connectivity: connectivity[a][b] = True means a can send to b
        in_flight: Messages scheduled for delivery (time, message)
        partition_log: History of partition events
    """
    connectivity: Dict[NodeId, Dict[NodeId, bool]] = field(default_factory=dict)
    in_flight: List[Tuple[LogicalTime, Message]] = field(default_factory=list)
    partition_log: List[PartitionEvent] = field(default_factory=list)
    
    def can_send(self, sender: NodeId, receiver: NodeId) -> bool:
        """Check if sender can send to receiver."""
        if sender not in self.connectivity:
            return True  # Default to connected
        return self.connectivity[sender].get(receiver, True)
    
    def set_connectivity(self, sender: NodeId, receiver: NodeId, connected: bool) -> None:
        """Set connectivity between two nodes."""
        if sender not in self.connectivity:
            self.connectivity[sender] = {}
        self.connectivity[sender][receiver] = connected
    
    def get_reachable_peers(self, node: NodeId, all_nodes: List[NodeId]) -> List[NodeId]:
        """Get list of nodes that this node can reach."""
        return [
            peer for peer in all_nodes
            if peer != node and self.can_send(node, peer)
        ]
    
    def get_unreachable_peers(self, node: NodeId, all_nodes: List[NodeId]) -> List[NodeId]:
        """Get list of nodes that this node cannot reach."""
        return [
            peer for peer in all_nodes
            if peer != node and not self.can_send(node, peer)
        ]
