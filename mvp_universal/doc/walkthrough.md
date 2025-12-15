# Hardware-Anchored Event Lattice - Implementation Walkthrough

## Summary

Successfully implemented a **Universal Offline State Machine** MVP that enables secure, verifiable operations without internet connectivity. The system uses a Hardware-Anchored Event Lattice architecture with simulated Trusted Execution Environments (TEEs).

## Files Created

### Package Structure

```
mvp_universal/
├── __init__.py               # Package exports
├── doc/
│   ├── project_summary.md    # Vision and goals
│   └── architecture.md       # Technical design
├── tee_anchor.py             # Hardware Root of Trust
├── event_schema.py           # Universal Data Model  
├── state_engine.py           # Logic Layer (VM)
└── simulation_scenarios.py   # Proof-of-concept tests
```

---

## Core Components

### 1. TEE Anchor ([tee_anchor.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_universal/tee_anchor.py))

Simulates a Trusted Execution Environment with:
- **Private key isolation**: Key never leaves the secure enclave
- **Monotonic counter**: Strictly increasing, prevents replay attacks
- **Atomic signing**: Counter increments before signature is created

```python
class HardwareAnchor:
    def sign(payload_hash: str) -> Tuple[str, int]:
        # Returns (signature, sequence_number)
```

### 2. Event Schema ([event_schema.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_universal/event_schema.py))

Defines the EventBlock - the "atom" of the system:
- **Self-parent linking**: `prev_hash` creates append-only chain per user
- **Causal linking**: `reference_hash` links to other users' blocks
- **Event types**: COMMAND, VOTE, TRANSFER, CUSTODY, ACKNOWLEDGE, DOCUMENT, SIGN

```python
@dataclass
class EventBlock:
    author_id: str           # Who created this
    sequence: int            # TEE counter value
    event_type: EventType    # What type of event
    prev_hash: str           # Link to own previous block
    reference_hash: str      # Link to another user's block (!)
    payload: Dict[str, Any]  # Event-specific data
    signature: str           # TEE signature
```

### 3. State Engine ([state_engine.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_universal/state_engine.py))

The "Virtual Machine" that interprets raw event chains:

| Method | Domain | Purpose |
|--------|--------|---------|
| `apply_military_logic()` | Military | Links orders to acknowledgements |
| `apply_voting_logic()` | Voting | Counts votes with retraction rules |
| `apply_supply_logic()` | Supply Chain | Tracks custody handoffs |
| `apply_document_logic()` | Documents | Lists signers for a document |

### 4. Simulation Scenarios ([simulation_scenarios.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_universal/simulation_scenarios.py))

Proof-of-concept tests demonstrating the system works.

---

## Verification Results

All three scenarios passed successfully:

### ✅ Scenario A: Military Chain of Command

```
📋 MILITARY STATUS REPORT:
   Total orders: 1
   Total acknowledgements: 2

   Order: 'Move to Grid Reference Alpha-7'
   Acknowledged by: ['soldier_alpha', 'soldier_bravo']
   Pending: ['soldier_charlie']
```

**Verified**: Non-repudiation via causal linking. The system proves which soldiers acknowledged which orders.

---

### ✅ Scenario B: Voting with Attack Prevention

```
🔴 ATTACK: Voter X attempts to reuse nonce...
   ❌ BLOCKED: TEE VIOLATION: Cannot reuse sequence number 2

📋 VOTE TALLY (Last Vote Rule):
   Alice: 1 votes
   Bob: 2 votes
   Winner: Bob

   Voter history:
   voter_x: Alice → Bob
   voter_y: Bob
   voter_z: Alice
```

**Verified**: 
- TEE prevents nonce reuse (no double-voting)
- Vote change allowed (last vote counts)
- Final tally is correct

---

### ✅ Scenario C: Document Signing

```
📋 DOCUMENT SIGNATURE RECORD:
   Document: 8bc827695e7fb0ec...
   Author: author_legal
   Signers: ['reviewer_compliance', 'witness_notary']

   Signature by: reviewer_compliance
   Action: APPROVED
   Comment: Reviewed and approved for execution

   Signature by: witness_notary
   Action: WITNESSED
   Comment: Witnessed signature process
```

**Verified**: Cryptographic binding between signers and specific document version.

---

## Architecture Diagram

```mermaid
graph TB
    subgraph "Layer 4: Applications"
        A1[Military Orders]
        A2[Voting]
        A3[Supply Chain]
        A4[Documents]
    end
    
    subgraph "Layer 3: State Engine"
        VM[UniversalStateVM]
    end
    
    subgraph "Layer 2: Event Schema"
        EB[EventBlock]
        EC[EventChain]
    end
    
    subgraph "Layer 1: TEE Anchor"
        TEE[HardwareAnchor]
        MC[Monotonic Counter]
    end
    
    A1 --> VM
    A2 --> VM
    A3 --> VM
    A4 --> VM
    VM --> EC
    EC --> EB
    EB --> TEE
    TEE --> MC
```

---

## Key Innovation: Causal Linking

The `reference_hash` field enables cross-user relationships without a central server:

```
Commander's Chain:              Soldier's Chain:
┌──────────────────┐           
│ Type: COMMAND    │           
│ "Move to Alpha"  │◄──────┐   
│ Hash: abc123     │       │   
└──────────────────┘       │   reference_hash
                           │   
                    ┌──────┴───────────┐
                    │ Type: ACKNOWLEDGE│
                    │ Ref: abc123      │
                    │ "Order received" │
                    └──────────────────┘
```

This creates **cryptographic proof** of acknowledgement that neither party can deny.

---

## Security Properties Verified

| Property | Mechanism | Tested |
|----------|-----------|--------|
| No replay attacks | Monotonic counter in TEE | ✅ Scenario B |
| Non-repudiation | reference_hash linking | ✅ Scenario A |
| Tamper evidence | Hash chain (prev_hash) | ✅ All scenarios |
| One-vote-per-person | TEE nonce enforcement | ✅ Scenario B |
| Document binding | reference_hash to doc block | ✅ Scenario C |

---

## How to Run

```bash
cd Offline_DLT_Sim/mvp_universal
python3 simulation_scenarios.py
```

Expected output: All 3 scenarios pass with ✅.

---

## Test Integration

The MVP Universal tests are now integrated with the main `run_tests.py` framework.

### Running All Tests

```bash
cd Offline_DLT_Sim
python3 run_tests.py
```

### Test Results: 66 passed, 0 failed

| Test Class | Tests | Status |
|------------|-------|--------|
| TestTEEAnchor | 6 | ✅ All passed |
| TestEventBlock | 4 | ✅ All passed |
| TestEventChain | 7 | ✅ All passed |
| TestUniversalStateVM | 7 | ✅ All passed |
| TestMVPUniversalIntegration | 2 | ✅ All passed |
| TestSimulationScenarios | 3 | ✅ All passed |
| **MVP Universal Total** | **29** | ✅ |
| Original DLT Sim Tests | 37 | ✅ All passed |

### Test Coverage

- **TEE Anchor**: Counter increments, signature uniqueness, replay attack blocking
- **Event Schema**: Block creation, hash computation, chain validation
- **State Engine**: Voting logic (single/retraction), military command/ack, document signing
- **Integration**: Full military flow with TEE, double-vote attack prevention
- **Scenarios**: All 3 simulation scenarios run successfully

---

## Next Steps

1. **Real TEE Integration**: Replace simulated TEE with actual hardware (ARM TrustZone, Apple Secure Enclave)
2. **Network Layer**: Add Bluetooth/NFC for device-to-device sync
3. **Persistence**: Add SQLite storage for chains
4. **UI**: Build mobile app for real-world testing
5. **Additional Logic**: Add supply chain tracking scenario

---

## Documentation

- [Project Summary](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_universal/doc/project_summary.md) - Vision and goals
- [Architecture](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_universal/doc/architecture.md) - Technical design details
