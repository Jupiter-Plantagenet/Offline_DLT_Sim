# Offline DLT Simulator: A Comprehensive Guide

## Building and Testing Distributed Ledger Protocols Under Network Partition Conditions

**Version 1.0 | December 2025**

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Understanding the Problem](#2-understanding-the-problem)
3. [How the Simulator Works](#3-how-the-simulator-works)
4. [Getting Started (Beginner Guide)](#4-getting-started-beginner-guide)
5. [Core Concepts Explained](#5-core-concepts-explained)
6. [Building Your First Protocol](#6-building-your-first-protocol)
7. [Advanced Protocol Development](#7-advanced-protocol-development)
8. [Scenario Design](#8-scenario-design)
9. [Metrics and Analysis](#9-metrics-and-analysis)
10. [Reference Implementations](#10-reference-implementations)
11. [Troubleshooting](#11-troubleshooting)
12. [Glossary](#12-glossary)

---

## 1. Introduction

### What is This Simulator?

The Offline DLT Simulator is a tool for testing how distributed ledger technology (DLT) protocols behave when parts of the network become disconnected. Think of it like a flight simulator for blockchain developers - it lets you test your protocol in challenging conditions without the risk and complexity of a real network.

### Who is This For?

**Purechain 2.0 Research Group**: 
    - Form intuition on how distributed systems work by experimenting with simple protocols
    - Test novel consensus mechanisms under controlled conditions
    - Validate protocol implementations before deployment.
    - Understand partition tolerance and the CAP theorem through hands-on experimentation

### Why Network Partitions Matter

In the real world, networks fail. Phones go offline, servers crash, and internet connections drop. A robust DLT protocol must handle these situations gracefully. This simulator lets you:

1. **Reproduce failures**: Create exact network conditions to test against
2. **Compare protocols**: See how different approaches handle the same scenario
3. **Find bugs**: Discover edge cases before they happen in production
4. **Measure performance**: Quantify how quickly protocols recover from partitions

---

## 2. Understanding the Problem

### The CAP Theorem

The CAP theorem states that a distributed system can only guarantee two of three properties:

- **Consistency**: All nodes see the same data at the same time
- **Availability**: Every request receives a response
- **Partition Tolerance**: The system continues operating despite network failures

Since network partitions are inevitable, real systems must choose between consistency and availability during failures.

### What Happens During a Partition?

Imagine a simple scenario:

```
Before Partition:
[Node A] <---> [Node B] <---> [Node C]
   All nodes can communicate

During Partition:
[Node A] <-X-> [Node B] <---> [Node C]
   Node A is isolated

After Partition Heals:
[Node A] <---> [Node B] <---> [Node C]
   All nodes can communicate again
```

During the partition:
- Node A might accept transactions that B and C don't know about
- B and C might accept transactions that A doesn't know about
- When the partition heals, these divergent states must be reconciled

### The Challenge

How do you design a protocol that:
1. Allows nodes to continue operating during partitions?
2. Ensures all nodes eventually agree on the same state?
3. Handles conflicting changes made during the partition?

This simulator helps you answer these questions.

---

## 3. How the Simulator Works

### Architecture Overview

The simulator has three main layers:

```
+----------------------------------------------------------+
|                    Simulation Runner                      |
|  Orchestrates everything: loads config, runs events,     |
|  collects metrics, evaluates assertions                  |
+----------------------------------------------------------+
                           |
         +-----------------+-----------------+
         |                 |                 |
    +---------+      +-----------+     +-----------+
    | World   |      | Scenario  |     | Protocol  |
    | Config  |      |           |     |           |
    +---------+      +-----------+     +-----------+
    | Network |      | Partitions|     | Your code |
    | physics |      | Traffic   |     | goes here |
    |         |      | Assertions|     |           |
    +---------+      +-----------+     +-----------+
```

### The Three Components

#### 1. World Configuration (The "Physics")

Controls how the simulated network behaves:
- **Latency**: How long messages take to arrive
- **Message Loss**: Probability of messages being dropped
- **Clock Skew**: Whether node clocks are synchronized

Think of this as the "difficulty setting" for your protocol.

#### 2. Scenario (What Happens)

Defines the test case:
- **Partitions**: When and how nodes get disconnected
- **Traffic**: What transactions are created and when
- **Assertions**: What properties must hold true

#### 3. Protocol (Your Code)

Implements how nodes behave:
- How they process transactions
- How they communicate with each other
- How they reconcile after partitions

### The Event Loop

The simulator uses discrete-event simulation:

1. Events are scheduled with timestamps
2. Events are processed in chronological order
3. Processing an event may generate new events
4. Simulation continues until no events remain or max time is reached

```python
# Simplified event loop
while events_remaining:
    event = get_next_event()  # Ordered by time
    new_events = handle(event)
    schedule(new_events)
```

---

## 4. Getting Started (Beginner Guide)

### Installation

```bash
# Navigate to the project directory
cd Offline_DLT_Sim

# Install the package
pip install -e ".[dev]"
```

### Your First Simulation

Create a file called `my_first_sim.py`:

```python
from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.protocols.naive_broadcast import NaiveBroadcastProtocol
from scenarios.builtin import SCENARIOS

# Create a simple simulation
result = Simulator(
    world_config=WorldConfig(num_nodes=5, max_time=200),
    scenario=SCENARIOS['clean_partition_no_traffic'],
    protocol_class=NaiveBroadcastProtocol,
    seed=42,  # For reproducibility
).run()

# Check the results
print(f"All assertions passed: {result.success}")
print(f"Nodes have consistent state: {result.metrics.final_consistency}")
print(f"Transactions created: {result.metrics.total_transactions_created}")
print(f"Messages sent: {result.metrics.total_messages_sent}")
```

Run it:

```bash
python my_first_sim.py
```

### Understanding the Output

```
All assertions passed: False
Nodes have consistent state: False
Transactions created: 6
Messages sent: 12
```

The Naive Broadcast protocol fails because it doesn't handle partitions correctly. This is expected! It demonstrates why we need more sophisticated protocols.

### Try a Better Protocol

Change the protocol to CRDT:

```python
from src.protocols.example_crdt import CRDTProtocol

result = Simulator(
    world_config=WorldConfig(num_nodes=5, max_time=200),
    scenario=SCENARIOS['clean_partition_no_traffic'],
    protocol_class=CRDTProtocol,  # Changed!
    seed=42,
).run()

print(f"All assertions passed: {result.success}")  # Now True!
```

---

## 5. Core Concepts Explained

### Transactions

A transaction is a request to change data:

```python
from src.core.types import Transaction, Operation

# Create a transaction that writes "hello" to key "greeting"
tx = Transaction.create(
    origin=0,              # Node 0 created this
    created_at=100,        # At time 100
    operations=[
        Operation("write", "greeting", b"hello"),
    ],
)
```

Operations can be:
- `write`: Set a key to a value
- `read`: Read a key's value
- `delete`: Remove a key

### Messages

Nodes communicate by sending messages:

```python
from src.core.types import Message

msg = Message.create(
    sender=0,
    recipient="broadcast",  # Send to all nodes
    msg_type="tx",          # Message type (protocol-defined)
    payload=b"...",         # Message content
    sent_at=100,
)
```

Recipients can be:
- A specific node ID (e.g., `1`)
- `"broadcast"` for all nodes

### Events

Everything in the simulation is an event:

| Event Type | Description |
|------------|-------------|
| `NODE_TICK` | Periodic heartbeat for a node |
| `MESSAGE_ARRIVE` | A message arrives at a node |
| `TX_INJECT` | A transaction is created at a node |
| `PARTITION_START` | Network partition begins |
| `PARTITION_END` | Network partition ends |

### Logical Time

The simulator uses logical time (integers) instead of real time:

- Time 0: Simulation starts
- Time 100: Partition ends
- Time 200: Simulation ends

This makes simulations deterministic and reproducible.

---

## 6. Building Your First Protocol

### The Protocol Interface

Every protocol must implement these methods:

```python
from src.core.protocol import Protocol, ProtocolState

class MyProtocol(Protocol):
    
    def init(self, node_id, config):
        """Called once when simulation starts."""
        return MyState(node_id=node_id)
    
    def on_transaction(self, state, tx, current_time):
        """Called when this node creates a transaction."""
        # Process the transaction
        # Return (new_state, messages_to_send)
        return state, []
    
    def on_message(self, state, msg, current_time):
        """Called when a message arrives."""
        # Process the message
        # Return (new_state, messages_to_send)
        return state, []
    
    def on_tick(self, state, current_time):
        """Called periodically (heartbeat)."""
        return state, []
    
    def on_reconnect(self, state, visible_peers, current_time):
        """Called when node comes back online."""
        return state, []
    
    def on_partition_detected(self, state, unreachable_peers, current_time):
        """Called when partition is detected."""
        return state, []
    
    def get_state_snapshot(self, state):
        """Return current key-value state."""
        return {}
    
    def get_committed_txs(self, state):
        """Return list of committed transaction IDs."""
        return []
    
    def get_pending_txs(self, state):
        """Return list of pending transaction IDs."""
        return []
```

### A Simple Example: Echo Protocol

Let's build a protocol that just echoes transactions:

```python
from dataclasses import dataclass, field
from typing import Dict, List, Set, Any, Tuple
import json

from src.core.protocol import Protocol, ProtocolState
from src.core.types import Message, Transaction, Key, LogicalTime, NodeId

@dataclass
class EchoState(ProtocolState):
    """State for our Echo protocol."""
    node_id: NodeId = 0
    kv_store: Dict[Key, bytes] = field(default_factory=dict)
    seen_txs: Set[str] = field(default_factory=set)
    data: Dict[str, Any] = field(default_factory=dict)


class EchoProtocol(Protocol):
    """
    Simple protocol that broadcasts all transactions.
    """
    
    def init(self, node_id: NodeId, config: dict) -> ProtocolState:
        return EchoState(node_id=node_id)
    
    def on_transaction(
        self, state: ProtocolState, tx: Transaction, current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        echo_state = state  # type: EchoState
        
        # Skip if we've seen this transaction
        if tx.id in echo_state.seen_txs:
            return echo_state, []
        
        # Mark as seen
        echo_state.seen_txs.add(tx.id)
        
        # Apply the transaction
        for op in tx.operations:
            if op.op_type == "write" and op.value:
                echo_state.kv_store[op.key] = op.value
            elif op.op_type == "delete":
                echo_state.kv_store.pop(op.key, None)
        
        # Broadcast to all other nodes
        msg = Message.create(
            sender=echo_state.node_id,
            recipient="broadcast",
            msg_type="tx",
            payload=json.dumps(tx.to_dict()).encode(),
            sent_at=current_time,
        )
        
        return echo_state, [msg]
    
    def on_message(
        self, state: ProtocolState, msg: Message, current_time: LogicalTime
    ) -> Tuple[ProtocolState, List[Message]]:
        echo_state = state  # type: EchoState
        
        if msg.msg_type == "tx":
            # Decode and apply the transaction
            data = json.loads(msg.payload.decode())
            tx_id = data["id"]
            
            if tx_id not in echo_state.seen_txs:
                echo_state.seen_txs.add(tx_id)
                
                for op_data in data["operations"]:
                    if op_data["op_type"] == "write" and op_data.get("value"):
                        echo_state.kv_store[op_data["key"]] = bytes.fromhex(op_data["value"])
        
        return echo_state, []
    
    def on_tick(self, state, current_time):
        return state, []
    
    def on_reconnect(self, state, visible_peers, current_time):
        return state, []
    
    def on_partition_detected(self, state, unreachable_peers, current_time):
        return state, []
    
    def get_state_snapshot(self, state):
        return state.kv_store.copy()
    
    def get_committed_txs(self, state):
        return list(state.seen_txs)
    
    def get_pending_txs(self, state):
        return []
```

### Testing Your Protocol

```python
from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.core.scenario import Scenario, ScriptedTraffic, EventualConsistency
from src.core.types import Operation

# Create a simple test scenario
scenario = Scenario(
    name="test_echo",
    description="Test the Echo protocol",
    partitions=[],  # No partitions
    traffic=[
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "key1", b"value1")]),
            (20, 1, [Operation("write", "key2", b"value2")]),
        ]),
    ],
    assertions=[EventualConsistency()],
)

result = Simulator(
    world_config=WorldConfig(num_nodes=3, max_time=100),
    scenario=scenario,
    protocol_class=EchoProtocol,
    seed=42,
).run()

print(f"Success: {result.success}")
```

---

## 7. Advanced Protocol Development

### Handling Partitions

The key challenge is reconciling state after a partition heals. Here are common strategies:

#### Strategy 1: Last-Writer-Wins (LWW)

Each write has a timestamp. The write with the highest timestamp wins.

```python
@dataclass
class LWWEntry:
    value: bytes
    timestamp: int
    node_id: int  # Tie-breaker

def merge(local: LWWEntry, remote: LWWEntry) -> LWWEntry:
    if remote.timestamp > local.timestamp:
        return remote
    if remote.timestamp == local.timestamp:
        if remote.node_id > local.node_id:
            return remote
    return local
```

**Pros**: Simple, always converges
**Cons**: May lose concurrent writes

#### Strategy 2: Multi-Value Register

Keep all concurrent values, let the application resolve.

```python
@dataclass
class MVEntry:
    values: List[Tuple[bytes, VectorClock]]

def merge(local: MVEntry, remote: MVEntry) -> MVEntry:
    # Keep all values that aren't dominated by another
    all_values = local.values + remote.values
    return MVEntry(values=keep_non_dominated(all_values))
```

**Pros**: No data loss
**Cons**: Application must handle conflicts

#### Strategy 3: Operation-Based CRDTs

Instead of merging values, merge operations.

```python
# G-Counter: Grow-only counter
@dataclass
class GCounter:
    counts: Dict[NodeId, int]  # Per-node counts

def increment(counter: GCounter, node_id: NodeId):
    counter.counts[node_id] = counter.counts.get(node_id, 0) + 1

def merge(a: GCounter, b: GCounter) -> GCounter:
    all_nodes = set(a.counts.keys()) | set(b.counts.keys())
    return GCounter({
        node: max(a.counts.get(node, 0), b.counts.get(node, 0))
        for node in all_nodes
    })

def value(counter: GCounter) -> int:
    return sum(counter.counts.values())
```

**Pros**: Mathematically guaranteed to converge
**Cons**: Limited to specific data structures

### Synchronization Patterns

#### Anti-Entropy

Periodically exchange state with random peers:

```python
def on_tick(self, state, current_time):
    if current_time % 100 == 0:  # Every 100 time units
        peer = random.choice(visible_peers)
        msg = create_sync_request(state)
        return state, [msg]
    return state, []
```

#### Merkle Trees

Efficiently find differences using hash trees:

```python
def compute_merkle_root(kv_store):
    # Hash all key-value pairs
    leaves = [hash(k + v) for k, v in sorted(kv_store.items())]
    # Build tree bottom-up
    while len(leaves) > 1:
        leaves = [hash(leaves[i] + leaves[i+1]) 
                  for i in range(0, len(leaves), 2)]
    return leaves[0] if leaves else hash(b"")
```

#### Vector Clocks

Track causality between events:

```python
@dataclass
class VectorClock:
    clock: Dict[NodeId, int]
    
    def increment(self, node_id):
        self.clock[node_id] = self.clock.get(node_id, 0) + 1
    
    def merge(self, other):
        all_nodes = set(self.clock.keys()) | set(other.clock.keys())
        return VectorClock({
            node: max(self.clock.get(node, 0), other.clock.get(node, 0))
            for node in all_nodes
        })
    
    def happens_before(self, other):
        return all(
            self.clock.get(n, 0) <= other.clock.get(n, 0)
            for n in self.clock
        ) and self.clock != other.clock
```

---

## 8. Scenario Design

### Partition Primitives

#### Isolate

Completely disconnect nodes from the network:

```python
from src.core.scenario import Isolate

partition = Isolate(
    nodes=[0, 1],      # Nodes to isolate
    start=0,           # When isolation begins
    end=100,           # When isolation ends
)
```

#### Split

Divide the network into two groups:

```python
from src.core.scenario import Split

partition = Split(
    group_a=[0, 1, 2],
    group_b=[3, 4, 5],
    start=0,
    end=100,
)
```

#### Churn

Nodes randomly go online/offline:

```python
from src.core.scenario import Churn

partition = Churn(
    nodes=[0, 1, 2],
    start=0,
    end=500,
    mean_online_duration=30,
    mean_offline_duration=20,
)
```

### Traffic Patterns

#### Uniform Traffic

Random transactions across random keys:

```python
from src.core.scenario import UniformTraffic

traffic = UniformTraffic(
    rate=0.5,          # Transactions per time unit
    start=0,
    end=100,
    key_space=50,      # Number of possible keys
)
```

#### Hot Key Traffic

Concentrate writes on specific keys (creates conflicts):

```python
from src.core.scenario import HotKeyTraffic

traffic = HotKeyTraffic(
    rate=0.5,
    start=0,
    end=100,
    hot_keys=["account_A", "account_B"],
)
```

#### Scripted Traffic

Exact control over transactions:

```python
from src.core.scenario import ScriptedTraffic
from src.core.types import Operation

traffic = ScriptedTraffic(transactions=[
    (10, 0, [Operation("write", "key1", b"value1")]),
    (20, 1, [Operation("write", "key2", b"value2")]),
    (30, 0, [Operation("write", "key1", b"updated")]),
])
```

### Assertions

#### Eventual Consistency

All nodes agree on state after partition heals:

```python
from src.core.scenario import EventualConsistency

assertion = EventualConsistency(grace_period=100)
```

#### No Orphaned Transactions

Every transaction eventually commits:

```python
from src.core.scenario import NoOrphanedTransactions

assertion = NoOrphanedTransactions()
```

#### Custom Assertions

Define your own:

```python
from src.core.scenario import CustomAssertion

def my_check(event_log):
    # Return True if assertion passes
    tx_count = sum(1 for e in event_log if e.event_type == "tx_created")
    return tx_count >= 5

assertion = CustomAssertion(
    name="MinimumTransactions",
    predicate=my_check,
)
```

### Complete Scenario Example

```python
from src.core.scenario import (
    Scenario, Split, UniformTraffic, HotKeyTraffic,
    EventualConsistency, NoConflictLoss
)

my_scenario = Scenario(
    name="partition_with_conflicts",
    description="Test conflict resolution during network split",
    partitions=[
        Split(
            group_a=[0, 1, 2],
            group_b=[3, 4, 5, 6, 7, 8, 9],
            start=50,
            end=200,
        ),
    ],
    traffic=[
        # Background traffic
        UniformTraffic(rate=0.2, start=0, end=300, key_space=20),
        # Conflict-inducing traffic during partition
        HotKeyTraffic(
            rate=0.5,
            start=50,
            end=200,
            hot_keys=["shared_counter", "shared_balance"],
        ),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
        NoConflictLoss(),
    ],
)
```

---

## 9. Metrics and Analysis

### Available Metrics

After running a simulation, you get detailed metrics:

```python
result = simulator.run()
m = result.metrics

# Basic counts
print(f"Transactions created: {m.total_transactions_created}")
print(f"Transactions committed: {m.total_transactions_committed}")
print(f"Messages sent: {m.total_messages_sent}")
print(f"Messages delivered: {m.total_messages_delivered}")
print(f"Messages dropped: {m.total_messages_dropped}")

# Consistency
print(f"Final consistency: {m.final_consistency}")
print(f"Max divergence: {m.state_divergence_max:.2%}")

# Reconciliation
print(f"Reconciliation times: {m.reconciliation_times}")
print(f"Reconciliation messages: {m.reconciliation_messages}")
```

### Event Log Analysis

The event log contains every event that occurred:

```python
for entry in result.event_log[:10]:
    print(f"[{entry['time']}] {entry['event_type']}: {entry['data']}")
```

Example output:
```
[0] node_init: {}
[10] tx_created: {'tx_id': 'abc123', 'ops': [...]}
[10] message_sent: {'msg_id': 'def456', 'to': 'broadcast'}
[11] message_delivered: {'msg_id': 'def456', 'from': 0}
[100] partition_end: {'type': 'isolate', 'nodes': [0, 1]}
[100] reconnect: {'visible_peers': [2, 3, 4, 5, 6, 7, 8, 9]}
```

### Comparing Protocols

```python
from src.core.world_config import WorldConfig
from src.protocols.naive_broadcast import NaiveBroadcastProtocol
from src.protocols.example_crdt import CRDTProtocol
from scenarios.builtin import SCENARIOS

config = WorldConfig(num_nodes=10, max_time=500)
scenario = SCENARIOS['network_split']

protocols = [
    ("Naive Broadcast", NaiveBroadcastProtocol),
    ("CRDT", CRDTProtocol),
]

for name, protocol_class in protocols:
    result = Simulator(config, scenario, protocol_class, seed=42).run()
    print(f"\n{name}:")
    print(f"  Consistency: {result.metrics.final_consistency}")
    print(f"  Messages: {result.metrics.total_messages_sent}")
```

---

## 10. Reference Implementations

### Naive Broadcast Protocol

**Location**: `src/protocols/naive_broadcast.py`

**How it works**:
1. When a transaction is created, broadcast it to all nodes
2. When a message is received, apply the transaction
3. No special handling for partitions

**Limitations**:
- Nodes that were offline miss transactions
- No conflict resolution
- Will fail consistency checks with partitions

**Use for**: Understanding the baseline behavior and why more sophisticated protocols are needed.

### CRDT Protocol

**Location**: `src/protocols/example_crdt.py`

**How it works**:
1. Uses Last-Writer-Wins registers with Lamport timestamps
2. On reconnection, broadcasts current state to all peers
3. Merges incoming state using LWW semantics

**Key features**:
- Guaranteed eventual consistency
- No coordination required during partitions
- Automatic conflict resolution

**Use for**: A working example of partition-tolerant protocol design.

---

## 11. Troubleshooting

### Common Issues

#### "Nodes don't achieve consistency"

**Possible causes**:
1. Protocol doesn't sync on reconnection
2. Sync messages aren't being processed correctly
3. Max simulation time is too short

**Debug steps**:
```python
# Check if reconnect events are happening
reconnects = [e for e in result.event_log 
              if e['event_type'] == 'reconnect']
print(f"Reconnect events: {len(reconnects)}")

# Check final states
for node_id, state in result.final_states.items():
    print(f"Node {node_id}: {len(state)} keys")
```

#### "Messages aren't being delivered"

**Possible causes**:
1. Nodes are partitioned
2. High message loss rate in config
3. Messages sent to wrong recipients

**Debug steps**:
```python
sent = [e for e in result.event_log if e['event_type'] == 'message_sent']
delivered = [e for e in result.event_log if e['event_type'] == 'message_delivered']
print(f"Sent: {len(sent)}, Delivered: {len(delivered)}")
```

#### "Simulation runs forever"

**Possible causes**:
1. Protocol generates infinite messages
2. Event loop has a cycle

**Fix**: Add a maximum message count or check for duplicate messages.

### Debugging Tips

1. **Use small simulations first**: Start with 3 nodes and short time
2. **Use deterministic seeds**: Always set `seed=` for reproducibility
3. **Print the event log**: See exactly what happened
4. **Step through manually**: Use `simulator.step()` to process one event at a time

```python
sim = Simulator(config, scenario, protocol_class, seed=42)
sim._initialize()

for i in range(20):
    event = sim.step()
    if event:
        print(f"[{event.time}] {event.event_type.name}")
    else:
        break
```

---

## 12. Glossary

| Term | Definition |
|------|------------|
| **Byzantine** | A node that may behave maliciously or unpredictably |
| **CAP Theorem** | States that distributed systems can only guarantee 2 of 3: Consistency, Availability, Partition tolerance |
| **Consensus** | Agreement among nodes about the state of the ledger |
| **CRDT** | Conflict-free Replicated Data Type - data structures that automatically merge |
| **DLT** | Distributed Ledger Technology - systems for recording transactions across multiple locations |
| **Eventual Consistency** | All nodes will eventually have the same state, given enough time |
| **FIFO** | First-In-First-Out - messages delivered in send order |
| **Lamport Clock** | A logical clock for ordering events in distributed systems |
| **Logical Time** | A counter-based time system independent of real-world clocks |
| **LWW** | Last-Writer-Wins - conflict resolution where the latest write wins |
| **Partition** | A network condition where some nodes cannot communicate with others |
| **Reconciliation** | The process of merging divergent states after a partition heals |
| **Transaction** | A request to change the state of the ledger |
| **Vector Clock** | A mechanism for tracking causality between events |

---

## Appendix A: Quick Reference

### Running a Simulation

```python
from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.protocols.example_crdt import CRDTProtocol
from scenarios.builtin import SCENARIOS

result = Simulator(
    world_config=WorldConfig(num_nodes=10, max_time=500),
    scenario=SCENARIOS['network_split'],
    protocol_class=CRDTProtocol,
    seed=42,
).run()
```

### World Config Presets

```python
# Easy mode
config = WorldConfig.EASY(num_nodes=10)

# Realistic mode
config = WorldConfig.REALISTIC(num_nodes=10)

# Adversarial mode
config = WorldConfig.ADVERSARIAL(num_nodes=10)
```

### Built-in Scenarios

- `clean_partition_no_traffic`
- `partition_with_light_traffic`
- `partition_with_heavy_traffic`
- `staggered_rejoin`
- `network_split`
- `hot_key_conflict`
- `partial_mesh_offline`
- `cascading_reconnect`
- `churn`

### Protocol Methods

| Method | When Called |
|--------|-------------|
| `init` | Simulation start |
| `on_transaction` | Node creates a transaction |
| `on_message` | Message arrives |
| `on_tick` | Periodic heartbeat |
| `on_reconnect` | Node comes back online |
| `on_partition_detected` | Partition detected |

---

## Appendix B: Example Experiments

### Experiment 1: Compare Protocols

```python
"""Compare how different protocols handle the same scenario."""

from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.protocols.naive_broadcast import NaiveBroadcastProtocol
from src.protocols.example_crdt import CRDTProtocol
from scenarios.builtin import SCENARIOS

config = WorldConfig(num_nodes=10, max_time=500)

for scenario_name in ['network_split', 'hot_key_conflict', 'churn']:
    print(f"\n=== {scenario_name} ===")
    scenario = SCENARIOS[scenario_name]
    
    for name, cls in [("Naive", NaiveBroadcastProtocol), ("CRDT", CRDTProtocol)]:
        result = Simulator(config, scenario, cls, seed=42).run()
        print(f"{name}: consistent={result.metrics.final_consistency}, "
              f"msgs={result.metrics.total_messages_sent}")
```

### Experiment 2: Parameter Sweep

```python
"""Test how partition duration affects reconciliation."""

from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.core.scenario import Scenario, Isolate, UniformTraffic, EventualConsistency
from src.protocols.example_crdt import CRDTProtocol

config = WorldConfig(num_nodes=10, max_time=1000)

for partition_duration in [50, 100, 200, 500]:
    scenario = Scenario(
        name=f"partition_{partition_duration}",
        description="Variable partition duration",
        partitions=[Isolate(nodes=[0, 1], start=100, end=100 + partition_duration)],
        traffic=[UniformTraffic(rate=0.3, start=0, end=800)],
        assertions=[EventualConsistency(grace_period=100)],
    )
    
    result = Simulator(config, scenario, CRDTProtocol, seed=42).run()
    print(f"Duration {partition_duration}: "
          f"reconciliation_time={result.metrics.reconciliation_times}")
```

### Experiment 3: Stress Test

```python
"""Test protocol under increasing load."""

from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.core.scenario import Scenario, Split, UniformTraffic, EventualConsistency
from src.protocols.example_crdt import CRDTProtocol

for num_nodes in [5, 10, 20, 50]:
    config = WorldConfig(num_nodes=num_nodes, max_time=500)
    
    half = num_nodes // 2
    scenario = Scenario(
        name=f"stress_{num_nodes}",
        description="Stress test",
        partitions=[Split(
            group_a=list(range(half)),
            group_b=list(range(half, num_nodes)),
            start=50, end=200
        )],
        traffic=[UniformTraffic(rate=0.5, start=0, end=400)],
        assertions=[EventualConsistency()],
    )
    
    result = Simulator(config, scenario, CRDTProtocol, seed=42).run()
    print(f"Nodes={num_nodes}: msgs={result.metrics.total_messages_sent}, "
          f"consistent={result.metrics.final_consistency}")
```

---

*This whitepaper is part of the Offline DLT Simulator project. For the latest version and updates, see the project repository.*
