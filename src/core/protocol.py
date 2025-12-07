"""
Protocol Interface for the Offline DLT Simulator.

All DLT protocols must implement the Protocol abstract base class.
The World calls these methods; protocols return new state and messages.
Protocols never directly modify World state.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from .types import Key, LogicalTime, Message, NodeId, Transaction


@dataclass
class ProtocolState:
    """
    Base class for protocol state.
    
    Protocols should extend this with their own state fields.
    The World treats this as opaque data.
    
    Attributes:
        node_id: ID of the node this state belongs to
        data: Protocol-specific state data
    """
    node_id: NodeId
    data: Dict[str, Any] = field(default_factory=dict)


class Protocol(ABC):
    """
    Base class for all DLT protocols.
    
    The World calls these methods. The Protocol returns new state
    and messages to send. The Protocol never directly modifies World state.
    
    All methods are pure functions: they take state and return new state.
    This enables deterministic simulation and easy debugging.
    """
    
    @abstractmethod
    def init(self, node_id: NodeId, config: Dict[str, Any]) -> ProtocolState:
        """
        Initialize node state at simulation start.
        
        Called once per node when the simulation begins.
        
        Args:
            node_id: ID of the node being initialized
            config: Protocol-specific configuration
            
        Returns:
            Initial protocol state for this node
        """
        pass
    
    @abstractmethod
    def on_transaction(
        self,
        state: ProtocolState,
        tx: Transaction,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Handle a new transaction originated at this node.
        
        Called when the World injects a transaction at this node.
        The protocol should process the transaction and return any
        messages to broadcast to other nodes.
        
        Args:
            state: Current protocol state
            tx: Transaction to process
            current_time: Current simulation time
            
        Returns:
            Tuple of (new_state, messages_to_send)
        """
        pass
    
    @abstractmethod
    def on_message(
        self,
        state: ProtocolState,
        msg: Message,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Handle a message from another node.
        
        Called when a message arrives at this node.
        
        Args:
            state: Current protocol state
            msg: Message received
            current_time: Current simulation time
            
        Returns:
            Tuple of (new_state, messages_to_send)
        """
        pass
    
    @abstractmethod
    def on_tick(
        self,
        state: ProtocolState,
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Periodic heartbeat for timeouts, view changes, etc.
        
        Called at regular intervals defined by tick_rate.
        
        Args:
            state: Current protocol state
            current_time: Current simulation time
            
        Returns:
            Tuple of (new_state, messages_to_send)
        """
        pass
    
    @abstractmethod
    def on_reconnect(
        self,
        state: ProtocolState,
        visible_peers: List[NodeId],
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Called when node comes back online (if reconnect_mode='aware').
        
        The protocol can use this to initiate synchronization.
        
        Args:
            state: Current protocol state
            visible_peers: List of nodes now reachable
            current_time: Current simulation time
            
        Returns:
            Tuple of (new_state, messages_to_send)
        """
        pass
    
    @abstractmethod
    def on_partition_detected(
        self,
        state: ProtocolState,
        unreachable_peers: List[NodeId],
        current_time: LogicalTime,
    ) -> Tuple[ProtocolState, List[Message]]:
        """
        Called when node detects it's partitioned (if reconnect_mode='aware').
        
        The protocol can use this to adjust its behavior during partition.
        
        Args:
            state: Current protocol state
            unreachable_peers: List of nodes no longer reachable
            current_time: Current simulation time
            
        Returns:
            Tuple of (new_state, messages_to_send)
        """
        pass
    
    # =========================================================================
    # Query Interface for Metrics
    # =========================================================================
    
    @abstractmethod
    def get_state_snapshot(self, state: ProtocolState) -> Dict[Key, bytes]:
        """
        Return current key-value state for consistency checks.
        
        Used by the metrics system to compare state across nodes.
        
        Args:
            state: Current protocol state
            
        Returns:
            Dictionary mapping keys to their current values
        """
        pass
    
    @abstractmethod
    def get_committed_txs(self, state: ProtocolState) -> List[str]:
        """
        Return IDs of committed transactions.
        
        Used by the metrics system to track transaction progress.
        
        Args:
            state: Current protocol state
            
        Returns:
            List of committed transaction IDs
        """
        pass
    
    @abstractmethod
    def get_pending_txs(self, state: ProtocolState) -> List[str]:
        """
        Return IDs of pending/uncommitted transactions.
        
        Used by the metrics system to track transaction progress.
        
        Args:
            state: Current protocol state
            
        Returns:
            List of pending transaction IDs
        """
        pass
