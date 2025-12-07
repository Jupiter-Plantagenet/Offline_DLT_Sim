"""
CRDT-based Protocol for the Offline DLT Simulator.

This protocol uses Conflict-free Replicated Data Types (CRDTs) to achieve
eventual consistency even under network partitions.

Specifically, it implements:
- Last-Writer-Wins Register (LWW-Register) for key-value storage
- Uses Lamport timestamps for ordering

This protocol WILL achieve consistency after partitions heal, demonstrating
how CRDTs can solve the partition tolerance problem.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Set, Tuple

from ..core.protocol import Protocol, ProtocolState
from ..core.types import Key, LogicalTime, Message, NodeId, Transaction


@dataclass
class LWWEntry:
    """
    Last-Writer-Wins Register entry.
    
    Attributes:
        value: The stored value
        timestamp: Lamport timestamp when written
        node_id: Node that wrote the value (for tie-breaking)
    """
    value: bytes
    timestamp: int
    node_id: NodeId
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "value": self.value.hex(),
            "timestamp": self.timestamp,
            "node_id": self.node_id,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LWWEntry":
        return cls(
            value=bytes.fromhex(data["value"]),
            timestamp=data["timestamp"],
            node_id=data["node_id"],
        )


@dataclass
class CRDTState(ProtocolState):
    """
    State for the CRDT Protocol.
    
    Attributes:
        node_id: ID of this node
        lww_store: LWW-Register store mapping keys to entries
        lamport_clock: Current Lamport timestamp
        seen_txs: Set of transaction IDs we've seen
        committed_txs: List of committed transaction IDs
    """
    node_id: NodeId = 0
    lww_store: Dict[Key, LWWEntry] = field(default_factory=dict)
    lamport_clock: int = 0
    seen_txs: Set[str] = field(default_factory=set)
    committed_txs: List[str] = field(default_factory=list)
    data: Dict[str, Any] = field(default_factory=dict)


class CRDTProtocol(Protocol):
    """
    CRDT-based Protocol using Last-Writer-Wins Registers.
    
    This protocol achieves eventual consistency by:
    1. Using Lamport timestamps to order writes
    2. Using node ID as tie-breaker for concurrent writes
    3. Merging state during sync by taking the "latest" value for each key
    
    The merge function is:
    - Commutative: merge(A, B) = merge(B, A)
    - Associative: merge(merge(A, B), C) = merge(A, merge(B, C))
    - Idempotent: merge(A, A) = A
    
    These properties guarantee eventual consistency regardless of
    message ordering or network partitions.
    """
    
    def init(self, node_id: NodeId, config: Dict[str, Any]) -> ProtocolState:
        """Initialize node state."""
        return CRDTState(node_id=node_id)
    
    def on_transaction(
        self,
        state: ProtocolState,
        tx: Transaction,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """Handle a new transaction originated at this node."""
        crdt_state = self._cast_state(state)
        
        if tx.id in crdt_state.seen_txs:
            return crdt_state, []
        
        # Increment Lamport clock
        crdt_state.lamport_clock += 1
        
        # Apply transaction with current timestamp
        crdt_state.seen_txs.add(tx.id)
        self._apply_transaction(crdt_state, tx, crdt_state.lamport_clock)
        crdt_state.committed_txs.append(tx.id)
        
        # Broadcast update
        msg = self._create_update_message(crdt_state, tx, current_time)
        
        return crdt_state, [msg]
    
    def on_message(
        self,
        state: ProtocolState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """Handle a message from another node."""
        crdt_state = self._cast_state(state)
        
        if msg.msg_type == "update":
            return self._handle_update(crdt_state, msg, current_time)
        elif msg.msg_type == "sync_request":
            return self._handle_sync_request(crdt_state, msg, current_time)
        elif msg.msg_type == "sync_response":
            return self._handle_sync_response(crdt_state, msg, current_time)
        
        return crdt_state, []
    
    def on_tick(
        self,
        state: ProtocolState,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """Periodic heartbeat - no action needed."""
        return state, []
    
    def on_reconnect(
        self,
        state: ProtocolState,
        visible_peers: List[NodeId],
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Request sync from all visible peers AND broadcast our state.
        
        This ensures bidirectional sync: we get data from peers and
        they get data from us.
        """
        crdt_state = self._cast_state(state)
        messages: List[Message] = []
        
        # Request sync from peers
        for peer in visible_peers:
            msg = Message.create(
                sender=crdt_state.node_id,
                recipient=peer,
                msg_type="sync_request",
                payload=b"{}",
                sent_at=current_time,
            )
            messages.append(msg)
        
        # Also broadcast our current state to all peers
        if crdt_state.lww_store:
            state_data = {
                "lww_store": {k: v.to_dict() for k, v in crdt_state.lww_store.items()},
                "lamport_clock": crdt_state.lamport_clock,
                "committed_txs": list(crdt_state.seen_txs),
            }
            broadcast_msg = Message.create(
                sender=crdt_state.node_id,
                recipient="broadcast",
                msg_type="sync_response",
                payload=json.dumps(state_data).encode(),
                sent_at=current_time,
            )
            messages.append(broadcast_msg)
        
        return crdt_state, messages
    
    def on_partition_detected(
        self,
        state: ProtocolState,
        unreachable_peers: List[NodeId],
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """No special action needed for CRDT protocol."""
        return state, []
    
    def get_state_snapshot(self, state: ProtocolState) -> Dict[Key, bytes]:
        """Return current key-value state."""
        crdt_state = self._cast_state(state)
        return {k: v.value for k, v in crdt_state.lww_store.items()}
    
    def get_committed_txs(self, state: ProtocolState) -> List[str]:
        """Return committed transaction IDs."""
        crdt_state = self._cast_state(state)
        return crdt_state.committed_txs.copy()
    
    def get_pending_txs(self, state: ProtocolState) -> List[str]:
        """Return pending transaction IDs (always empty for CRDT)."""
        return []
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    def _cast_state(self, state: ProtocolState) -> CRDTState:
        """Cast generic state to CRDTState."""
        if isinstance(state, CRDTState):
            return state
        raise TypeError(f"Expected CRDTState, got {type(state)}")
    
    def _apply_transaction(
        self,
        state: CRDTState,
        tx: Transaction,
        timestamp: int,
    ) -> None:
        """Apply a transaction using LWW semantics."""
        for op in tx.operations:
            if op.op_type == "write" and op.value is not None:
                self._lww_write(state, op.key, op.value, timestamp, tx.origin)
            elif op.op_type == "delete":
                # For delete, we write a tombstone (empty bytes)
                self._lww_write(state, op.key, b"", timestamp, tx.origin)
    
    def _lww_write(
        self,
        state: CRDTState,
        key: Key,
        value: bytes,
        timestamp: int,
        node_id: NodeId,
    ) -> bool:
        """
        Write a value using Last-Writer-Wins semantics.
        
        Returns True if the write was applied, False if it was superseded.
        """
        existing = state.lww_store.get(key)
        
        if existing is None:
            # No existing value, write unconditionally
            state.lww_store[key] = LWWEntry(value, timestamp, node_id)
            return True
        
        # Compare timestamps, use node_id as tie-breaker
        if timestamp > existing.timestamp:
            state.lww_store[key] = LWWEntry(value, timestamp, node_id)
            return True
        elif timestamp == existing.timestamp and node_id > existing.node_id:
            state.lww_store[key] = LWWEntry(value, timestamp, node_id)
            return True
        
        return False
    
    def _merge_entry(self, state: CRDTState, key: Key, entry: LWWEntry) -> bool:
        """Merge a remote entry into local state."""
        return self._lww_write(state, key, entry.value, entry.timestamp, entry.node_id)
    
    def _create_update_message(
        self,
        state: CRDTState,
        tx: Transaction,
        current_time: LogicalTime,
    ) -> Message:
        """Create an update message for a transaction."""
        # Include the affected keys and their new LWW entries
        updates = {}
        for op in tx.operations:
            if op.key in state.lww_store:
                updates[op.key] = state.lww_store[op.key].to_dict()
        
        payload = json.dumps({
            "tx_id": tx.id,
            "updates": updates,
            "lamport_clock": state.lamport_clock,
        }).encode()
        
        return Message.create(
            sender=state.node_id,
            recipient="broadcast",
            msg_type="update",
            payload=payload,
            sent_at=current_time,
        )
    
    def _handle_update(
        self,
        state: CRDTState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[CRDTState, List[Message]]:
        """Handle an update message."""
        data = json.loads(msg.payload.decode())
        
        # Update Lamport clock
        remote_clock = data.get("lamport_clock", 0)
        state.lamport_clock = max(state.lamport_clock, remote_clock) + 1
        
        # Merge updates
        updates = data.get("updates", {})
        for key, entry_data in updates.items():
            entry = LWWEntry.from_dict(entry_data)
            self._merge_entry(state, key, entry)
        
        # Track transaction
        tx_id = data.get("tx_id")
        if tx_id and tx_id not in state.seen_txs:
            state.seen_txs.add(tx_id)
            state.committed_txs.append(tx_id)
        
        return state, []
    
    def _handle_sync_request(
        self,
        state: CRDTState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[CRDTState, List[Message]]:
        """Handle a sync request by sending our full state."""
        response_data = {
            "lww_store": {k: v.to_dict() for k, v in state.lww_store.items()},
            "lamport_clock": state.lamport_clock,
            "committed_txs": list(state.seen_txs),
        }
        
        response = Message.create(
            sender=state.node_id,
            recipient=msg.sender,
            msg_type="sync_response",
            payload=json.dumps(response_data).encode(),
            sent_at=current_time,
        )
        
        return state, [response]
    
    def _handle_sync_response(
        self,
        state: CRDTState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[CRDTState, List[Message]]:
        """Handle a sync response by merging state."""
        data = json.loads(msg.payload.decode())
        
        # Update Lamport clock
        remote_clock = data.get("lamport_clock", 0)
        state.lamport_clock = max(state.lamport_clock, remote_clock) + 1
        
        # Merge LWW store
        remote_store = data.get("lww_store", {})
        for key, entry_data in remote_store.items():
            entry = LWWEntry.from_dict(entry_data)
            self._merge_entry(state, key, entry)
        
        # Merge committed txs
        remote_txs = data.get("committed_txs", [])
        for tx_id in remote_txs:
            if tx_id not in state.seen_txs:
                state.seen_txs.add(tx_id)
                state.committed_txs.append(tx_id)
        
        return state, []
