"""
Scenario Definition for the Offline DLT Simulator.

Scenarios compose three types of primitives:
- Partitions: Network connectivity changes
- Traffic: Transaction generation patterns
- Assertions: Properties to verify

This composable design allows building complex test cases from simple building blocks.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from .types import Key, LogicalTime, NodeId, Operation


# =============================================================================
# Partition Primitives
# =============================================================================

@dataclass
class Isolate:
    """
    Disconnect specified nodes from everyone.
    
    The isolated nodes cannot send or receive messages from any other node.
    
    Attributes:
        nodes: List of nodes to isolate
        start: When isolation begins
        end: When isolation ends
    """
    nodes: List[NodeId]
    start: LogicalTime
    end: LogicalTime


@dataclass
class Split:
    """
    Create two cliques that cannot communicate.
    
    Nodes in group_a can communicate with each other, nodes in group_b
    can communicate with each other, but no communication between groups.
    
    Attributes:
        group_a: First group of nodes
        group_b: Second group of nodes
        start: When split begins
        end: When split ends
    """
    group_a: List[NodeId]
    group_b: List[NodeId]
    start: LogicalTime
    end: LogicalTime


@dataclass
class PartialMesh:
    """
    A subset of nodes can reach each other but not the rest.
    
    Nodes in mesh_nodes form a connected subnetwork, isolated from
    all other nodes.
    
    Attributes:
        mesh_nodes: Nodes that form the mesh
        start: When partition begins
        end: When partition ends
    """
    mesh_nodes: List[NodeId]
    start: LogicalTime
    end: LogicalTime


@dataclass
class Asymmetric:
    """
    One-way communication: A can send to B, but B cannot send to A.
    
    Useful for testing protocols under asymmetric network conditions.
    
    Attributes:
        sender: Node that can send
        receiver: Node that can receive (but not send back)
        start: When asymmetry begins
        end: When asymmetry ends
    """
    sender: NodeId
    receiver: NodeId
    start: LogicalTime
    end: LogicalTime


@dataclass
class Churn:
    """
    Nodes flap online/offline randomly.
    
    Simulates unstable network conditions where nodes frequently
    connect and disconnect.
    
    Attributes:
        nodes: Nodes that experience churn
        start: When churn begins
        end: When churn ends
        mean_online_duration: Average time online
        mean_offline_duration: Average time offline
    """
    nodes: List[NodeId]
    start: LogicalTime
    end: LogicalTime
    mean_online_duration: int
    mean_offline_duration: int


@dataclass
class StaggeredRejoin:
    """
    Nodes rejoin at different times after partition.
    
    Useful for testing cascading synchronization scenarios.
    
    Attributes:
        nodes: Nodes that are initially partitioned
        partition_start: When partition begins
        rejoin_times: Dict mapping each node to its rejoin time
    """
    nodes: List[NodeId]
    partition_start: LogicalTime
    rejoin_times: Dict[NodeId, LogicalTime]


Partition = Union[Isolate, Split, PartialMesh, Asymmetric, Churn, StaggeredRejoin]


# =============================================================================
# Traffic Primitives
# =============================================================================

@dataclass
class UniformTraffic:
    """
    Random transactions across random keys.
    
    Generates transactions at a uniform rate with random keys and senders.
    
    Attributes:
        rate: Transactions per time unit
        start: When traffic begins
        end: When traffic ends
        key_space: Number of possible keys (keys are "key_0" to "key_{n-1}")
        origin_nodes: Nodes that generate traffic (None = all nodes)
    """
    rate: float
    start: LogicalTime
    end: LogicalTime
    key_space: int = 100
    origin_nodes: Optional[List[NodeId]] = None


@dataclass
class HotKeyTraffic:
    """
    Transactions concentrated on specific keys.
    
    Useful for testing conflict resolution when multiple nodes
    write to the same keys.
    
    Attributes:
        rate: Transactions per time unit
        start: When traffic begins
        end: When traffic ends
        hot_keys: Keys that receive traffic
        origin_nodes: Nodes that generate traffic (None = all nodes)
    """
    rate: float
    start: LogicalTime
    end: LogicalTime
    hot_keys: List[Key]
    origin_nodes: Optional[List[NodeId]] = None


@dataclass
class PairwiseTraffic:
    """
    Transactions only between specific node pairs.
    
    Useful for testing specific communication patterns.
    
    Attributes:
        pairs: List of (sender, receiver) pairs
        rate: Transactions per time unit per pair
        start: When traffic begins
        end: When traffic ends
    """
    pairs: List[Tuple[NodeId, NodeId]]
    rate: float
    start: LogicalTime
    end: LogicalTime


@dataclass
class CrossPartitionTraffic:
    """
    Offline nodes try to transact with online nodes.
    
    Simulates the scenario where partitioned nodes attempt to
    communicate across the partition boundary.
    
    Attributes:
        offline_nodes: Nodes that are offline/partitioned
        online_nodes: Nodes that are online
        rate: Transactions per time unit
        start: When traffic begins
        end: When traffic ends
    """
    offline_nodes: List[NodeId]
    online_nodes: List[NodeId]
    rate: float
    start: LogicalTime
    end: LogicalTime


@dataclass
class BurstTraffic:
    """
    Sudden spike of transactions at a specific time.
    
    Useful for testing protocol behavior under sudden load.
    
    Attributes:
        count: Number of transactions in the burst
        at: Time when burst occurs
        key_space: Number of possible keys
        origin_nodes: Nodes that generate traffic (None = all nodes)
    """
    count: int
    at: LogicalTime
    key_space: int = 100
    origin_nodes: Optional[List[NodeId]] = None


@dataclass
class ScriptedTraffic:
    """
    Exact sequence of transactions, fully specified.
    
    Provides complete control over transaction timing and content.
    
    Attributes:
        transactions: List of (time, node, operations) tuples
    """
    transactions: List[Tuple[LogicalTime, NodeId, List[Operation]]]


Traffic = Union[
    UniformTraffic,
    HotKeyTraffic,
    PairwiseTraffic,
    CrossPartitionTraffic,
    BurstTraffic,
    ScriptedTraffic,
]


# =============================================================================
# Assertion Primitives
# =============================================================================

@dataclass
class EventualConsistency:
    """
    All nodes agree on state within grace_period after last reconnect.
    
    This is the fundamental consistency property for partition-tolerant systems.
    
    Attributes:
        grace_period: Time allowed for convergence after reconnection
    """
    grace_period: LogicalTime = 100


@dataclass
class NoOrphanedTransactions:
    """
    Every valid transaction eventually commits.
    
    Ensures no transactions are lost due to partitions or conflicts.
    """
    pass


@dataclass
class NoConflictLoss:
    """
    When conflicts occur, at least one version survives.
    
    Ensures conflict resolution doesn't result in data loss.
    """
    pass


@dataclass
class ConservedValue:
    """
    Sum of all values for a key family remains constant.
    
    Useful for testing financial/accounting invariants.
    
    Attributes:
        key_prefix: Prefix for keys to check (e.g., "balance_")
    """
    key_prefix: str


@dataclass
class NoNegativeValues:
    """
    No key ever holds a negative numeric value.
    
    Useful for testing balance/inventory constraints.
    
    Attributes:
        key_prefix: Prefix for keys to check
    """
    key_prefix: str


@dataclass
class CausalOrdering:
    """
    If tx A depends on tx B, A is never committed without B.
    
    Ensures causal consistency is maintained.
    """
    pass


@dataclass
class ReconciliationBound:
    """
    Reconciliation completes within specified bounds.
    
    Useful for testing protocol efficiency.
    
    Attributes:
        max_messages: Maximum messages allowed for reconciliation
        max_time: Maximum time allowed for reconciliation
    """
    max_messages: Optional[int] = None
    max_time: Optional[LogicalTime] = None


@dataclass
class CustomAssertion:
    """
    User-defined predicate over event log.
    
    Allows arbitrary assertions for protocol-specific properties.
    
    Attributes:
        name: Name for reporting
        predicate: Function that takes event log and returns bool
    """
    name: str
    predicate: Callable[[List[Any]], bool]


Assertion = Union[
    EventualConsistency,
    NoOrphanedTransactions,
    NoConflictLoss,
    ConservedValue,
    NoNegativeValues,
    CausalOrdering,
    ReconciliationBound,
    CustomAssertion,
]


# =============================================================================
# Scenario Composition
# =============================================================================

@dataclass
class Scenario:
    """
    A complete test scenario combining partitions, traffic, and assertions.
    
    Scenarios are the primary way to define test cases for protocols.
    
    Attributes:
        name: Unique scenario name
        description: Human-readable description
        partitions: List of partition primitives
        traffic: List of traffic primitives
        assertions: List of assertion primitives
        world_overrides: Optional overrides for world config
    """
    name: str
    description: str
    partitions: List[Partition] = field(default_factory=list)
    traffic: List[Traffic] = field(default_factory=list)
    assertions: List[Assertion] = field(default_factory=list)
    world_overrides: Optional[Dict[str, Any]] = None
