# Offline-First Block-Lattice MVP Implementation Plan

## Project Overview

We are pivoting from a traditional "Single Global Chain" blockchain model to a **User-Centric Block-Lattice (DAG)** architecture, similar to Nano. This architecture is inherently suited for offline-first scenarios because:

1. **No Global Consensus Required**: Each user maintains their own chain
2. **No Conflicts**: Chains are user-specific, so they can be merged without conflict
3. **Hardware Trust Anchor**: Simulated TEEs enforce monotonic nonces to prevent double-operations

> [!IMPORTANT]
> **General-Purpose System**: This is NOT limited to payments. The Block-Lattice can be used for:
> - 💰 **Financial**: Payments, transfers, balance tracking
> - 🗳️ **Voting**: Secure, verifiable, offline-capable voting
> - 📄 **Documents**: Information sharing, document attestation
> - 🎖️ **Military**: Secure command distribution, field operations
> - 🏢 **Business**: Supply chain, approvals, audit trails
> - 🆔 **Identity**: Credential sharing, attestations

## Architecture Summary

```mermaid
graph TD
    subgraph "User-Centric Block-Lattice"
        U1[User 1 Chain] --> |sync| M[Mule Node]
        U2[User 2 Chain] --> |sync| M
        M --> |gossip| U6[User 6 Chain]
        M --> |gossip| U7[User 7 Chain]
    end
    
    subgraph "Trust Model"
        TEE[TEE Enclave] --> |sign + nonce| Block[Block]
        TEE --> |prevents| Replay[Replay Attacks]
    end
    
    subgraph "Operation Types"
        OP1[TRANSFER - payments]
        OP2[VOTE - voting]
        OP3[ATTEST - documents]
        OP4[COMMAND - military]
        OP5[APPROVE - business]
    end
```

---

## Proposed Changes

### [NEW] `mvp_lattice/` Package

A new Python package containing the complete Block-Lattice MVP implementation.

---

### Documentation

#### [NEW] [doc/project_summary.md](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_lattice/doc/project_summary.md)

Summary document explaining the offline blockchain goals and architecture.

---

### Core Implementation

#### [NEW] [tee_sim.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_lattice/tee_sim.py)

**Purpose**: Simulates a Hardware Secure Enclave (TEE) that provides the root of trust.

**Key Components**:
- `SecurityError`: Custom exception for security violations
- `TEESigner` class:
  - `_private_key`: User identity (simulated as user_id hash)
  - `_monotonic_counter`: Starts at 0, can ONLY increment
  - `sign(payload)`: 
    - Increments counter atomically
    - Returns `(signature, nonce)`
    - Signature covers `payload + nonce + user_id`
  - `get_public_key()`: Returns the public key (user_id for simulation)

**Security Constraint**: The counter is strictly monotonic - any attempt to sign with a previous nonce or without incrementing will raise `SecurityError`.

---

#### [NEW] [models.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_lattice/models.py)

**Purpose**: Defines the Block-Lattice data structures for **general-purpose operations**.

**Key Components**:

- `OperationType` enum:
  ```python
  class OperationType(Enum):
      TRANSFER = "transfer"      # Payment/value transfer
      VOTE = "vote"              # Voting operation
      ATTEST = "attest"          # Document/fact attestation
      COMMAND = "command"        # Command distribution (military)
      APPROVE = "approve"        # Approval workflow (business)
      MESSAGE = "message"        # General message/data sharing
      REVOKE = "revoke"          # Revocation of previous operation
  ```

- `Operation` dataclass:
  - `op_type`: OperationType
  - `target`: Recipient/target entity ID
  - `payload`: Dict containing operation-specific data
    - For TRANSFER: `{"amount": 50, "currency": "credits"}`
    - For VOTE: `{"proposal_id": "prop-123", "choice": "yes"}`
    - For ATTEST: `{"document_hash": "abc...", "claim": "verified"}`
    - For COMMAND: `{"command": "hold_position", "priority": "high"}`

- `Block` dataclass:
  - `previous_hash`: Hash of the previous block in this user's chain
  - `author`: User ID who created this block
  - `operation`: The Operation being recorded
  - `nonce`: Monotonic nonce from TEE
  - `signature`: TEE signature
  - `timestamp`: Block creation time
  - `hash` property: Computed block hash

- `UserChain` class:
  - `user_id`: Owner of this chain
  - `blocks`: List of Block objects
  - `add_block(block)`: Validates and adds block
    - Checks `block.previous_hash == self.head.hash`
    - Checks `block.nonce == self.head.nonce + 1` (strict ordering)
  - `head` property: Latest block
  - `get_operations(op_type)`: Filter operations by type

---

#### [NEW] [offline_node.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_lattice/offline_node.py)

**Purpose**: Implements the P2P Node logic for offline operations.

**Key Components**:
- `Node` class:
  - `user_id`: This node's identity
  - `tee`: TEESigner instance
  - `my_chain`: This user's chain (UserChain)
  - `peer_chains`: Dict[user_id → UserChain] of known peer chains
  
- Methods:
  - `create_operation(operation)`:
    1. Calls `self.tee.sign()` to get signature + nonce
    2. Creates Block and appends to `self.my_chain`
    3. Returns the block data (for broadcast)
  
  - `transfer(target_id, amount)`: Convenience for TRANSFER operations
  - `vote(proposal_id, choice)`: Convenience for VOTE operations
  - `attest(document_hash, claim)`: Convenience for ATTEST operations
  - `command(target_id, command_data)`: Convenience for COMMAND operations
  
  - `on_receive_gossip(user_chain)`:
    1. Iterates through incoming chain
    2. Verifies signatures and nonce sequence
    3. Updates local `peer_chains` if chain is longer/valid

- `MuleNode` class:
  - `collected_chains`: Dict of chains collected during travel
  - `collect(nodes)`: Gathers chains from a group of nodes
  - `dispense(nodes)`: Distributes collected chains to nodes

---

#### [NEW] [simulation_run.py](file:///Users/macbook/Library/CloudStorage/GoogleDrive-collinszurum@gmail.com/My%20Drive/NS%20LAB/Offline-blockchain/Offline_DLT_Sim/mvp_lattice/simulation_run.py)

**Purpose**: MVP test script demonstrating multiple use cases with "Mule" synchronization.

**Test Scenarios**:

```
Village A (Users 1-5)              Village B (Users 6-10)
   ┌─────────────────┐                ┌─────────────────┐
   │ User 1 → User 2 │                │ User 6 → User 7 │
   │   (TRANSFER)    │                │   (TRANSFER)    │
   │                 │                │                 │
   │ User 3: VOTE    │                │ User 8: COMMAND │
   │   "yes" on P1   │                │  "hold_position"│
   │                 │                │                 │
   │ User 1 → User 4 │                │                 │
   │  (ATTACK!) ❌   │                │                 │
   └─────────────────┘                └─────────────────┘
                    │
                    ▼
              ┌─────────────┐
              │   MULE      │
              │  collect(A) │
              │  travel...  │
              │ dispense(B) │
              └─────────────┘
                    │
                    ▼
    Village B now has full state from Village A!
```

**Test Steps**:
1. **Setup**: Create Village A (Users 1-5) and Village B (Users 6-10)
2. **Multi-Type Operations**: 
   - User 1 transfers 50 credits to User 2 (TRANSFER)
   - User 6 transfers 30 credits to User 7 (TRANSFER)
   - User 3 votes "yes" on proposal "prop-001" (VOTE)
   - User 8 issues command "hold_position" (COMMAND)
3. **The Attack**: 
   - User 1 attempts replay with SAME nonce
   - Assert `SecurityError` is raised by TEE
4. **The Mule**:
   - Create MuleNode
   - Mule calls `collect(Village_A_Nodes)`
   - Mule "travels" to Village B
   - Mule calls `dispense(Village_B_Nodes)`
5. **Verification**:
   - Village B nodes have Village A state
   - All operation types preserved correctly
   - No conflicting state exists

---

## Verification Plan

### Automated Tests

```bash
cd Offline_DLT_Sim/mvp_lattice
python simulation_run.py
```

**Expected Output**:
- ✅ TRANSFER operations completed
- ✅ VOTE operations recorded
- ✅ COMMAND operations distributed
- ✅ Replay attack blocked by TEE
- ✅ Mule synchronization successful
- ✅ Cross-village state consistency verified
- ✅ All assertions passed!

### Assertions to Verify

| Test | Description |
|------|-------------|
| `SecurityError` raised | TEE blocks nonce reuse attacks |
| Multi-operation support | All OperationTypes work correctly |
| Cross-village sync | Village B has complete Village A state |
| Chain integrity | All chains maintain valid hash/nonce sequences |
| No conflicts | All user chains merge cleanly via gossip |

---

## Use Case Examples

> [!NOTE]
> **Voting Use Case**
> Election officials in remote areas can collect votes offline. A mule device travels to collect votes, then syncs with central tallying. Each vote is signed by the voter's TEE, preventing duplicate voting.

> [!NOTE]
> **Military Use Case**
> Field commanders issue COMMMANDs that are signed and distributed. Even in radio-silent conditions, orders can be relayed via physical device transfer. The TEE ensures orders cannot be forged or replayed.

> [!NOTE]
> **Document Attestation Use Case**
> A notary can ATTEST to documents in areas without internet. The attestation is cryptographically signed and can be verified later when connectivity is restored.
