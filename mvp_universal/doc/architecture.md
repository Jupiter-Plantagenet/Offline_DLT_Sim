# Technical Architecture

## Overview

The Hardware-Anchored Event Lattice is a four-layer architecture designed for offline-first operation.

## Layer 1: TEE Anchor (`tee_anchor.py`)

### Purpose
Simulate a Trusted Execution Environment (TEE) / Secure Enclave that provides:
- Secure key storage
- Monotonic counter for ordering
- Tamper-resistant signing

### HardwareAnchor Class

```python
class HardwareAnchor:
    _private_key: str      # Never exposed, used for signing
    _public_key: str       # User's identity
    _monotonic_counter: int  # Starts at 0, only increments
    
    def sign(payload_hash: str) -> Tuple[str, int]:
        # 1. Increment counter (atomic)
        # 2. Create signature over (payload_hash + counter)
        # 3. Return (signature, counter)
        # CONSTRAINT: Cannot sign same counter twice
```

### Security Guarantee
The monotonic counter solves the "Split-Brain" problem:
- Each device can only produce ONE valid event per counter value
- Attempting to create two events with the same counter = SecurityError
- Forces linear history per device

## Layer 2: Event Schema (`event_schema.py`)

### EventType Enum
```python
class EventType(Enum):
    COMMAND = "command"         # Military orders
    VOTE = "vote"               # Voting ballots
    TRANSFER = "transfer"       # Value/asset transfer
    CUSTODY = "custody"         # Custody handoff
    ACKNOWLEDGE = "acknowledge" # Acknowledgement of another event
    DOCUMENT = "document"       # Document attestation
    REVOKE = "revoke"           # Revocation
```

### EventBlock Dataclass
```python
@dataclass
class EventBlock:
    author_id: str           # Public key of signer
    sequence: int            # TEE counter value
    event_type: EventType    # Type of event
    prev_hash: str           # Hash of author's PREVIOUS block (self-parent)
    reference_hash: str      # Hash of ANOTHER user's block (causal link)
    payload: Dict[str, Any]  # Event-specific data
    signature: str           # TEE signature
    timestamp: float         # Creation time (informational)
    
    @property
    def hash(self) -> str:
        # SHA256 of canonical representation
```

### Causal Linking Explained

The `reference_hash` field is the key innovation:

```
Commander's Chain:          Soldier's Chain:
┌──────────────────┐       
│ Seq: 5           │       
│ Type: COMMAND    │       
│ Payload: "Move"  │◄──────┐
│ Hash: abc123     │       │
└──────────────────┘       │
                           │ reference_hash
                           │
                    ┌──────┴───────────┐
                    │ Seq: 12          │
                    │ Type: ACKNOWLEDGE│
                    │ Ref: abc123      │
                    │ Hash: def456     │
                    └──────────────────┘
```

This creates a **cryptographic proof** that:
- Soldier acknowledged THIS SPECIFIC order
- The acknowledgement happened AFTER the command
- Neither party can deny the interaction

## Layer 3: State Engine (`state_engine.py`)

### Purpose
The "Virtual Machine" that interprets raw event chains to derive meaningful state.

### UniversalStateVM Class

```python
class UniversalStateVM:
    chains: Dict[str, EventChain]  # All known user chains
    
    def apply_military_logic(self) -> MilitaryStatus:
        # Find all COMMAND events
        # Find all ACKNOWLEDGE events that reference them
        # Build status: "Order X received by Units A, B, C"
    
    def apply_voting_logic(self, rule: str = "latest") -> VoteTally:
        # Iterate all VOTE events per user
        # If rule == "latest": use highest sequence number
        # If rule == "first": use lowest sequence number
        # Return tally
    
    def apply_supply_logic(self, asset_id: str) -> List[CustodyRecord]:
        # Find CUSTODY events for this asset
        # Follow reference_hash chain to build provenance
        # Return ordered list of custody changes
    
    def apply_document_logic(self, doc_hash: str) -> List[Signer]:
        # Find all events referencing this document hash
        # Return list of signers with timestamps
```

### Why This Design?

1. **Separation of Concerns**
   - EventBlocks are generic containers
   - State Engine applies domain-specific logic
   - Easy to add new use cases without changing schema

2. **Deterministic Replay**
   - Same chains always produce same state
   - No dependency on event arrival order
   - Uses causal links, not timestamps

3. **Modular**
   - Can swap simulation for real network code
   - Can add new logic methods without touching core

## Layer 4: Simulation (`simulation_scenarios.py`)

### Scenario A: Military Chain of Command
```
1. Commander.sign(COMMAND, "Move to Alpha")
2. Mule delivers block to Soldiers
3. Soldier1.sign(ACKNOWLEDGE, ref=Commander_block)
4. VM.apply_military_logic() shows acknowledgement
```

### Scenario B: Voting Attack
```
1. Voter.sign(VOTE, "Alice") → Seq 10
2. Voter attempts manual fake(VOTE, "Bob", Seq 10) → SecurityError
3. Voter.sign(VOTE, "Bob") → Seq 11
4. VM.apply_voting_logic() counts only Seq 11 (Bob)
```

### Scenario C: Document Signing
```
1. Author.sign(DOCUMENT, payload={hash: H1})
2. Reviewer.sign(ACKNOWLEDGE, ref=Author_block)
3. VM.apply_document_logic(H1) shows Reviewer signed
```

## Data Flow

```
User Action
     │
     ▼
┌─────────────────┐
│ Create Payload  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ TEE Anchor      │
│ sign(payload)   │
│ → (sig, seq)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ EventBlock      │
│ created with    │
│ prev_hash +     │
│ reference_hash  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ EventChain      │
│ append(block)   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Gossip/Mule     │
│ sync to peers   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ State Engine    │
│ apply_*_logic() │
│ → derived state │
└─────────────────┘
```

## Verification Properties

| Property | Mechanism |
|----------|-----------|
| No double-spend | Monotonic counter per TEE |
| Non-repudiation | Private key signature |
| Causal ordering | reference_hash links |
| Tamper evidence | Hash chain (prev_hash) |
| Offline operation | No consensus required |
