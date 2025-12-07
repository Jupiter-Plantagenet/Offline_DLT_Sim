# Offline DLT Simulator

A discrete-event simulation environment for testing distributed ledger technology (DLT) protocols under network partition conditions.

## Overview

This simulator allows researchers and developers to test DLT protocols in a controlled environment where network partitions, message delays, and other real-world conditions can be precisely configured and reproduced.

### Key Features

- **Pluggable Protocols**: Implement your own DLT protocol using a simple interface
- **Configurable Network Conditions**: Control latency, message loss, partitions, and more
- **Built-in Scenarios**: Pre-defined test cases for common partition patterns
- **Comprehensive Metrics**: Detailed logging and analysis of protocol behavior
- **Deterministic Execution**: Reproducible results with seeded randomness

## Quick Start

### Installation

```bash
# Clone the repository
cd Offline_DLT_Sim

# Install dependencies
pip install -e ".[dev]"
```

### Basic Usage

```python
from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.protocols.naive_broadcast import NaiveBroadcastProtocol
from scenarios.builtin import SCENARIOS

# Run a simulation
result = Simulator(
    world_config=WorldConfig(num_nodes=10, max_time=500),
    scenario=SCENARIOS['clean_partition_no_traffic'],
    protocol_class=NaiveBroadcastProtocol,
    seed=42,
).run()

print(f"Success: {result.success}")
print(f"Final consistency: {result.metrics.final_consistency}")
print(f"Transactions created: {result.metrics.total_transactions_created}")
```

### Running Tests

```bash
pytest tests/ -v
```

## Architecture

The simulator follows a layered architecture:

```
┌─────────────────────────────────────────────────────────────┐
│                     Simulation Runner                        │
│  - Loads WorldConfig + Scenario + Protocol                  │
│  - Executes event loop                                      │
│  - Collects metrics                                         │
└─────────────────────────────────────────────────────────────┘
                            │
         ┌──────────────────┼──────────────────┐
         ▼                  ▼                  ▼
  ┌─────────────┐   ┌──────────────┐   ┌──────────────┐
  │ WorldConfig │   │   Scenario   │   │   Protocol   │
  │  (physics)  │   │(what happens)│   │ (node logic) │
  └─────────────┘   └──────────────┘   └──────────────┘
```

### Components

- **WorldConfig**: Network "physics" - latency, loss rates, partition modes
- **Scenario**: What happens - partitions, traffic patterns, assertions
- **Protocol**: Node behavior - how nodes process transactions and messages

## Creating Your Own Protocol

Implement the `Protocol` abstract base class:

```python
from src.core.protocol import Protocol, ProtocolState
from src.core.types import Transaction, Message, NodeId, LogicalTime

class MyProtocol(Protocol):
    def init(self, node_id: NodeId, config: dict) -> ProtocolState:
        """Initialize node state."""
        return MyProtocolState(node_id=node_id)
    
    def on_transaction(self, state, tx, current_time):
        """Handle a new transaction at this node."""
        # Process transaction, return (new_state, messages_to_send)
        pass
    
    def on_message(self, state, msg, current_time):
        """Handle a message from another node."""
        pass
    
    def on_tick(self, state, current_time):
        """Periodic heartbeat."""
        pass
    
    def on_reconnect(self, state, visible_peers, current_time):
        """Called when node comes back online."""
        pass
    
    def on_partition_detected(self, state, unreachable_peers, current_time):
        """Called when partition is detected."""
        pass
    
    def get_state_snapshot(self, state):
        """Return current key-value state."""
        pass
    
    def get_committed_txs(self, state):
        """Return committed transaction IDs."""
        pass
    
    def get_pending_txs(self, state):
        """Return pending transaction IDs."""
        pass
```

## Built-in Scenarios

| Scenario | Description |
|----------|-------------|
| `clean_partition_no_traffic` | 20% nodes offline, reconnect after 6 txs |
| `partition_with_light_traffic` | Partition with moderate traffic |
| `partition_with_heavy_traffic` | Partition with heavy traffic |
| `staggered_rejoin` | Nodes rejoin at different times |
| `network_split` | Network splits into two halves |
| `hot_key_conflict` | Concurrent writes to same keys |
| `partial_mesh_offline` | Subset forms offline mesh |
| `cascading_reconnect` | Nodes rejoin during sync |
| `churn` | Nodes flapping online/offline |

## World Configuration Presets

```python
from src.core.world_config import WorldConfig

# Easy mode - ideal conditions
config = WorldConfig.EASY(num_nodes=10)

# Realistic mode - network imperfections
config = WorldConfig.REALISTIC(num_nodes=10)

# Adversarial mode - harsh conditions
config = WorldConfig.ADVERSARIAL(num_nodes=10)
```

## How to Contribute (Simulator Development)

If you want to contribute to the **simulator itself** (not protocol code), please follow these guidelines:

### Contribution Process

1. **Fork the repository** and create a feature branch
2. **Make your changes** to the simulator engine, metrics, scenarios, etc.
3. **Document your changes** in the CHANGELOG (see below)
4. **Run all tests** to ensure nothing is broken: `python run_tests.py`
5. **Submit a pull request** with a clear description

### Changelog Requirements

All simulator changes **must** include a changelog entry. Create or update `CHANGELOG.md` with:

```markdown
## [Version] - YYYY-MM-DD

### Changed
- **Component**: Description of what was changed
  - Original behavior: [describe how it worked before]
  - New behavior: [describe how it works now]
  - Reason: [why this change was made]

### Added
- **Feature**: Description of new feature and its purpose

### Fixed
- **Bug**: Description of bug and how it was fixed
```

**Example:**

```markdown
## [1.1.0] - 2025-12-08

### Changed
- **NetworkManager.send_message**: Modified broadcast delivery order
  - Original: Messages delivered in arbitrary order
  - New: Messages delivered in node ID order for determinism
  - Reason: Ensures reproducible test results across runs

### Added
- **Churn partition primitive**: Nodes randomly go online/offline
  - Simulates unstable network conditions
  - Configurable mean online/offline durations
```

### Code Standards

- **Type hints**: All functions must have complete type annotations
- **Docstrings**: All public APIs must have docstrings
- **Tests**: New features require corresponding tests
- **Determinism**: Changes must not break reproducibility (seeded randomness)

### Areas Open for Contribution

- New partition primitives (e.g., `PartialConnectivity`, `LatencySpike`)
- New traffic patterns (e.g., `BurstTraffic`, `PeriodicTraffic`)
- New assertion types (e.g., `MaxLatency`, `MinThroughput`)
- Performance optimizations
- Visualization tools
- Additional metrics

## Documentation

- **README.md**: Quick start and overview (this file)
- **WHITEPAPER.md**: Comprehensive guide for all skill levels
- **CHANGELOG.md**: History of simulator changes

## License

MIT License
