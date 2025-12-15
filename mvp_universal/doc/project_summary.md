# Offline State Machine: Project Summary

## Vision

Build a **Hardware-Anchored Event Lattice** - a universal offline-first distributed ledger that works without internet connectivity. This system enables secure, verifiable operations in disconnected environments through cryptographic guarantees and simulated Trusted Execution Environments (TEEs).

## The Problem

Traditional blockchains require:
- Constant network connectivity for consensus
- Global agreement before transactions are "final"
- All nodes online to maintain consistency

This fails in:
- Remote villages without internet
- Military operations with radio silence
- Disaster scenarios with infrastructure damage
- Developing regions with intermittent connectivity

## Our Solution: Hardware-Anchored Event Lattice

### Core Principles

1. **No Global Consensus Required**
   - Every user/entity maintains their own append-only chain
   - Chains form a DAG (Directed Acyclic Graph)
   - No need for miners or validators

2. **Hardware Root of Trust**
   - Simulated TEE (Trusted Execution Environment) on each device
   - Monotonic counter prevents history rewriting
   - Private keys never leave the secure enclave

3. **Causal Linking via Reference Hashes**
   - Blocks can reference other users' blocks
   - Creates cryptographic proof of acknowledgement
   - Enables multi-party workflows without a central server

4. **Eventual Consistency via "Mules"**
   - Physical devices carry data between disconnected groups
   - Chains merge without conflict (each user's chain is independent)
   - State machines interpret accumulated events to derive current state

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER                        │
│  Military Orders | Voting | Supply Chain | Documents        │
├─────────────────────────────────────────────────────────────┤
│                  STATE ENGINE (VM)                          │
│  apply_military_logic() | apply_voting_logic() | etc.       │
├─────────────────────────────────────────────────────────────┤
│                    EVENT SCHEMA                             │
│  EventBlock { author, sequence, prev_hash, reference_hash } │
├─────────────────────────────────────────────────────────────┤
│                   TEE ANCHOR                                │
│  HardwareAnchor { sign(), monotonic_counter, private_key }  │
└─────────────────────────────────────────────────────────────┘
```

## Use Cases

### 🎖️ Military: Chain of Command
- Commander issues ORDER with priority
- Soldiers sign ACKNOWLEDGE blocks referencing the order
- System proves non-repudiation: "Order X received by Units A, B, C"

### 🗳️ Voting: Tamper-Proof Ballots
- Each voter's TEE ensures one valid vote chain
- Attempting to reuse a nonce triggers SecurityError
- Optional: Allow vote changes (use highest sequence number)

### 📦 Supply Chain: Custody Tracking
- Each handoff creates a block referencing the previous holder's block
- Full provenance chain: Farmer → Trucker → Warehouse → Store
- Impossible to forge intermediate steps

### 📄 Documents: Version Control
- User A signs document hash H1
- User B signs acknowledgement referencing A's block
- Cryptographic proof that B agreed to that specific version

## Why This Works Offline

| Traditional Blockchain | Event Lattice |
|----------------------|---------------|
| Needs consensus among nodes | Each user has independent chain |
| Network partition = deadlock | Partition = normal operation |
| Conflicting forks = problem | No conflicts (user-specific) |
| Needs internet for finality | Finality is local (TEE-signed) |

## Security Properties

1. **No Double-Spending / Double-Voting**
   - TEE's monotonic counter ensures unique sequence per event
   - Attempting to reuse nonce raises SecurityError

2. **Non-Repudiation**
   - All events signed by TEE with device's private key
   - Reference hashes prove acknowledgement of specific blocks

3. **Tamper Evidence**
   - Hash chain prevents modification of past events
   - Any tampering breaks the chain verification

4. **Causal Ordering**
   - Reference hashes establish "happens-before" relationships
   - State machine can reconstruct timeline without timestamps

## File Structure

```
mvp_universal/
├── doc/
│   ├── project_summary.md    # This file
│   └── architecture.md       # Detailed technical design
├── tee_anchor.py             # Hardware Root of Trust
├── event_schema.py           # EventBlock and EventChain
├── state_engine.py           # UniversalStateVM
└── simulation_scenarios.py   # Proof-of-concept tests
```

## Next Steps

1. ✅ Define architecture and data models
2. 🔄 Implement core components
3. ⏳ Run simulation scenarios
4. ⏳ Validate security properties
5. ⏳ Document results in walkthrough
