# Changelog

All notable changes to the Offline DLT Simulator will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2025-12-07

### Added

- **Core Types** (`src/core/types.py`): Fundamental data structures
  - `Operation`: Represents read/write/delete operations on keys
  - `Transaction`: Groups operations with origin node and timestamp
  - `Message`: Inter-node communication with sender, recipient, payload
  - `Event`: Simulation events with type, time, target, and data
  - `LogEntry`: Immutable event log entries for metrics
  - `NetworkState`: Tracks connectivity between nodes
  - `PartitionEvent`: Records partition start/end events

- **World Configuration** (`src/core/world_config.py`): Network "physics"
  - `LatencyModel`: Instant, Uniform, and Normal latency distributions
  - `WorldConfig`: Configurable parameters (num_nodes, latency, message_loss_rate, etc.)
  - Preset factories: `EASY()`, `REALISTIC()`, `ADVERSARIAL()`

- **Scenario Primitives** (`src/core/scenario.py`): Test case definitions
  - Partition primitives: `Isolate`, `Split`, `Asymmetric`, `Churn`
  - Traffic primitives: `UniformTraffic`, `HotKeyTraffic`, `PairwiseTraffic`, `ScriptedTraffic`
  - Assertion primitives: `EventualConsistency`, `NoOrphanedTransactions`, `NoConflictLoss`, `ConservedValue`, `CustomAssertion`
  - `Scenario`: Combines partitions, traffic, and assertions

- **Protocol Interface** (`src/core/protocol.py`): Abstract base class
  - `ProtocolState`: Base class for protocol state
  - `Protocol`: Abstract class with `init`, `on_transaction`, `on_message`, `on_tick`, `on_reconnect`, `on_partition_detected`, and query methods

- **Event Loop** (`src/engine/event_loop.py`): Discrete-event simulation engine
  - Priority queue-based event scheduling using `heapq`
  - Deterministic event ordering by (time, event_type, sequence)
  - Methods: `schedule()`, `pop()`, `run_until()`, `run_all()`

- **Network Manager** (`src/engine/network.py`): Network simulation
  - Connectivity matrix for tracking reachable nodes
  - Message delivery with configurable latency, loss, and duplication
  - Partition handling: apply, start, end, with reconnection events
  - Broadcast and unicast message delivery

- **Traffic Generator** (`src/engine/traffic.py`): Transaction creation
  - Generates `TX_INJECT` events based on traffic primitives
  - Supports uniform, hot key, pairwise, and scripted traffic patterns

- **Simulator** (`src/engine/simulator.py`): Main orchestrator
  - Initializes all components and protocol instances
  - Runs event loop and dispatches events to appropriate handlers
  - Collects metrics and evaluates assertions
  - Returns `SimulationResult` with final states, metrics, and event log

- **Metrics Collector** (`src/metrics/collector.py`): Event logging
  - Append-only log of all simulation events
  - Typed log entry creation methods

- **Metrics Analyzer** (`src/metrics/analyzer.py`): Post-simulation analysis
  - `SimulationMetrics`: Computed metrics dataclass
  - `compute_metrics()`: Derives metrics from event log and final states
  - Metrics include: transaction counts, message counts, consistency, divergence, throughput

- **Assertions** (`src/metrics/assertions.py`): Property verification
  - `AssertionResult`: Result of assertion evaluation
  - `evaluate_assertions()`: Checks all assertions against simulation results
  - Evaluators for each assertion type

- **Naive Broadcast Protocol** (`src/protocols/naive_broadcast.py`): Reference implementation
  - Simple broadcast-on-create, apply-on-receive protocol
  - Demonstrates baseline behavior (fails with partitions)
  - Useful for comparison with partition-tolerant protocols

- **CRDT Protocol** (`src/protocols/example_crdt.py`): Reference implementation
  - Last-Writer-Wins Register with Lamport timestamps
  - Bidirectional sync on reconnection
  - Achieves eventual consistency even with partitions

- **Built-in Scenarios** (`scenarios/builtin.py`): 9 pre-defined test cases
  - `clean_partition_no_traffic`: Basic partition test
  - `partition_with_light_traffic`: Partition with moderate load
  - `partition_with_heavy_traffic`: Partition under stress
  - `staggered_rejoin`: Nodes rejoin at different times
  - `network_split`: Network divides into two halves
  - `hot_key_conflict`: Concurrent writes to same keys
  - `partial_mesh_offline`: Subset forms offline mesh
  - `cascading_reconnect`: Nodes rejoin during sync
  - `churn`: Nodes flapping online/offline

- **Test Suite** (`tests/`): 37 tests covering all components
  - `test_engine.py`: Event loop tests
  - `test_network.py`: Network manager tests
  - `test_protocols.py`: Protocol implementation tests
  - `test_scenarios.py`: Built-in scenario tests

- **Documentation**
  - `README.md`: Quick start guide and overview
  - `WHITEPAPER.md`: Comprehensive documentation for all skill levels
  - `CHANGELOG.md`: This file

### Technical Details

- **Python Version**: 3.10+
- **Dependencies**: pydantic>=2.0.0
- **Dev Dependencies**: pytest>=7.0.0, pytest-cov>=4.0.0, mypy>=1.0.0
- **Architecture**: Layered (World Config + Scenario + Protocol)
- **Execution Model**: Discrete-event simulation with logical time
- **Determinism**: Seeded randomness for reproducible results
