"""
State Engine - The Logic Layer (Virtual Machine)

This module implements the "Virtual Machine" that interprets raw event
chains to derive meaningful state. It acts as the application layer
that sits on top of the generic Event Lattice.

KEY CONCEPTS:
=============

1. DETERMINISTIC STATE DERIVATION
   -------------------------------
   Given the same set of EventChains, the State Engine always produces
   the same output. There's no dependency on event arrival order - the
   state is derived from the causal structure (reference_hash links).

2. DOMAIN-SPECIFIC LOGIC
   ----------------------
   Different applications interpret the same EventBlock structure
   differently:
   - Military: Commands → Acknowledgements → Status Report
   - Voting: VOTE events → Tally (with retraction rules)
   - Supply Chain: CUSTODY events → Provenance chain
   - Documents: DOCUMENT + SIGN events → Signature list

3. SEPARATION OF CONCERNS
   -----------------------
   The State Engine doesn't modify EventBlocks - it only reads them
   and derives state. This makes the system immutable and auditable.

ARCHITECTURE:
=============

    ┌─────────────────────────────────────────────┐
    │              UniversalStateVM               │
    ├─────────────────────────────────────────────┤
    │  chains: Dict[user_id, EventChain]          │
    ├─────────────────────────────────────────────┤
    │  apply_military_logic() → MilitaryStatus    │
    │  apply_voting_logic()   → VoteTally         │
    │  apply_supply_logic()   → ProvenanceChain   │
    │  apply_document_logic() → SignatureList     │
    └─────────────────────────────────────────────┘
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple, Set
from enum import Enum
from collections import defaultdict

from event_schema import (
    EventBlock, EventChain, EventType, GENESIS_HASH,
    ChainValidationError
)


# ============================================================================
# MILITARY DOMAIN
# ============================================================================

@dataclass
class OrderStatus:
    """Status report for a single military order."""
    order_hash: str
    order_payload: Dict[str, Any]
    commander_id: str
    issued_at: float
    acknowledged_by: List[str] = field(default_factory=list)
    acknowledgement_details: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    
    @property
    def ack_count(self) -> int:
        return len(self.acknowledged_by)
    
    def __repr__(self) -> str:
        return (
            f"OrderStatus(order={self.order_payload.get('order', 'N/A')}, "
            f"acks={self.ack_count})"
        )


@dataclass
class MilitaryStatus:
    """Complete military status report."""
    orders: Dict[str, OrderStatus] = field(default_factory=dict)
    total_orders: int = 0
    total_acknowledgements: int = 0
    
    def get_unacknowledged_units(
        self, 
        order_hash: str, 
        all_units: List[str]
    ) -> List[str]:
        """Get units that haven't acknowledged a specific order."""
        if order_hash not in self.orders:
            return all_units.copy()
        acked = set(self.orders[order_hash].acknowledged_by)
        return [u for u in all_units if u not in acked]


# ============================================================================
# VOTING DOMAIN
# ============================================================================

class VotingRule(Enum):
    """Rules for handling multiple votes from same voter."""
    FIRST_VOTE = "first"    # Only first vote counts
    LAST_VOTE = "last"      # Only last vote counts (retraction allowed)
    ALL_VOTES = "all"       # All votes count (for testing)


@dataclass
class VoteTally:
    """Results of a voting process."""
    proposal_id: str
    candidates: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    voter_history: Dict[str, List[str]] = field(default_factory=dict)
    rule: VotingRule = VotingRule.LAST_VOTE
    
    @property
    def winner(self) -> Optional[str]:
        """Get the candidate with most votes (None if tie or no votes)."""
        if not self.candidates:
            return None
        max_votes = max(self.candidates.values())
        winners = [c for c, v in self.candidates.items() if v == max_votes]
        return winners[0] if len(winners) == 1 else None
    
    @property
    def total_votes(self) -> int:
        return sum(self.candidates.values())
    
    def __repr__(self) -> str:
        return f"VoteTally({dict(self.candidates)}, winner={self.winner})"


# ============================================================================
# SUPPLY CHAIN DOMAIN
# ============================================================================

@dataclass
class CustodyRecord:
    """A single custody handoff record."""
    asset_id: str
    from_holder: Optional[str]  # None for creation
    to_holder: str
    block_hash: str
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProvenanceChain:
    """Complete custody history for an asset."""
    asset_id: str
    current_holder: Optional[str] = None
    custody_records: List[CustodyRecord] = field(default_factory=list)
    
    @property
    def chain_length(self) -> int:
        return len(self.custody_records)
    
    def get_holder_at(self, index: int) -> Optional[str]:
        """Get holder at specific position in chain."""
        if 0 <= index < len(self.custody_records):
            return self.custody_records[index].to_holder
        return None


# ============================================================================
# DOCUMENT DOMAIN
# ============================================================================

@dataclass
class DocumentSignature:
    """Record of a signature on a document."""
    signer_id: str
    block_hash: str
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DocumentRecord:
    """Complete signature record for a document."""
    document_hash: str
    author_id: Optional[str] = None
    created_at: Optional[float] = None
    signatures: List[DocumentSignature] = field(default_factory=list)
    
    @property
    def signer_ids(self) -> List[str]:
        return [s.signer_id for s in self.signatures]
    
    def is_signed_by(self, user_id: str) -> bool:
        return user_id in self.signer_ids


# ============================================================================
# UNIVERSAL STATE VM
# ============================================================================

class UniversalStateVM:
    """
    The Virtual Machine that interprets EventChains to derive state.
    
    This is the "brain" of the offline state machine. It takes raw
    event chains and extracts meaningful information based on the
    application domain.
    
    KEY PROPERTIES:
    1. Deterministic: Same input → Same output
    2. Read-only: Never modifies the underlying chains
    3. Extensible: Easy to add new logic methods
    
    Attributes:
        chains: Dictionary mapping user_id to their EventChain
    
    Example:
        >>> vm = UniversalStateVM()
        >>> vm.add_chain(commander_chain)
        >>> vm.add_chain(soldier1_chain)
        >>> vm.add_chain(soldier2_chain)
        >>> status = vm.apply_military_logic()
        >>> print(f"Order received by {status.total_acknowledgements} units")
    """
    
    def __init__(self):
        self.chains: Dict[str, EventChain] = {}
    
    def add_chain(self, chain: EventChain) -> None:
        """Add or update a user's chain."""
        self.chains[chain.user_id] = chain
    
    def get_chain(self, user_id: str) -> Optional[EventChain]:
        """Get a user's chain if it exists."""
        return self.chains.get(user_id)
    
    def get_all_blocks(self) -> List[EventBlock]:
        """Get all blocks from all chains."""
        blocks = []
        for chain in self.chains.values():
            blocks.extend(chain.blocks)
        return blocks
    
    def get_block_by_hash(self, block_hash: str) -> Optional[EventBlock]:
        """Find a block by hash across all chains."""
        for chain in self.chains.values():
            block = chain.get_block_by_hash(block_hash)
            if block:
                return block
        return None
    
    # ========================================================================
    # MILITARY LOGIC
    # ========================================================================
    
    def apply_military_logic(self) -> MilitaryStatus:
        """
        Reconstruct military command-and-control status.
        
        Logic:
        1. Find all COMMAND blocks
        2. Find all ACKNOWLEDGE blocks that reference commands
        3. Build status report showing which units acknowledged which orders
        
        Returns:
            MilitaryStatus with complete order/acknowledgement mapping
        
        Example:
            >>> status = vm.apply_military_logic()
            >>> for order in status.orders.values():
            ...     print(f"Order '{order.order_payload['order']}' "
            ...           f"acknowledged by {order.ack_count} units")
        """
        status = MilitaryStatus()
        
        # Step 1: Find all COMMAND blocks
        for chain in self.chains.values():
            for block in chain.get_blocks_by_type(EventType.COMMAND):
                order_status = OrderStatus(
                    order_hash=block.hash,
                    order_payload=block.payload,
                    commander_id=block.author_id,
                    issued_at=block.timestamp
                )
                status.orders[block.hash] = order_status
                status.total_orders += 1
        
        # Step 2: Find all ACKNOWLEDGE blocks and link to commands
        for chain in self.chains.values():
            for block in chain.get_blocks_by_type(EventType.ACKNOWLEDGE):
                ref_hash = block.reference_hash
                
                # Check if this acknowledgement references a known order
                if ref_hash in status.orders:
                    order = status.orders[ref_hash]
                    
                    # Record acknowledgement
                    if block.author_id not in order.acknowledged_by:
                        order.acknowledged_by.append(block.author_id)
                        order.acknowledgement_details[block.author_id] = {
                            "block_hash": block.hash,
                            "timestamp": block.timestamp,
                            "payload": block.payload
                        }
                        status.total_acknowledgements += 1
        
        return status
    
    # ========================================================================
    # VOTING LOGIC
    # ========================================================================
    
    def apply_voting_logic(
        self, 
        proposal_id: Optional[str] = None,
        rule: VotingRule = VotingRule.LAST_VOTE
    ) -> VoteTally:
        """
        Count votes with configurable rules.
        
        Logic:
        1. Find all VOTE blocks (optionally filtered by proposal_id)
        2. Apply voting rule:
           - FIRST_VOTE: Only first vote from each voter counts
           - LAST_VOTE: Only last vote counts (allows retraction)
           - ALL_VOTES: All votes count (for testing)
        3. Return tally
        
        Args:
            proposal_id: Optional filter for specific proposal
            rule: VotingRule for handling multiple votes
        
        Returns:
            VoteTally with candidate vote counts
        
        Example:
            >>> tally = vm.apply_voting_logic(rule=VotingRule.LAST_VOTE)
            >>> print(f"Winner: {tally.winner} with {tally.candidates[tally.winner]} votes")
        """
        tally = VoteTally(
            proposal_id=proposal_id or "all",
            rule=rule
        )
        
        # Collect all votes per voter
        voter_votes: Dict[str, List[Tuple[int, str, EventBlock]]] = defaultdict(list)
        
        for chain in self.chains.values():
            for block in chain.get_blocks_by_type(EventType.VOTE):
                # Filter by proposal if specified
                if proposal_id and block.payload.get("proposal_id") != proposal_id:
                    continue
                
                vote_for = block.payload.get("vote_for") or block.payload.get("candidate")
                if vote_for:
                    voter_votes[block.author_id].append(
                        (block.sequence, vote_for, block)
                    )
        
        # Apply voting rule
        for voter_id, votes in voter_votes.items():
            # Sort by sequence number
            votes.sort(key=lambda x: x[0])
            
            # Track history
            tally.voter_history[voter_id] = [v[1] for v in votes]
            
            if rule == VotingRule.FIRST_VOTE:
                # Count only the first vote
                counted_vote = votes[0][1]
                tally.candidates[counted_vote] += 1
                
            elif rule == VotingRule.LAST_VOTE:
                # Count only the last vote (highest sequence)
                counted_vote = votes[-1][1]
                tally.candidates[counted_vote] += 1
                
            elif rule == VotingRule.ALL_VOTES:
                # Count all votes (testing only)
                for _, vote_for, _ in votes:
                    tally.candidates[vote_for] += 1
        
        return tally
    
    # ========================================================================
    # SUPPLY CHAIN LOGIC
    # ========================================================================
    
    def apply_supply_logic(self, asset_id: str) -> ProvenanceChain:
        """
        Track custody chain for an asset.
        
        Logic:
        1. Find all CUSTODY blocks for this asset_id
        2. Follow reference_hash links to build the chain
        3. Determine current holder
        
        The reference_hash in CUSTODY blocks should point to the
        previous holder's block, creating a traceable handoff chain.
        
        Args:
            asset_id: Unique identifier for the asset
        
        Returns:
            ProvenanceChain with complete custody history
        
        Example:
            >>> provenance = vm.apply_supply_logic("apple-crate-001")
            >>> for record in provenance.custody_records:
            ...     print(f"{record.from_holder} → {record.to_holder}")
        """
        provenance = ProvenanceChain(asset_id=asset_id)
        
        # Collect all CUSTODY blocks for this asset
        custody_blocks: List[EventBlock] = []
        
        for chain in self.chains.values():
            for block in chain.get_blocks_by_type(EventType.CUSTODY):
                if block.payload.get("asset_id") == asset_id:
                    custody_blocks.append(block)
        
        # Sort by timestamp for initial ordering
        custody_blocks.sort(key=lambda b: b.timestamp)
        
        # Build the chain following references
        processed: Set[str] = set()
        
        for block in custody_blocks:
            if block.hash in processed:
                continue
            
            # Determine from_holder based on reference
            from_holder = None
            if block.reference_hash != GENESIS_HASH:
                ref_block = self.get_block_by_hash(block.reference_hash)
                if ref_block:
                    from_holder = ref_block.author_id
            
            record = CustodyRecord(
                asset_id=asset_id,
                from_holder=from_holder,
                to_holder=block.author_id,
                block_hash=block.hash,
                timestamp=block.timestamp,
                metadata=block.payload
            )
            
            provenance.custody_records.append(record)
            processed.add(block.hash)
        
        # Set current holder as the last in chain
        if provenance.custody_records:
            provenance.current_holder = provenance.custody_records[-1].to_holder
        
        return provenance
    
    # ========================================================================
    # DOCUMENT LOGIC
    # ========================================================================
    
    def apply_document_logic(self, document_hash: str) -> DocumentRecord:
        """
        Get all signatures for a document.
        
        Logic:
        1. Find DOCUMENT blocks that reference this hash
        2. Find SIGN/ACKNOWLEDGE blocks that reference document blocks
        3. Build signature list
        
        Args:
            document_hash: Hash of the document to query
        
        Returns:
            DocumentRecord with all signatures
        
        Example:
            >>> doc = vm.apply_document_logic("sha256:abc123...")
            >>> print(f"Signed by: {doc.signer_ids}")
        """
        record = DocumentRecord(document_hash=document_hash)
        
        # Find the original DOCUMENT block
        doc_blocks: Dict[str, EventBlock] = {}
        
        for chain in self.chains.values():
            for block in chain.get_blocks_by_type(EventType.DOCUMENT):
                payload_hash = block.payload.get("document_hash") or block.payload.get("hash")
                if payload_hash == document_hash:
                    doc_blocks[block.hash] = block
                    
                    # Record author if this is the original
                    if record.author_id is None:
                        record.author_id = block.author_id
                        record.created_at = block.timestamp
        
        # Find signatures (SIGN or ACKNOWLEDGE blocks referencing document blocks)
        for chain in self.chains.values():
            for block in chain.blocks:
                if block.event_type in (EventType.SIGN, EventType.ACKNOWLEDGE):
                    # Check if references a document block
                    if block.reference_hash in doc_blocks:
                        signature = DocumentSignature(
                            signer_id=block.author_id,
                            block_hash=block.hash,
                            timestamp=block.timestamp,
                            metadata=block.payload
                        )
                        record.signatures.append(signature)
        
        return record
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def get_references_to(self, block_hash: str) -> List[EventBlock]:
        """Find all blocks that reference a specific block."""
        references = []
        for chain in self.chains.values():
            for block in chain.blocks:
                if block.reference_hash == block_hash:
                    references.append(block)
        return references
    
    def validate_all_chains(self) -> Dict[str, bool]:
        """Validate all chains and return results."""
        results = {}
        for user_id, chain in self.chains.items():
            try:
                chain.validate_chain()
                results[user_id] = True
            except ChainValidationError:
                results[user_id] = False
        return results


if __name__ == "__main__":
    # Demo: Show state engine in action
    print("=" * 60)
    print("State Engine Demonstration")
    print("=" * 60)
    
    import time
    
    # Create mock chains
    from event_schema import EventChain, EventBlock, EventType, GENESIS_HASH
    
    # Helper to create blocks
    seq_counter = {}
    def create_block(
        author: str, 
        event_type: EventType, 
        prev_hash: str,
        reference_hash: str = GENESIS_HASH,
        payload: Dict = None
    ) -> EventBlock:
        if author not in seq_counter:
            seq_counter[author] = 0
        seq_counter[author] += 1
        
        return EventBlock(
            author_id=author,
            sequence=seq_counter[author],
            event_type=event_type,
            prev_hash=prev_hash,
            reference_hash=reference_hash,
            payload=payload or {},
            signature=f"sig_{author}_{seq_counter[author]}",
            timestamp=time.time()
        )
    
    # Create chains
    cmd_chain = EventChain(user_id="commander")
    s1_chain = EventChain(user_id="soldier_1")
    s2_chain = EventChain(user_id="soldier_2")
    
    # Commander: genesis + order
    cmd_gen = create_block("commander", EventType.GENESIS, GENESIS_HASH)
    cmd_chain.append(cmd_gen)
    
    order = create_block(
        "commander", EventType.COMMAND, cmd_gen.hash,
        payload={"order": "Move to Alpha", "priority": "HIGH"}
    )
    cmd_chain.append(order)
    
    # Soldier 1: genesis + acknowledge
    s1_gen = create_block("soldier_1", EventType.GENESIS, GENESIS_HASH)
    s1_chain.append(s1_gen)
    
    s1_ack = create_block(
        "soldier_1", EventType.ACKNOWLEDGE, s1_gen.hash,
        reference_hash=order.hash,
        payload={"status": "Moving out"}
    )
    s1_chain.append(s1_ack)
    
    # Soldier 2: genesis only (no ack yet)
    s2_gen = create_block("soldier_2", EventType.GENESIS, GENESIS_HASH)
    s2_chain.append(s2_gen)
    
    # Create VM and add chains
    vm = UniversalStateVM()
    vm.add_chain(cmd_chain)
    vm.add_chain(s1_chain)
    vm.add_chain(s2_chain)
    
    # Apply military logic
    status = vm.apply_military_logic()
    
    print("\n📋 Military Status Report:")
    print(f"   Total Orders: {status.total_orders}")
    print(f"   Total Acknowledgements: {status.total_acknowledgements}")
    
    for order_hash, order_status in status.orders.items():
        print(f"\n   Order: {order_status.order_payload.get('order')}")
        print(f"   Acknowledged by: {order_status.acknowledged_by}")
        unacked = status.get_unacknowledged_units(
            order_hash, 
            ["soldier_1", "soldier_2", "soldier_3"]
        )
        print(f"   Pending: {unacked}")
    
    print("\n" + "=" * 60)
    print("State Engine demonstration complete!")
    print("=" * 60)
