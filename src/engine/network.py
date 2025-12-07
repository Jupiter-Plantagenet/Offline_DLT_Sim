"""
Network Manager for the Offline DLT Simulator.

Handles network connectivity, message delivery, and partition management.
The network layer respects the WorldConfig settings for latency, loss,
duplication, and ordering.
"""

import random
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from ..core.types import (
    Event,
    EventType,
    LogicalTime,
    Message,
    NetworkState,
    NodeId,
    PartitionEvent,
)
from ..core.world_config import WorldConfig
from ..core.scenario import (
    Partition,
    Isolate,
    Split,
    PartialMesh,
    Asymmetric,
    Churn,
    StaggeredRejoin,
)


@dataclass
class NetworkManager:
    """
    Manages network connectivity and message delivery.
    
    Handles:
    - Connectivity matrix (who can talk to whom)
    - Message delivery with latency, loss, duplication
    - Partition events (start/end)
    - Message ordering (FIFO, reordering)
    
    Attributes:
        config: World configuration
        num_nodes: Number of nodes in the simulation
        rng: Random number generator for deterministic behavior
    """
    config: WorldConfig
    num_nodes: int
    rng: random.Random
    
    # Network state
    state: NetworkState = field(default_factory=NetworkState)
    
    # Per-node FIFO queues for ordered delivery
    _fifo_queues: Dict[NodeId, List[Tuple[LogicalTime, Message]]] = field(
        default_factory=lambda: defaultdict(list)
    )
    
    # Track which nodes were previously unreachable (for reconnect detection)
    _previous_unreachable: Dict[NodeId, Set[NodeId]] = field(
        default_factory=lambda: defaultdict(set)
    )
    
    # Active churn state
    _churn_state: Dict[NodeId, bool] = field(default_factory=dict)  # True = online
    
    def __post_init__(self) -> None:
        """Initialize full connectivity."""
        self._init_full_connectivity()
    
    def _init_full_connectivity(self) -> None:
        """Set up initial full connectivity between all nodes."""
        for i in range(self.num_nodes):
            self.state.connectivity[i] = {}
            for j in range(self.num_nodes):
                if i != j:
                    self.state.connectivity[i][j] = True
    
    def can_send(self, sender: NodeId, receiver: NodeId) -> bool:
        """Check if sender can send to receiver."""
        return self.state.can_send(sender, receiver)
    
    def get_all_nodes(self) -> List[NodeId]:
        """Get list of all node IDs."""
        return list(range(self.num_nodes))
    
    def get_reachable_peers(self, node: NodeId) -> List[NodeId]:
        """Get list of nodes reachable from the given node."""
        return self.state.get_reachable_peers(node, self.get_all_nodes())
    
    def get_unreachable_peers(self, node: NodeId) -> List[NodeId]:
        """Get list of nodes unreachable from the given node."""
        return self.state.get_unreachable_peers(node, self.get_all_nodes())
    
    # =========================================================================
    # Partition Management
    # =========================================================================
    
    def apply_partition(self, partition: Partition, current_time: LogicalTime) -> List[Event]:
        """
        Apply a partition primitive and return any generated events.
        
        Args:
            partition: Partition to apply
            current_time: Current simulation time
            
        Returns:
            List of events generated (e.g., partition start/end events)
        """
        events: List[Event] = []
        
        if isinstance(partition, Isolate):
            events.extend(self._apply_isolate(partition))
        elif isinstance(partition, Split):
            events.extend(self._apply_split(partition))
        elif isinstance(partition, PartialMesh):
            events.extend(self._apply_partial_mesh(partition))
        elif isinstance(partition, Asymmetric):
            events.extend(self._apply_asymmetric(partition))
        elif isinstance(partition, Churn):
            events.extend(self._apply_churn(partition))
        elif isinstance(partition, StaggeredRejoin):
            events.extend(self._apply_staggered_rejoin(partition))
        
        return events
    
    def _apply_isolate(self, partition: Isolate) -> List[Event]:
        """Apply Isolate partition."""
        events = []
        
        # Schedule partition start
        events.append(Event(
            time=partition.start,
            event_type=EventType.PARTITION_START,
            target=None,
            data={"type": "isolate", "nodes": partition.nodes},
        ))
        
        # Schedule partition end
        events.append(Event(
            time=partition.end,
            event_type=EventType.PARTITION_END,
            target=None,
            data={"type": "isolate", "nodes": partition.nodes},
        ))
        
        return events
    
    def _apply_split(self, partition: Split) -> List[Event]:
        """Apply Split partition."""
        events = []
        
        events.append(Event(
            time=partition.start,
            event_type=EventType.PARTITION_START,
            target=None,
            data={
                "type": "split",
                "group_a": partition.group_a,
                "group_b": partition.group_b,
            },
        ))
        
        events.append(Event(
            time=partition.end,
            event_type=EventType.PARTITION_END,
            target=None,
            data={
                "type": "split",
                "group_a": partition.group_a,
                "group_b": partition.group_b,
            },
        ))
        
        return events
    
    def _apply_partial_mesh(self, partition: PartialMesh) -> List[Event]:
        """Apply PartialMesh partition."""
        events = []
        
        events.append(Event(
            time=partition.start,
            event_type=EventType.PARTITION_START,
            target=None,
            data={"type": "partial_mesh", "mesh_nodes": partition.mesh_nodes},
        ))
        
        events.append(Event(
            time=partition.end,
            event_type=EventType.PARTITION_END,
            target=None,
            data={"type": "partial_mesh", "mesh_nodes": partition.mesh_nodes},
        ))
        
        return events
    
    def _apply_asymmetric(self, partition: Asymmetric) -> List[Event]:
        """Apply Asymmetric partition."""
        events = []
        
        events.append(Event(
            time=partition.start,
            event_type=EventType.PARTITION_START,
            target=None,
            data={
                "type": "asymmetric",
                "sender": partition.sender,
                "receiver": partition.receiver,
            },
        ))
        
        events.append(Event(
            time=partition.end,
            event_type=EventType.PARTITION_END,
            target=None,
            data={
                "type": "asymmetric",
                "sender": partition.sender,
                "receiver": partition.receiver,
            },
        ))
        
        return events
    
    def _apply_churn(self, partition: Churn) -> List[Event]:
        """Apply Churn partition - generate random online/offline events."""
        events = []
        
        for node in partition.nodes:
            self._churn_state[node] = True  # Start online
            time = partition.start
            
            while time < partition.end:
                # Generate online duration
                online_duration = max(1, int(self.rng.expovariate(
                    1.0 / partition.mean_online_duration
                )))
                time += online_duration
                
                if time >= partition.end:
                    break
                
                # Go offline
                events.append(Event(
                    time=time,
                    event_type=EventType.PARTITION_START,
                    target=node,
                    data={"type": "churn", "node": node, "online": False},
                ))
                
                # Generate offline duration
                offline_duration = max(1, int(self.rng.expovariate(
                    1.0 / partition.mean_offline_duration
                )))
                time += offline_duration
                
                if time >= partition.end:
                    # Ensure node comes back online at end
                    events.append(Event(
                        time=partition.end,
                        event_type=EventType.PARTITION_END,
                        target=node,
                        data={"type": "churn", "node": node, "online": True},
                    ))
                    break
                
                # Come back online
                events.append(Event(
                    time=time,
                    event_type=EventType.PARTITION_END,
                    target=node,
                    data={"type": "churn", "node": node, "online": True},
                ))
        
        return events
    
    def _apply_staggered_rejoin(self, partition: StaggeredRejoin) -> List[Event]:
        """Apply StaggeredRejoin partition."""
        events = []
        
        # All nodes go offline at partition_start
        events.append(Event(
            time=partition.partition_start,
            event_type=EventType.PARTITION_START,
            target=None,
            data={"type": "staggered_rejoin", "nodes": partition.nodes},
        ))
        
        # Each node rejoins at its specified time
        for node, rejoin_time in partition.rejoin_times.items():
            events.append(Event(
                time=rejoin_time,
                event_type=EventType.PARTITION_END,
                target=node,
                data={"type": "staggered_rejoin", "node": node},
            ))
        
        return events
    
    def handle_partition_start(self, data: Dict) -> None:
        """Handle partition start event by updating connectivity."""
        partition_type = data["type"]
        
        if partition_type == "isolate":
            nodes = data["nodes"]
            for node in nodes:
                for other in range(self.num_nodes):
                    if other != node:
                        self.state.set_connectivity(node, other, False)
                        self.state.set_connectivity(other, node, False)
        
        elif partition_type == "split":
            group_a = data["group_a"]
            group_b = data["group_b"]
            for a in group_a:
                for b in group_b:
                    self.state.set_connectivity(a, b, False)
                    self.state.set_connectivity(b, a, False)
        
        elif partition_type == "partial_mesh":
            mesh_nodes = set(data["mesh_nodes"])
            for node in mesh_nodes:
                for other in range(self.num_nodes):
                    if other not in mesh_nodes:
                        self.state.set_connectivity(node, other, False)
                        self.state.set_connectivity(other, node, False)
        
        elif partition_type == "asymmetric":
            # B cannot send to A (but A can send to B)
            sender = data["sender"]
            receiver = data["receiver"]
            self.state.set_connectivity(receiver, sender, False)
        
        elif partition_type == "churn":
            node = data["node"]
            for other in range(self.num_nodes):
                if other != node:
                    self.state.set_connectivity(node, other, False)
                    self.state.set_connectivity(other, node, False)
            self._churn_state[node] = False
        
        elif partition_type == "staggered_rejoin":
            nodes = data["nodes"]
            for node in nodes:
                for other in range(self.num_nodes):
                    if other != node and other not in nodes:
                        self.state.set_connectivity(node, other, False)
                        self.state.set_connectivity(other, node, False)
    
    def handle_partition_end(self, data: Dict) -> List[NodeId]:
        """
        Handle partition end event by restoring connectivity.
        
        Returns:
            List of nodes that were reconnected
        """
        partition_type = data["type"]
        reconnected_nodes: List[NodeId] = []
        
        if partition_type == "isolate":
            nodes = data["nodes"]
            for node in nodes:
                for other in range(self.num_nodes):
                    if other != node:
                        self.state.set_connectivity(node, other, True)
                        self.state.set_connectivity(other, node, True)
            reconnected_nodes.extend(nodes)
        
        elif partition_type == "split":
            group_a = data["group_a"]
            group_b = data["group_b"]
            for a in group_a:
                for b in group_b:
                    self.state.set_connectivity(a, b, True)
                    self.state.set_connectivity(b, a, True)
            reconnected_nodes.extend(group_a)
            reconnected_nodes.extend(group_b)
        
        elif partition_type == "partial_mesh":
            mesh_nodes = set(data["mesh_nodes"])
            for node in mesh_nodes:
                for other in range(self.num_nodes):
                    if other not in mesh_nodes:
                        self.state.set_connectivity(node, other, True)
                        self.state.set_connectivity(other, node, True)
            reconnected_nodes.extend(mesh_nodes)
        
        elif partition_type == "asymmetric":
            sender = data["sender"]
            receiver = data["receiver"]
            self.state.set_connectivity(receiver, sender, True)
            reconnected_nodes.append(receiver)
        
        elif partition_type == "churn":
            node = data["node"]
            for other in range(self.num_nodes):
                if other != node:
                    self.state.set_connectivity(node, other, True)
                    self.state.set_connectivity(other, node, True)
            self._churn_state[node] = True
            reconnected_nodes.append(node)
        
        elif partition_type == "staggered_rejoin":
            node = data["node"]
            for other in range(self.num_nodes):
                if other != node:
                    self.state.set_connectivity(node, other, True)
                    self.state.set_connectivity(other, node, True)
            reconnected_nodes.append(node)
        
        return reconnected_nodes
    
    # =========================================================================
    # Message Delivery
    # =========================================================================
    
    def send_message(
        self,
        message: Message,
        current_time: LogicalTime,
    ) -> List[Event]:
        """
        Send a message and return delivery events.
        
        Handles:
        - Broadcast expansion
        - Connectivity checks
        - Message loss
        - Message duplication
        - Latency
        - Ordering (FIFO/reordering)
        
        Args:
            message: Message to send
            current_time: Current simulation time
            
        Returns:
            List of MESSAGE_ARRIVE events
        """
        events: List[Event] = []
        
        # Determine recipients
        if message.recipient == "broadcast":
            recipients = [n for n in range(self.num_nodes) if n != message.sender]
        else:
            recipients = [message.recipient]
        
        for recipient in recipients:
            # Check connectivity
            if not self.can_send(message.sender, recipient):
                continue
            
            # Check for message loss
            if self.rng.random() < self.config.message_loss_rate:
                continue
            
            # Calculate delivery time
            latency = self.config.latency.sample(self.rng)
            delivery_time = current_time + latency
            
            # Create delivery event
            delivery_event = Event(
                time=delivery_time,
                event_type=EventType.MESSAGE_ARRIVE,
                target=recipient,
                data=message,
            )
            
            if self.config.delivery_mode == "fifo":
                # Add to FIFO queue and schedule
                self._fifo_queues[recipient].append((delivery_time, message))
                events.append(delivery_event)
            elif self.config.delivery_mode == "reordering":
                # Add random jitter for reordering
                jitter = self.rng.randint(0, 3)
                delivery_event.time += jitter
                events.append(delivery_event)
            else:  # instant
                events.append(delivery_event)
            
            # Check for duplication
            if self.rng.random() < self.config.duplicate_rate:
                # Send duplicate with additional latency
                dup_latency = self.config.latency.sample(self.rng)
                dup_event = Event(
                    time=current_time + latency + dup_latency,
                    event_type=EventType.MESSAGE_ARRIVE,
                    target=recipient,
                    data=message,
                )
                events.append(dup_event)
        
        return events
    
    def get_clock_offset(self, node: NodeId) -> int:
        """
        Get clock offset for a node (for skewed clock mode).
        
        Args:
            node: Node ID
            
        Returns:
            Clock offset (0 if synchronized mode)
        """
        if self.config.clock_mode == "synchronized":
            return 0
        
        # Deterministic offset based on node ID
        self.rng.seed(node * 12345)
        offset = self.rng.randint(-self.config.max_clock_skew, self.config.max_clock_skew)
        return offset
