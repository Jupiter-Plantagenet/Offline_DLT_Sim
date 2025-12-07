"""
Naive Broadcast Protocol for the Offline DLT Simulator.

This is the simplest possible protocol implementation. It demonstrates
the Protocol interface but does NOT handle partitions correctly.

Behavior:
- When a transaction is received, broadcast it to all nodes
- When a message is received, apply the transaction if not seen before
- No conflict resolution - last write wins based on arrival order

This protocol will FAIL consistency assertions when partitions occur,
which is expected and demonstrates why more sophisticated protocols
are needed.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Set, Tuple

from ..core.protocol import Protocol, ProtocolState
from ..core.types import Key, LogicalTime, Message, NodeId, Transaction


@dataclass
class NaiveBroadcastState(ProtocolState):
    """
    State for the Naive Broadcast Protocol.
    
    Attributes:
        node_id: ID of this node
        kv_store: Key-value store
        seen_txs: Set of transaction IDs we've seen
        committed_txs: List of committed transaction IDs
        pending_txs: List of pending transaction IDs (always empty for this protocol)
    """
    node_id: NodeId = 0
    kv_store: Dict[Key, bytes] = field(default_factory=dict)
    seen_txs: Set[str] = field(default_factory=set)
    committed_txs: List[str] = field(default_factory=list)
    pending_txs: List[str] = field(default_factory=list)
    data: Dict[str, Any] = field(default_factory=dict)


class NaiveBroadcastProtocol(Protocol):
    """
    Naive Broadcast Protocol - simplest possible DLT protocol.
    
    This protocol:
    1. Broadcasts all transactions to all nodes
    2. Applies transactions in order of arrival
    3. Uses last-write-wins for conflicts
    
    It does NOT:
    - Handle partitions gracefully
    - Resolve conflicts deterministically
    - Guarantee consistency after reconnection
    
    Use this as a reference implementation and baseline for comparison.
    """
    
    def init(self, node_id: NodeId, config: Dict[str, Any]) -> ProtocolState:
        """Initialize node state."""
        return NaiveBroadcastState(node_id=node_id)
    
    def on_transaction(
        self,
        state: ProtocolState,
        tx: Transaction,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Handle a new transaction originated at this node.
        
        Apply the transaction locally and broadcast to all peers.
        """
        nb_state = self._cast_state(state)
        
        # Skip if already seen
        if tx.id in nb_state.seen_txs:
            return nb_state, []
        
        # Mark as seen and apply
        nb_state.seen_txs.add(tx.id)
        self._apply_transaction(nb_state, tx)
        nb_state.committed_txs.append(tx.id)
        
        # Broadcast to all peers
        msg = self._create_tx_message(nb_state.node_id, tx, current_time)
        
        return nb_state, [msg]
    
    def on_message(
        self,
        state: ProtocolState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Handle a message from another node.
        
        If it's a transaction we haven't seen, apply it.
        """
        nb_state = self._cast_state(state)
        
        if msg.msg_type == "tx":
            tx = self._decode_transaction(msg.payload)
            
            # Skip if already seen
            if tx.id in nb_state.seen_txs:
                return nb_state, []
            
            # Mark as seen and apply
            nb_state.seen_txs.add(tx.id)
            self._apply_transaction(nb_state, tx)
            nb_state.committed_txs.append(tx.id)
        
        elif msg.msg_type == "sync_request":
            # Respond with all our transactions
            return self._handle_sync_request(nb_state, msg, current_time)
        
        elif msg.msg_type == "sync_response":
            # Apply any transactions we don't have
            return self._handle_sync_response(nb_state, msg, current_time)
        
        return nb_state, []
    
    def on_tick(
        self,
        state: ProtocolState,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """Periodic heartbeat - no action needed for naive broadcast."""
        return state, []
    
    def on_reconnect(
        self,
        state: ProtocolState,
        visible_peers: List[NodeId],
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Called when node comes back online.
        
        Request sync from all visible peers.
        """
        nb_state = self._cast_state(state)
        messages: List[Message] = []
        
        for peer in visible_peers:
            msg = Message.create(
                sender=nb_state.node_id,
                recipient=peer,
                msg_type="sync_request",
                payload=json.dumps({"known_txs": list(nb_state.seen_txs)}).encode(),
                sent_at=current_time,
            )
            messages.append(msg)
        
        return nb_state, messages
    
    def on_partition_detected(
        self,
        state: ProtocolState,
        unreachable_peers: List[NodeId],
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """Called when partition detected - no special action for naive broadcast."""
        return state, []
    
    def get_state_snapshot(self, state: ProtocolState) -> Dict[Key, bytes]:
        """Return current key-value state."""
        nb_state = self._cast_state(state)
        return nb_state.kv_store.copy()
    
    def get_committed_txs(self, state: ProtocolState) -> List[str]:
        """Return committed transaction IDs."""
        nb_state = self._cast_state(state)
        return nb_state.committed_txs.copy()
    
    def get_pending_txs(self, state: ProtocolState) -> List[str]:
        """Return pending transaction IDs (always empty for naive broadcast)."""
        return []
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    def _cast_state(self, state: ProtocolState) -> NaiveBroadcastState:
        """Cast generic state to NaiveBroadcastState."""
        if isinstance(state, NaiveBroadcastState):
            return state
        raise TypeError(f"Expected NaiveBroadcastState, got {type(state)}")
    
    def _apply_transaction(self, state: NaiveBroadcastState, tx: Transaction) -> None:
        """Apply a transaction to the state."""
        for op in tx.operations:
            if op.op_type == "write" and op.value is not None:
                state.kv_store[op.key] = op.value
            elif op.op_type == "delete":
                state.kv_store.pop(op.key, None)
            # read operations don't modify state
    
    def _create_tx_message(
        self,
        sender: NodeId,
        tx: Transaction,
        current_time: LogicalTime,
    ) -> Message:
        """Create a message containing a transaction."""
        payload = json.dumps(tx.to_dict()).encode()
        return Message.create(
            sender=sender,
            recipient="broadcast",
            msg_type="tx",
            payload=payload,
            sent_at=current_time,
        )
    
    def _decode_transaction(self, payload: bytes) -> Transaction:
        """Decode a transaction from message payload."""
        data = json.loads(payload.decode())
        
        from ..core.types import Operation
        
        operations = [
            Operation(
                op_type=op["op_type"],
                key=op["key"],
                value=bytes.fromhex(op["value"]) if op.get("value") else None,
            )
            for op in data["operations"]
        ]
        
        return Transaction(
            id=data["id"],
            origin=data["origin"],
            created_at=data["created_at"],
            operations=operations,
            dependencies=data.get("dependencies", []),
            metadata=data.get("metadata", {}),
            signature=bytes.fromhex(data["signature"]) if data.get("signature") else None,
        )
    
    def _handle_sync_request(
        self,
        state: NaiveBroadcastState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[NaiveBroadcastState, List[Message]]:
        """Handle a sync request by sending our state."""
        data = json.loads(msg.payload.decode())
        known_txs = set(data.get("known_txs", []))
        
        # Find transactions they don't have
        missing_txs = [tx_id for tx_id in state.committed_txs if tx_id not in known_txs]
        
        # Send our current state (simplified - just send the kv store)
        response_data = {
            "kv_store": {k: v.hex() for k, v in state.kv_store.items()},
            "committed_txs": state.committed_txs,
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
        state: NaiveBroadcastState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[NaiveBroadcastState, List[Message]]:
        """Handle a sync response by merging state."""
        data = json.loads(msg.payload.decode())
        
        # Merge kv store (last write wins)
        remote_kv = {k: bytes.fromhex(v) for k, v in data.get("kv_store", {}).items()}
        for key, value in remote_kv.items():
            if key not in state.kv_store:
                state.kv_store[key] = value
        
        # Merge committed txs
        remote_txs = data.get("committed_txs", [])
        for tx_id in remote_txs:
            if tx_id not in state.seen_txs:
                state.seen_txs.add(tx_id)
                if tx_id not in state.committed_txs:
                    state.committed_txs.append(tx_id)
        
        return state, []
