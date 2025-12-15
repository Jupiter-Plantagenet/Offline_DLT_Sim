"""
Event Schema - Universal Data Model

This module defines the EventBlock structure that serves as the "atom"
of the offline state machine. The design is generic enough to support
any type of operation while maintaining cryptographic guarantees.

KEY CONCEPTS:
=============

1. EVENTBLOCK (The Atom)
   ---------------------
   Every action in the system creates an EventBlock. Unlike traditional
   blockchain "transactions", EventBlocks can represent anything:
   - Military commands and acknowledgements
   - Votes in an election
   - Custody transfers in supply chain
   - Document signatures

2. CAUSAL LINKING (reference_hash)
   --------------------------------
   The `reference_hash` field is the key innovation. It creates a
   cryptographic link to ANOTHER user's block, enabling:
   
   - A Soldier can ACKNOWLEDGE a Commander's ORDER
   - A Warehouse can RECEIVE from a Trucker's HANDOFF
   - A Reviewer can SIGN a document Author's VERSION
   
   This replaces the need for a central server - the relationship
   is encoded directly in the data structure.

3. SELF-PARENT LINKING (prev_hash)
   --------------------------------
   Each block points to the author's PREVIOUS block, creating a
   personal append-only chain. Combined with the TEE's monotonic
   counter, this guarantees linear history per user.

4. DIRECTED ACYCLIC GRAPH (DAG)
   ----------------------------
   The combination of prev_hash (self-parent) and reference_hash
   (cross-user) creates a DAG structure that can be processed
   without global consensus.

DATA MODEL:
==========

                    ┌─────────────────────────┐
                    │       EventBlock        │
                    ├─────────────────────────┤
                    │ author_id: str          │
                    │ sequence: int           │
                    │ event_type: EventType   │
                    │ prev_hash: str          │──► Author's previous block
                    │ reference_hash: str     │──► Another user's block
                    │ payload: Dict           │
                    │ signature: str          │
                    │ timestamp: float        │
                    │ hash: str (computed)    │
                    └─────────────────────────┘
"""

import hashlib
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional


class EventType(Enum):
    """
    Types of events supported by the system.
    
    The system is extensible - add new event types here as needed.
    The State Engine (state_engine.py) defines how each type is processed.
    """
    
    # Military Operations
    COMMAND = "command"           # Issue an order
    ACKNOWLEDGE = "acknowledge"   # Acknowledge receipt of order/document
    
    # Voting
    VOTE = "vote"                 # Cast a vote
    
    # Financial / Asset Transfer
    TRANSFER = "transfer"         # Transfer value or assets
    
    # Supply Chain
    CUSTODY = "custody"           # Transfer custody of physical asset
    
    # Documents
    DOCUMENT = "document"         # Create/attest a document
    SIGN = "sign"                 # Sign/cosign a document
    
    # General
    MESSAGE = "message"           # Generic message
    REVOKE = "revoke"             # Revoke a previous event
    
    # System
    GENESIS = "genesis"           # First block in a chain


# The "null hash" for genesis blocks (no previous block)
GENESIS_HASH = "0" * 64


@dataclass
class EventBlock:
    """
    The fundamental unit of the Event Lattice.
    
    An EventBlock is a signed, sequenced, causally-linked record that
    can represent any type of action in the system.
    
    CRITICAL FIELDS:
    - prev_hash: Links to author's previous block (self-parent)
    - reference_hash: Links to another user's block (causal link)
    - sequence: TEE-enforced monotonic counter (prevents replay)
    - signature: TEE signature proving authenticity
    
    Attributes:
        author_id: Public key / identifier of the block creator
        sequence: Monotonic counter value from TEE (strictly increasing)
        event_type: Type of event (COMMAND, VOTE, TRANSFER, etc.)
        prev_hash: Hash of this author's previous EventBlock
        reference_hash: Hash of another user's EventBlock being referenced
        payload: Event-specific data as dictionary
        signature: TEE signature over (hash + sequence)
        timestamp: Unix timestamp when block was created
    
    Example:
        >>> # Commander issues an order
        >>> cmd_block = EventBlock(
        ...     author_id="commander_alpha",
        ...     sequence=5,
        ...     event_type=EventType.COMMAND,
        ...     prev_hash="abc123...",
        ...     reference_hash=GENESIS_HASH,  # No reference for new command
        ...     payload={"order": "Move to Alpha", "priority": "HIGH"},
        ...     signature="sig...",
        ...     timestamp=time.time()
        ... )
        
        >>> # Soldier acknowledges the order
        >>> ack_block = EventBlock(
        ...     author_id="soldier_001",
        ...     sequence=12,
        ...     event_type=EventType.ACKNOWLEDGE,
        ...     prev_hash="def456...",
        ...     reference_hash=cmd_block.hash,  # Links to command!
        ...     payload={"status": "Received and understood"},
        ...     signature="sig...",
        ...     timestamp=time.time()
        ... )
    """
    
    author_id: str
    sequence: int
    event_type: EventType
    prev_hash: str
    reference_hash: str
    payload: Dict[str, Any]
    signature: str
    timestamp: float = field(default_factory=time.time)
    
    @property
    def hash(self) -> str:
        """
        Compute the cryptographic hash of this block.
        
        The hash is computed over the canonical representation of the
        block contents (excluding the hash itself). This creates an
        immutable fingerprint for the block.
        
        Returns:
            SHA-256 hash as hex string
        """
        # Create canonical representation for hashing
        canonical = {
            "author_id": self.author_id,
            "sequence": self.sequence,
            "event_type": self.event_type.value,
            "prev_hash": self.prev_hash,
            "reference_hash": self.reference_hash,
            "payload": self.payload,
            "signature": self.signature,
            "timestamp": self.timestamp
        }
        
        # Sort keys for deterministic hashing
        canonical_json = json.dumps(canonical, sort_keys=True)
        return hashlib.sha256(canonical_json.encode()).hexdigest()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert block to dictionary for serialization."""
        return {
            "author_id": self.author_id,
            "sequence": self.sequence,
            "event_type": self.event_type.value,
            "prev_hash": self.prev_hash,
            "reference_hash": self.reference_hash,
            "payload": self.payload,
            "signature": self.signature,
            "timestamp": self.timestamp,
            "hash": self.hash
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EventBlock":
        """Create block from dictionary."""
        return cls(
            author_id=data["author_id"],
            sequence=data["sequence"],
            event_type=EventType(data["event_type"]),
            prev_hash=data["prev_hash"],
            reference_hash=data["reference_hash"],
            payload=data["payload"],
            signature=data["signature"],
            timestamp=data.get("timestamp", time.time())
        )
    
    def __repr__(self) -> str:
        return (
            f"EventBlock({self.event_type.value}, "
            f"author={self.author_id[:8]}..., "
            f"seq={self.sequence}, "
            f"hash={self.hash[:8]}...)"
        )


class ChainValidationError(Exception):
    """Raised when a chain validation fails."""
    pass


@dataclass
class EventChain:
    """
    A personal append-only chain of EventBlocks for a single user.
    
    Every user in the system has their own EventChain. This is the
    key insight that enables offline operation - there's no global
    chain to keep synchronized, just individual chains that can be
    gossiped when connectivity is available.
    
    VALIDATION RULES:
    1. First block must have prev_hash = GENESIS_HASH
    2. Each block's sequence must be exactly prev.sequence + 1
    3. Each block's prev_hash must equal prev.hash
    4. Signatures must be valid (verified by TEE)
    
    Attributes:
        user_id: Owner of this chain
        blocks: Ordered list of EventBlocks
    
    Example:
        >>> chain = EventChain(user_id="soldier_001")
        >>> chain.append(genesis_block)
        >>> chain.append(second_block)
        >>> print(chain.head.sequence)  # Latest sequence
        2
    """
    
    user_id: str
    blocks: List[EventBlock] = field(default_factory=list)
    
    @property
    def head(self) -> Optional[EventBlock]:
        """Get the latest (head) block of the chain."""
        return self.blocks[-1] if self.blocks else None
    
    @property
    def length(self) -> int:
        """Number of blocks in the chain."""
        return len(self.blocks)
    
    @property
    def latest_sequence(self) -> int:
        """Get the sequence number of the head block."""
        return self.head.sequence if self.head else 0
    
    @property
    def head_hash(self) -> str:
        """Get the hash of the head block (or GENESIS_HASH if empty)."""
        return self.head.hash if self.head else GENESIS_HASH
    
    def append(self, block: EventBlock) -> None:
        """
        Append a new block to the chain with validation.
        
        Validates:
        1. Block author matches chain owner
        2. prev_hash links correctly
        3. sequence is strictly increasing
        
        Args:
            block: The EventBlock to append
        
        Raises:
            ChainValidationError: If validation fails
        """
        # Validate author
        if block.author_id != self.user_id:
            raise ChainValidationError(
                f"Block author '{block.author_id}' does not match "
                f"chain owner '{self.user_id}'"
            )
        
        if self.blocks:
            head = self.head
            
            # Validate prev_hash linkage
            if block.prev_hash != head.hash:
                raise ChainValidationError(
                    f"Broken chain: block.prev_hash ({block.prev_hash[:16]}...) "
                    f"!= head.hash ({head.hash[:16]}...)"
                )
            
            # Validate strict sequence ordering
            if block.sequence != head.sequence + 1:
                raise ChainValidationError(
                    f"Sequence gap: expected {head.sequence + 1}, "
                    f"got {block.sequence}"
                )
        else:
            # First block: must reference genesis
            if block.prev_hash != GENESIS_HASH:
                raise ChainValidationError(
                    f"First block must have prev_hash = GENESIS_HASH, "
                    f"got {block.prev_hash[:16]}..."
                )
            
            # First block should be sequence 1
            if block.sequence != 1:
                raise ChainValidationError(
                    f"First block must have sequence = 1, "
                    f"got {block.sequence}"
                )
        
        self.blocks.append(block)
    
    def get_blocks_by_type(self, event_type: EventType) -> List[EventBlock]:
        """Get all blocks of a specific type."""
        return [b for b in self.blocks if b.event_type == event_type]
    
    def get_block_by_hash(self, block_hash: str) -> Optional[EventBlock]:
        """Find a block by its hash."""
        for block in self.blocks:
            if block.hash == block_hash:
                return block
        return None
    
    def get_block_by_sequence(self, sequence: int) -> Optional[EventBlock]:
        """Find a block by its sequence number."""
        for block in self.blocks:
            if block.sequence == sequence:
                return block
        return None
    
    def validate_chain(self) -> bool:
        """
        Validate the entire chain integrity.
        
        Checks:
        1. All prev_hash links are valid
        2. All sequences are strictly increasing
        3. No gaps in sequence numbers
        
        Returns:
            True if chain is valid
        
        Raises:
            ChainValidationError: If validation fails
        """
        if not self.blocks:
            return True
        
        for i, block in enumerate(self.blocks):
            if i == 0:
                # Genesis block
                if block.prev_hash != GENESIS_HASH:
                    raise ChainValidationError(
                        f"First block has invalid prev_hash"
                    )
                if block.sequence != 1:
                    raise ChainValidationError(
                        f"First block has invalid sequence"
                    )
            else:
                prev = self.blocks[i - 1]
                if block.prev_hash != prev.hash:
                    raise ChainValidationError(
                        f"Block {i} has broken prev_hash link"
                    )
                if block.sequence != prev.sequence + 1:
                    raise ChainValidationError(
                        f"Block {i} has sequence gap"
                    )
        
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize chain to dictionary."""
        return {
            "user_id": self.user_id,
            "blocks": [b.to_dict() for b in self.blocks]
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EventChain":
        """Deserialize chain from dictionary."""
        chain = cls(user_id=data["user_id"])
        for block_data in data["blocks"]:
            block = EventBlock.from_dict(block_data)
            chain.blocks.append(block)  # Skip validation for deserialization
        return chain
    
    def __repr__(self) -> str:
        return f"EventChain(user={self.user_id}, length={self.length})"


def create_genesis_block(
    author_id: str,
    tee_sign_fn,
    payload: Optional[Dict[str, Any]] = None
) -> EventBlock:
    """
    Create the first block in a user's chain.
    
    Args:
        author_id: User ID for the chain
        tee_sign_fn: Function (payload_hash) -> (signature, sequence)
        payload: Optional genesis payload
    
    Returns:
        EventBlock configured as a genesis block
    """
    if payload is None:
        payload = {"type": "genesis", "message": "Chain initialized"}
    
    # Create a temporary block to get the hash for signing
    temp_block = EventBlock(
        author_id=author_id,
        sequence=0,  # Will be updated
        event_type=EventType.GENESIS,
        prev_hash=GENESIS_HASH,
        reference_hash=GENESIS_HASH,
        payload=payload,
        signature="",  # Will be updated
        timestamp=time.time()
    )
    
    # Get TEE signature and sequence
    payload_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()
    signature, sequence = tee_sign_fn(payload_hash)
    
    # Create the actual block with correct values
    return EventBlock(
        author_id=author_id,
        sequence=sequence,
        event_type=EventType.GENESIS,
        prev_hash=GENESIS_HASH,
        reference_hash=GENESIS_HASH,
        payload=payload,
        signature=signature,
        timestamp=temp_block.timestamp
    )


if __name__ == "__main__":
    # Demo: Create and link blocks
    print("=" * 60)
    print("Event Schema Demonstration")
    print("=" * 60)
    
    # Simulate TEE signing
    counter = [0]
    def mock_sign(payload_hash):
        counter[0] += 1
        return f"sig_{counter[0]}", counter[0]
    
    # Create chains for commander and soldier
    cmd_chain = EventChain(user_id="commander")
    sol_chain = EventChain(user_id="soldier_001")
    
    # Commander creates genesis
    cmd_genesis = create_genesis_block("commander", mock_sign)
    cmd_chain.append(cmd_genesis)
    print(f"\n✅ Commander genesis: {cmd_genesis}")
    
    # Commander issues order
    counter[0] = cmd_chain.latest_sequence
    order_payload = {"order": "Move to Alpha", "priority": "HIGH"}
    order_sig, order_seq = mock_sign(json.dumps(order_payload))
    
    order_block = EventBlock(
        author_id="commander",
        sequence=order_seq,
        event_type=EventType.COMMAND,
        prev_hash=cmd_chain.head_hash,
        reference_hash=GENESIS_HASH,
        payload=order_payload,
        signature=order_sig
    )
    cmd_chain.append(order_block)
    print(f"✅ Commander order: {order_block}")
    
    # Soldier creates genesis
    counter[0] = 0
    sol_genesis = create_genesis_block("soldier_001", mock_sign)
    sol_chain.append(sol_genesis)
    print(f"\n✅ Soldier genesis: {sol_genesis}")
    
    # Soldier acknowledges order (CAUSAL LINK!)
    counter[0] = sol_chain.latest_sequence
    ack_payload = {"status": "Order received", "eta": "15 minutes"}
    ack_sig, ack_seq = mock_sign(json.dumps(ack_payload))
    
    ack_block = EventBlock(
        author_id="soldier_001",
        sequence=ack_seq,
        event_type=EventType.ACKNOWLEDGE,
        prev_hash=sol_chain.head_hash,
        reference_hash=order_block.hash,  # CAUSAL LINK to commander's order!
        payload=ack_payload,
        signature=ack_sig
    )
    sol_chain.append(ack_block)
    print(f"✅ Soldier acknowledgement: {ack_block}")
    print(f"   └── References commander's order: {order_block.hash[:16]}...")
    
    # Validate chains
    print(f"\n📋 Commander chain valid: {cmd_chain.validate_chain()}")
    print(f"📋 Soldier chain valid: {sol_chain.validate_chain()}")
    
    print("\n" + "=" * 60)
    print("Causal linking demonstrated!")
    print("=" * 60)
