# Product Requirements Document
## Offline DLT Simulator

| Field | Value |
|-------|-------|
| Version | 1.0 |
| Date | 2025-12-07 |
| Status | Draft |
| Author | Purechain 2.0 Research Group |

---

## 1. Executive Summary

This document specifies requirements for building a discrete-event simulation environment to test distributed ledger technology (DLT) protocols under network partition conditions. The simulator serves as a research tool for developing novel DLT protocols that operate reliably in offline and intermittently-connected scenarios.

The core design principle separates the simulation into two layers: **The World** (fixed infrastructure modeling network reality) and **The Protocol** (pluggable modules defining node behavior). This separation allows researchers to test different consensus mechanisms, data structures, and reconciliation strategies against identical network conditions.

---

## 2. Goals and Non-Goals

### 2.1 Goals

1. Provide a reproducible simulation environment for testing DLT protocols under partition conditions
2. Support pluggable protocol implementations without modifying core simulation code
3. Enable graduated complexity through configurable "world physics"
4. Capture comprehensive metrics for protocol analysis and comparison
5. Provide composable scenario primitives for systematic testing

### 2.2 Non-Goals

- Production-ready DLT implementation
- Real-time network simulation
- Cryptographic security validation
- Performance benchmarking at scale (>1000 nodes)

---

## 3. Architecture Overview

The simulator follows a layered architecture with clear separation of concerns:

```
┌────────────────────────────────────────────────────────────────┐
│                        Simulation Runner                        │
│  - Loads WorldConfig + Scenario + Protocol                     │
│  - Executes event loop                                         │
│  - Collects metrics                                            │
│  - Evaluates assertions                                        │
└────────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
   ┌─────────────┐    ┌──────────────┐    ┌──────────────┐
   │ WorldConfig │    │   Scenario   │    │   Protocol   │
   │ (physics)   │    │ (what happens)│   │ (node logic) │
   └─────────────┘    └──────────────┘    └──────────────┘
          │                   │                   │
          └───────────────────┼───────────────────┘
                              ▼
                    ┌──────────────────┐
                    │      World       │
                    │  ┌────────────┐  │
                    │  │ Event Loop │  │
                    │  └────────────┘  │
                    │  ┌────────────┐  │
                    │  │  Network   │  │
                    │  └────────────┘  │
                    │  ┌────────────┐  │
                    │  │   Nodes    │  │
                    │  └────────────┘  │
                    │  ┌────────────┐  │
                    │  │  Metrics   │  │
                    │  └────────────┘  │
                    └──────────────────┘
```

**Simulation Runner:** Orchestrates execution by loading WorldConfig, Scenario, and Protocol. Executes the event loop, collects metrics, and evaluates assertions.

**World:** Contains the Event Loop (priority queue processing), Network Layer (connectivity matrix, message delivery), Node Containers (inbox/outbox, protocol instances), and Metrics Collector (event logging, state snapshots).

**Protocol Layer:** Pluggable modules implementing the Protocol interface. The World calls protocol methods; protocols return new state and messages.

---

## 4. World Configuration (Physics)

World configuration controls the fundamental behavior of the simulation. These are "difficulty settings" that increase as protocols mature.

### 4.1 Configuration Parameters

| Parameter | Description |
|-----------|-------------|
| `num_nodes` | Number of nodes in simulation (default: 10) |
| `tick_rate` | How often nodes receive `on_tick()` calls (default: 1) |
| `max_time` | Simulation end time in logical units (default: 10000) |
| `delivery_mode` | Message ordering: `instant`, `fifo`, or `reordering` |
| `latency` | Latency model: `Instant()`, `Uniform(min,max)`, `Normal(mean,std)` |
| `message_loss_rate` | Probability of message drop (0.0 = reliable) |
| `duplicate_rate` | Probability of message duplication (0.0 = no dupes) |
| `partition_mode` | Partition type: `symmetric` or `asymmetric` |
| `clock_mode` | Clock synchronization: `synchronized` or `skewed` |
| `max_clock_skew` | Maximum clock drift (only if skewed) |
| `node_honesty` | Node behavior: `all_honest` or `byzantine_capable` |
| `reconnect_mode` | Reconnection awareness: `aware` or `unaware` |

### 4.2 Preset Configurations

Three preset configurations provide progressive difficulty levels:

**EASY:** Instant delivery, no message loss, symmetric partitions, synchronized clocks, all honest nodes, aware reconnection. Use for initial protocol development.

**REALISTIC:** FIFO delivery with `Uniform(1,5)` latency, 1% message loss, 0.1% duplicates, symmetric partitions, skewed clocks (max 10), all honest, aware reconnection. Use for protocol hardening.

**ADVERSARIAL:** Reordering delivery with `Normal(3,2)` latency, 5% message loss, 1% duplicates, asymmetric partitions, skewed clocks (max 50), byzantine capable, unaware reconnection. Use for security analysis.

### 4.3 WorldConfig Implementation

```python
@dataclass
class WorldConfig:
    # Scale
    num_nodes: int = 10
    
    # Time
    tick_rate: int = 1
    max_time: LogicalTime = 10000
    
    # Message delivery
    delivery_mode: Literal["instant", "fifo", "reordering"] = "fifo"
    latency: LatencyModel = Instant()
    message_loss_rate: float = 0.0
    duplicate_rate: float = 0.0
    
    # Partitions
    partition_mode: Literal["symmetric", "asymmetric"] = "symmetric"
    
    # Clocks
    clock_mode: Literal["synchronized", "skewed"] = "synchronized"
    max_clock_skew: int = 0
    
    # Node behavior
    node_honesty: Literal["all_honest", "byzantine_capable"] = "all_honest"
    
    # Reconnection
    reconnect_mode: Literal["aware", "unaware"] = "aware"
```

---

## 5. Core Data Structures

### 5.1 Transaction

Transactions represent state change requests. The World validates structure; the Protocol validates semantics.

| Field | Type and Description |
|-------|----------------------|
| `id` | `str` - Hash of transaction contents |
| `origin` | `NodeId` - Node that created the transaction |
| `created_at` | `LogicalTime` - Creation timestamp |
| `operations` | `List[Operation]` - Read/write/delete operations |
| `dependencies` | `List[str]` - Transaction IDs this depends on |
| `metadata` | `dict` - Extensible protocol-specific data |
| `signature` | `Optional[bytes]` - For byzantine scenarios |

```python
@dataclass
class Transaction:
    id: str
    origin: NodeId
    created_at: LogicalTime
    operations: List[Operation]
    dependencies: List[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    signature: Optional[bytes] = None
```

### 5.2 Operation

| Field | Type and Description |
|-------|----------------------|
| `op_type` | `Literal['read', 'write', 'delete']` |
| `key` | `str` - Key being operated on |
| `value` | `Optional[bytes]` - Value for write operations |

```python
@dataclass
class Operation:
    op_type: Literal["read", "write", "delete"]
    key: Key
    value: Optional[bytes] = None
```

### 5.3 Message

Messages enable inter-node communication. The World delivers messages without interpreting them.

| Field | Type and Description |
|-------|----------------------|
| `id` | `str` - Unique message identifier |
| `sender` | `NodeId` - Sending node |
| `recipient` | `NodeId` or `'broadcast'` - Target |
| `msg_type` | `str` - Protocol-defined message type |
| `payload` | `bytes` - Protocol-defined content |
| `sent_at` | `LogicalTime` - Send timestamp |

```python
@dataclass
class Message:
    id: str
    sender: NodeId
    recipient: Union[NodeId, Literal["broadcast"]]
    msg_type: str
    payload: bytes
    sent_at: LogicalTime
```

### 5.4 Event

| Field | Type and Description |
|-------|----------------------|
| `time` | `LogicalTime` - When event occurs |
| `event_type` | `EventType` - MESSAGE_ARRIVE, NODE_TICK, PARTITION_START, PARTITION_END, TX_INJECT, ASSERTION_CHECK |
| `target` | `Optional[NodeId]` - Target node if applicable |
| `data` | `Any` - Event-specific data |

```python
@dataclass
class Event:
    time: LogicalTime
    event_type: EventType
    target: Optional[NodeId]
    data: Any

class EventType(Enum):
    MESSAGE_ARRIVE = auto()
    NODE_TICK = auto()
    PARTITION_START = auto()
    PARTITION_END = auto()
    TX_INJECT = auto()
    ASSERTION_CHECK = auto()
```

### 5.5 Network State

```python
@dataclass
class NetworkState:
    # Connectivity: connectivity[a][b] = True means a can send to b
    connectivity: Dict[NodeId, Dict[NodeId, bool]]
    
    # Pending messages: messages in flight, scheduled for delivery
    in_flight: List[Tuple[LogicalTime, Message]]
    
    # Partition history for analysis
    partition_log: List[PartitionEvent]
```

---

## 6. Scenario Definition

Scenarios compose three types of primitives: partitions, traffic, and assertions. This composable design allows building complex test cases from simple building blocks.

### 6.1 Partition Primitives

| Primitive | Description |
|-----------|-------------|
| `Isolate(nodes, start, end)` | Disconnect specified nodes from everyone |
| `Split(group_a, group_b, start, end)` | Create two cliques that cannot communicate |
| `PartialMesh(mesh_nodes, start, end)` | Subset can reach each other but not the rest |
| `Asymmetric(sender, receiver, start, end)` | A can send to B, but B cannot send to A |
| `Churn(nodes, start, end, mean_online, mean_offline)` | Nodes flap online/offline randomly |
| `StaggeredRejoin(nodes, partition_start, rejoin_times)` | Nodes rejoin at different specified times |

```python
@dataclass
class Isolate:
    """Disconnect nodes from everyone."""
    nodes: List[NodeId]
    start: LogicalTime
    end: LogicalTime

@dataclass
class Split:
    """Create two cliques that can't communicate."""
    group_a: List[NodeId]
    group_b: List[NodeId]
    start: LogicalTime
    end: LogicalTime

@dataclass
class PartialMesh:
    """A subset of nodes can reach each other but not the rest."""
    mesh_nodes: List[NodeId]
    start: LogicalTime
    end: LogicalTime

@dataclass
class Asymmetric:
    """A can send to B, but B cannot send to A."""
    sender: NodeId
    receiver: NodeId
    start: LogicalTime
    end: LogicalTime

@dataclass
class Churn:
    """Nodes flap online/offline randomly."""
    nodes: List[NodeId]
    start: LogicalTime
    end: LogicalTime
    mean_online_duration: int
    mean_offline_duration: int

@dataclass
class StaggeredRejoin:
    """Nodes rejoin at different times after partition."""
    nodes: List[NodeId]
    partition_start: LogicalTime
    rejoin_times: Dict[NodeId, LogicalTime]

Partition = Union[Isolate, Split, PartialMesh, Asymmetric, Churn, StaggeredRejoin]
```

### 6.2 Traffic Primitives

| Primitive | Description |
|-----------|-------------|
| `UniformTraffic(rate, start, end, key_space, origin_nodes)` | Random transactions across random keys |
| `HotKeyTraffic(rate, start, end, hot_keys, origin_nodes)` | Transactions concentrated on specific keys |
| `PairwiseTraffic(pairs, rate, start, end)` | Transactions only between specific node pairs |
| `CrossPartitionTraffic(offline, online, rate, start, end)` | Offline nodes transact with online nodes |
| `BurstTraffic(count, at, key_space, origin_nodes)` | Sudden spike of transactions |
| `ScriptedTraffic(transactions)` | Exact sequence of transactions, fully specified |

```python
@dataclass
class UniformTraffic:
    """Random transactions, random keys, random senders."""
    rate: float
    start: LogicalTime
    end: LogicalTime
    key_space: int = 100
    origin_nodes: Optional[List[NodeId]] = None

@dataclass
class HotKeyTraffic:
    """Transactions concentrated on specific keys."""
    rate: float
    start: LogicalTime
    end: LogicalTime
    hot_keys: List[Key]
    origin_nodes: Optional[List[NodeId]] = None

@dataclass
class PairwiseTraffic:
    """Transactions only between specific node pairs."""
    pairs: List[Tuple[NodeId, NodeId]]
    rate: float
    start: LogicalTime
    end: LogicalTime

@dataclass
class CrossPartitionTraffic:
    """Offline nodes try to transact with online nodes."""
    offline_nodes: List[NodeId]
    online_nodes: List[NodeId]
    rate: float
    start: LogicalTime
    end: LogicalTime

@dataclass
class BurstTraffic:
    """Sudden spike of transactions."""
    count: int
    at: LogicalTime
    key_space: int = 100
    origin_nodes: Optional[List[NodeId]] = None

@dataclass
class ScriptedTraffic:
    """Exact sequence of transactions, fully specified."""
    transactions: List[Tuple[LogicalTime, NodeId, List[Operation]]]

Traffic = Union[UniformTraffic, HotKeyTraffic, PairwiseTraffic,
                CrossPartitionTraffic, BurstTraffic, ScriptedTraffic]
```

### 6.3 Assertion Primitives

| Primitive | Description |
|-----------|-------------|
| `EventualConsistency(grace_period)` | All nodes agree on state within grace_period after reconnect |
| `NoOrphanedTransactions()` | Every valid transaction eventually commits |
| `NoConflictLoss()` | When conflicts occur, at least one version survives |
| `ConservedValue(key_prefix)` | Sum of values for key family remains constant |
| `NoNegativeValues(key_prefix)` | No key ever holds negative numeric value |
| `CausalOrdering()` | If tx A depends on tx B, A never commits without B |
| `ReconciliationBound(max_messages, max_time)` | Reconciliation completes within bounds |
| `CustomAssertion(name, predicate)` | User-defined predicate over event log |

```python
@dataclass
class EventualConsistency:
    """All nodes agree on state within grace_period after last reconnect."""
    grace_period: LogicalTime = 100

@dataclass
class NoOrphanedTransactions:
    """Every valid transaction eventually commits."""
    pass

@dataclass
class NoConflictLoss:
    """When conflicts occur, at least one version survives."""
    pass

@dataclass
class ConservedValue:
    """Sum of all values for a key family remains constant."""
    key_prefix: str

@dataclass
class NoNegativeValues:
    """No key ever holds a negative numeric value."""
    key_prefix: str

@dataclass
class CausalOrdering:
    """If tx A depends on tx B, A is never committed without B."""
    pass

@dataclass
class ReconciliationBound:
    """Reconciliation completes within max_messages or max_time."""
    max_messages: Optional[int] = None
    max_time: Optional[LogicalTime] = None

@dataclass
class CustomAssertion:
    """User-defined predicate over event log."""
    name: str
    predicate: Callable[[EventLog], bool]

Assertion = Union[EventualConsistency, NoOrphanedTransactions, NoConflictLoss,
                  ConservedValue, NoNegativeValues, CausalOrdering,
                  ReconciliationBound, CustomAssertion]
```

### 6.4 Scenario Composition

```python
@dataclass
class Scenario:
    name: str
    description: str
    partitions: List[Partition] = field(default_factory=list)
    traffic: List[Traffic] = field(default_factory=list)
    assertions: List[Assertion] = field(default_factory=list)
    
    # Optional overrides for world config (scenario-specific)
    world_overrides: Optional[Dict[str, Any]] = None
```

---

## 7. Protocol Interface

All DLT protocols must implement the Protocol abstract base class. The World calls these methods; protocols return new state and messages to send. Protocols never directly modify World state.

### 7.1 Required Methods

| Method | Description |
|--------|-------------|
| `init(node_id, config) -> ProtocolState` | Initialize node state at simulation start |
| `on_transaction(state, tx, time) -> (State, Messages)` | Handle new transaction originated at this node |
| `on_message(state, msg, time) -> (State, Messages)` | Handle message from another node |
| `on_tick(state, time) -> (State, Messages)` | Periodic heartbeat for timeouts, view changes, etc. |
| `on_reconnect(state, peers, time) -> (State, Messages)` | Called when node comes back online (if aware mode) |
| `on_partition_detected(state, unreachable, time) -> (State, Messages)` | Called when partition detected (if aware mode) |

### 7.2 Query Methods

| Method | Description |
|--------|-------------|
| `get_state_snapshot(state) -> Dict[Key, bytes]` | Return current key-value state for consistency checks |
| `get_committed_txs(state) -> List[str]` | Return IDs of committed transactions |
| `get_pending_txs(state) -> List[str]` | Return IDs of pending/uncommitted transactions |

### 7.3 Protocol Implementation

```python
class Protocol(ABC):
    """
    Base class for all DLT protocols.
    
    The World calls these methods. The Protocol returns
    new state and messages to send. The Protocol never
    directly modifies World state.
    """
    
    @abstractmethod
    def init(self, node_id: NodeId, config: dict) -> ProtocolState:
        """Initialize node state at simulation start."""
        pass
    
    @abstractmethod
    def on_transaction(
        self,
        state: ProtocolState,
        tx: Transaction,
        current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        """Handle a new transaction originated at this node."""
        pass
    
    @abstractmethod
    def on_message(
        self,
        state: ProtocolState,
        msg: Message,
        current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        """Handle a message from another node."""
        pass
    
    @abstractmethod
    def on_tick(
        self,
        state: ProtocolState,
        current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        """Periodic heartbeat for timeouts, view changes, etc."""
        pass
    
    @abstractmethod
    def on_reconnect(
        self,
        state: ProtocolState,
        visible_peers: List[NodeId],
        current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        """Called when node comes back online (if reconnect_mode='aware')."""
        pass
    
    @abstractmethod
    def on_partition_detected(
        self,
        state: ProtocolState,
        unreachable_peers: List[NodeId],
        current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        """Called when node detects it's partitioned (if reconnect_mode='aware')."""
        pass
    
    # Query interface for metrics
    
    @abstractmethod
    def get_state_snapshot(self, state: ProtocolState) -> Dict[Key, bytes]:
        """Return current key-value state for consistency checks."""
        pass
    
    @abstractmethod
    def get_committed_txs(self, state: ProtocolState) -> List[str]:
        """Return IDs of committed transactions."""
        pass
    
    @abstractmethod
    def get_pending_txs(self, state: ProtocolState) -> List[str]:
        """Return IDs of pending/uncommitted transactions."""
        pass
```

---

## 8. Metrics and Logging

### 8.1 Event Log

Every simulation produces an append-only event log with entries containing: time (LogicalTime), event_type (str), node (Optional[NodeId]), and data (dict).

```python
@dataclass
class LogEntry:
    time: LogicalTime
    event_type: str
    node: Optional[NodeId]
    data: dict
```

Example log entries:

```json
{"time": 0, "event_type": "node_init", "node": 0, "data": {}}
{"time": 5, "event_type": "tx_created", "node": 2, "data": {"tx_id": "abc123", "ops": [...]}}
{"time": 5, "event_type": "message_sent", "node": 2, "data": {"msg_id": "...", "to": "broadcast"}}
{"time": 7, "event_type": "message_delivered", "node": 3, "data": {"msg_id": "..."}}
{"time": 10, "event_type": "partition_start", "node": null, "data": {"type": "isolate", "nodes": [0,1]}}
{"time": 100, "event_type": "partition_end", "node": null, "data": {"nodes": [0,1]}}
{"time": 105, "event_type": "reconnect", "node": 0, "data": {"visible_peers": [2,3,4,5,6,7,8,9]}}
```

### 8.2 Computed Metrics

| Metric Category | Specific Metrics |
|-----------------|------------------|
| Basic Counts | `total_transactions_created`, `total_transactions_committed`, `total_messages_sent`, `total_messages_delivered`, `total_messages_dropped` |
| Consistency | `final_consistency` (bool), `consistency_timeline`, `state_divergence_max` |
| Conflicts | `write_write_conflicts`, `read_write_conflicts`, `dependency_conflicts` |
| Performance | `reconciliation_times` (list), `reconciliation_messages` (list), `throughput_timeline` |
| Partition-Specific | `offline_transactions_created`, `offline_transactions_committed`, `offline_transactions_orphaned` |
| Assertions | `assertion_results` (Dict[str, bool]) |

```python
@dataclass
class SimulationMetrics:
    # Basic counts
    total_transactions_created: int
    total_transactions_committed: int
    total_messages_sent: int
    total_messages_delivered: int
    total_messages_dropped: int
    
    # Consistency
    final_consistency: bool
    consistency_timeline: List[Tuple[LogicalTime, bool]]
    state_divergence_max: float
    
    # Conflicts
    write_write_conflicts: int
    read_write_conflicts: int
    dependency_conflicts: int
    
    # Performance
    reconciliation_times: List[int]
    reconciliation_messages: List[int]
    throughput_timeline: List[Tuple[LogicalTime, float]]
    
    # Partition-specific
    offline_transactions_created: int
    offline_transactions_committed: int
    offline_transactions_orphaned: int
    
    # Assertion results
    assertion_results: Dict[str, bool]
```

---

## 9. Built-in Scenarios

The simulator includes pre-defined scenarios for common test cases.

### 9.1 Basic Partition Scenarios

**clean_partition_no_traffic:** 20% nodes offline, reconnect after 6 transactions, no main network activity. Tests basic reconciliation.

**partition_with_light_traffic:** 20% offline, 6 offline txs, 12 online txs. Tests reconciliation with moderate divergence.

**partition_with_heavy_traffic:** 20% offline, 6 offline txs, 100-500 online txs. Tests reconciliation under load.

**staggered_rejoin:** 20% offline, rejoin at different times. Tests cascading synchronization.

### 9.2 Advanced Scenarios

**network_split:** Network splits into two equal halves. Tests symmetric partition handling.

**hot_key_conflict:** Partitioned nodes write to same keys. Tests conflict detection and resolution.

**partial_mesh_offline:** 3 nodes form offline mesh, rest online. Tests partial connectivity scenarios.

**cascading_reconnect:** Nodes rejoin while others are mid-sync. Tests concurrent reconciliation.

**churn:** Nodes flapping online/offline randomly. Tests protocol stability under instability.

### 9.3 Scenario Implementations

```python
SCENARIOS = {
    "clean_partition_no_traffic": Scenario(
        name="clean_partition_no_traffic",
        description="20% nodes offline, reconnect after 6 txs, no main network activity",
        partitions=[Isolate(nodes=[0, 1], start=0, end=100)],
        traffic=[ScriptedTraffic([
            (10, 0, [Operation("write", "k1", b"v1")]),
            (20, 0, [Operation("write", "k2", b"v2")]),
            (30, 1, [Operation("write", "k3", b"v3")]),
            (40, 1, [Operation("write", "k4", b"v4")]),
            (50, 0, [Operation("write", "k5", b"v5")]),
            (60, 1, [Operation("write", "k6", b"v6")]),
        ])],
        assertions=[EventualConsistency(grace_period=50)]
    ),
    
    "network_split": Scenario(
        name="network_split",
        description="Network splits into two equal halves",
        partitions=[Split(group_a=[0,1,2,3,4], group_b=[5,6,7,8,9], start=0, end=100)],
        traffic=[UniformTraffic(rate=0.5, start=0, end=150)],
        assertions=[EventualConsistency(), NoConflictLoss()]
    ),
    
    "hot_key_conflict": Scenario(
        name="hot_key_conflict",
        description="Partitioned nodes write to same keys",
        partitions=[Split(group_a=[0,1], group_b=[2,3,4,5,6,7,8,9], start=0, end=100)],
        traffic=[HotKeyTraffic(rate=0.5, start=0, end=100, hot_keys=["account_A", "account_B"])],
        assertions=[EventualConsistency(), NoConflictLoss()]
    ),
    
    "churn": Scenario(
        name="churn",
        description="Nodes flapping online/offline randomly",
        partitions=[Churn(
            nodes=[0, 1, 2],
            start=0, end=500,
            mean_online_duration=30,
            mean_offline_duration=20
        )],
        traffic=[UniformTraffic(rate=0.3, start=0, end=500)],
        assertions=[EventualConsistency(grace_period=100)]
    ),
}
```

---

## 10. Simulator API

### 10.1 Simulator Class

| Method | Description |
|--------|-------------|
| `__init__(world_config, scenario, protocol_class, protocol_config, seed)` | Initialize simulator with configuration |
| `run() -> SimulationResult` | Execute full simulation, return results |
| `run_until(time) -> None` | Run until specified time (for debugging) |
| `step() -> Optional[Event]` | Execute single event, return it |
| `get_node_state(node_id) -> ProtocolState` | Inspect node state mid-simulation |
| `inject_event(event) -> None` | Manually inject event for testing |

### 10.2 SimulationResult

| Field | Description |
|-------|-------------|
| `success` | `bool` - All assertions passed |
| `metrics` | `SimulationMetrics` - Computed metrics |
| `event_log` | `List[LogEntry]` - Complete event history |
| `final_states` | `Dict[NodeId, Dict[Key, bytes]]` - Final node states |
| `assertion_details` | `Dict[str, AssertionResult]` - Per-assertion results |

```python
class Simulator:
    def __init__(
        self,
        world_config: WorldConfig,
        scenario: Scenario,
        protocol_class: Type[Protocol],
        protocol_config: dict = None,
        seed: int = None
    ):
        ...
    
    def run(self) -> SimulationResult:
        """Execute full simulation, return results."""
        ...
    
    def run_until(self, time: LogicalTime) -> None:
        """Run until specified time, for debugging."""
        ...
    
    def step(self) -> Optional[Event]:
        """Execute single event, return it. None if simulation complete."""
        ...
    
    def get_node_state(self, node_id: NodeId) -> ProtocolState:
        """Inspect node state mid-simulation."""
        ...
    
    def inject_event(self, event: Event) -> None:
        """Manually inject event, for testing."""
        ...

@dataclass
class SimulationResult:
    success: bool
    metrics: SimulationMetrics
    event_log: List[LogEntry]
    final_states: Dict[NodeId, Dict[Key, bytes]]
    assertion_details: Dict[str, AssertionResult]
```

---

## 11. Project Structure

```
offline-dlt-sim/
├── README.md
├── pyproject.toml
├── src/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── types.py          # Transaction, Message, Event, etc.
│   │   ├── world_config.py   # WorldConfig + presets
│   │   ├── scenario.py       # Partition, Traffic, Assertion types
│   │   └── protocol.py       # Protocol ABC
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── simulator.py      # Main Simulator class
│   │   ├── event_loop.py     # Event queue + dispatch
│   │   ├── network.py        # Connectivity, message delivery
│   │   └── traffic.py        # Traffic generators
│   ├── metrics/
│   │   ├── __init__.py
│   │   ├── collector.py      # Event logging
│   │   ├── analyzer.py       # Compute SimulationMetrics
│   │   └── assertions.py     # Assertion evaluators
│   └── protocols/
│       ├── __init__.py
│       ├── naive_broadcast.py   # Simplest possible protocol
│       └── example_blockchain.py # Simple blockchain for reference
├── scenarios/
│   ├── builtin.py            # SCENARIOS dict
│   └── custom/               # User-defined scenarios
├── tests/
│   ├── test_engine.py
│   ├── test_network.py
│   └── test_protocols.py
└── notebooks/
    └── analysis.ipynb        # For exploring results
```

---

## 12. Implementation Requirements

### 12.1 Technical Stack

1. Python 3.10+ with type hints throughout
2. `dataclasses` for all data structures
3. `heapq` for priority queue (event loop)
4. `pydantic` or plain YAML for scenario configs
5. `pytest` for testing
6. JSON logging for event traces

### 12.2 Quality Requirements

1. 100% type coverage with mypy strict mode
2. Minimum 80% test coverage
3. Comprehensive docstrings for all public APIs
4. No external dependencies beyond standard library + pytest + pydantic
5. Deterministic execution with seeded randomness

### 12.3 Documentation Requirements

1. README with quick-start guide
2. Architecture overview with diagrams
3. API reference for all public classes and methods
4. Tutorial: Creating your first protocol
5. Tutorial: Designing custom scenarios
6. Glossary of terms for non-technical readers

---

## 13. Testing Strategy

### 13.1 Unit Tests

- Event loop correctly orders and dispatches events
- Network layer respects connectivity matrix
- Traffic generators produce correct transaction patterns
- Partition primitives correctly modify connectivity
- Metrics collector captures all events

### 13.2 Integration Tests

- NaiveBroadcastProtocol achieves consistency without partitions
- NaiveBroadcastProtocol fails consistency with partitions (expected)
- All built-in scenarios execute without errors
- Assertions correctly detect violations

### 13.3 Property Tests

- Deterministic execution: same seed produces identical results
- Message conservation: sent messages equal delivered + dropped
- Time monotonicity: events never processed out of order

---

## 14. Acceptance Criteria

The simulator is complete when:

1. All WorldConfig presets (EASY, REALISTIC, ADVERSARIAL) function correctly
2. All partition primitives can be instantiated and execute
3. All traffic primitives generate correct transaction patterns
4. All assertion primitives evaluate correctly
5. NaiveBroadcastProtocol demonstrates the Protocol interface
6. All nine built-in scenarios execute and produce meaningful metrics
7. Documentation enables a new user to create a custom protocol within 2 hours
8. All tests pass with 80%+ coverage

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| DLT | Distributed Ledger Technology - a digital system for recording transactions across multiple locations |
| Partition | A network condition where some nodes cannot communicate with others |
| Reconciliation | The process of merging divergent states after a partition heals |
| Consensus | Agreement among nodes about the state of the ledger |
| Byzantine | A node that may behave maliciously or unpredictably |
| Logical Time | A counter-based time system independent of real-world clocks |
| FIFO | First-In-First-Out - messages delivered in send order |
| Transaction | A request to change the state of the ledger |
| Conflict | When two transactions make incompatible changes to the same data |

---

## Appendix B: Example Usage

### Basic Simulation

```python
from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.scenarios.builtin import SCENARIOS
from src.protocols.naive_broadcast import NaiveBroadcastProtocol

result = Simulator(
    world_config=WorldConfig.EASY,
    scenario=SCENARIOS['clean_partition_no_traffic'],
    protocol_class=NaiveBroadcastProtocol,
).run()

print(f'Success: {result.success}')
print(f'Reconciliation time: {result.metrics.reconciliation_times}')
```

### Parameter Sweep

```python
for traffic_rate in [0.1, 0.5, 1.0, 2.0]:
    scenario = Scenario(
        name=f'sweep_{traffic_rate}',
        partitions=[Isolate(nodes=[0,1], start=0, end=100)],
        traffic=[UniformTraffic(rate=traffic_rate, start=0, end=100)],
        assertions=[EventualConsistency()]
    )
    result = Simulator(WorldConfig.EASY, scenario, MyProtocol).run()
    print(f'Rate {traffic_rate}: {result.success}')
```

### Graduating Difficulty

```python
for difficulty in [WorldConfig.EASY, WorldConfig.REALISTIC, WorldConfig.ADVERSARIAL]:
    result = Simulator(difficulty, SCENARIOS["network_split"], MyProtocol).run()
    print(f"{difficulty}: {result.success}")
```