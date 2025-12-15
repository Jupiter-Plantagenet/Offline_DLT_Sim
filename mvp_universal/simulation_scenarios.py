"""
Simulation Scenarios - Proof of Concept

This module demonstrates the Hardware-Anchored Event Lattice in action
through three distinct offline scenarios:

SCENARIO A: MILITARY CHAIN OF COMMAND
    Commander issues orders, soldiers acknowledge, proving non-repudiation.

SCENARIO B: VOTING WITH ATTACK PREVENTION
    Voter casts vote, attacker attempts nonce reuse, system prevents it.
    Then voter legitimately changes their vote.

SCENARIO C: DOCUMENT SIGNING
    Author creates document, reviewer signs it, proving agreement.

Each scenario demonstrates:
1. Event creation with TEE-backed signing
2. Causal linking via reference_hash
3. State derivation via UniversalStateVM
4. Attack prevention via monotonic counter
"""

import time
import hashlib
import json
from typing import Dict, List, Optional

from tee_anchor import HardwareAnchor, SecurityError, create_anchor
from event_schema import (
    EventBlock, EventChain, EventType, GENESIS_HASH,
    ChainValidationError
)
from state_engine import UniversalStateVM, VotingRule


# ============================================================================
# NODE CLASS - Combines TEE + Chain Management
# ============================================================================

class Node:
    """
    A node in the offline network.
    
    Combines:
    - TEE for signing (HardwareAnchor)
    - Personal chain (EventChain)
    - Knowledge of peer chains (for state derivation)
    
    This represents a physical device (phone, tablet, IoT device) that
    can participate in the offline network.
    """
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.tee = create_anchor(user_id)
        self.my_chain = EventChain(user_id=user_id)
        self.peer_chains: Dict[str, EventChain] = {}
        
        # Initialize with genesis block
        self._create_genesis()
    
    def _create_genesis(self) -> EventBlock:
        """Create the genesis block for this node's chain."""
        payload = {
            "type": "genesis",
            "message": f"Chain initialized for {self.user_id}",
            "public_key": self.tee.public_key
        }
        
        payload_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()
        
        signature, sequence = self.tee.sign(payload_hash)
        
        genesis = EventBlock(
            author_id=self.user_id,
            sequence=sequence,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload=payload,
            signature=signature,
            timestamp=time.time()
        )
        
        self.my_chain.append(genesis)
        return genesis
    
    def create_event(
        self,
        event_type: EventType,
        payload: Dict,
        reference_hash: str = GENESIS_HASH
    ) -> EventBlock:
        """
        Create and sign a new event block.
        
        Args:
            event_type: Type of event
            payload: Event-specific data
            reference_hash: Hash of block being referenced (causal link)
        
        Returns:
            The created EventBlock (also appended to chain)
        """
        # Compute payload hash for signing
        payload_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()
        
        # Sign with TEE (increments monotonic counter)
        signature, sequence = self.tee.sign(payload_hash)
        
        # Create block
        block = EventBlock(
            author_id=self.user_id,
            sequence=sequence,
            event_type=event_type,
            prev_hash=self.my_chain.head_hash,
            reference_hash=reference_hash,
            payload=payload,
            signature=signature,
            timestamp=time.time()
        )
        
        # Append to chain
        self.my_chain.append(block)
        
        return block
    
    def receive_chain(self, chain: EventChain) -> bool:
        """
        Receive and store a peer's chain (gossip).
        
        Args:
            chain: The chain to store
        
        Returns:
            True if chain was accepted, False if rejected
        """
        try:
            # Validate chain integrity
            chain.validate_chain()
            
            # Store (or update if longer)
            existing = self.peer_chains.get(chain.user_id)
            if existing is None or chain.length > existing.length:
                self.peer_chains[chain.user_id] = chain
                return True
            return False
        except ChainValidationError:
            return False
    
    def get_state_vm(self) -> UniversalStateVM:
        """Get a StateVM with all known chains."""
        vm = UniversalStateVM()
        vm.add_chain(self.my_chain)
        for chain in self.peer_chains.values():
            vm.add_chain(chain)
        return vm


class MuleNode:
    """
    A "mule" that carries data between disconnected groups.
    
    In offline scenarios, connectivity is achieved by physical
    movement of devices. A MuleNode simulates this by:
    1. Collecting chains from one group
    2. "Traveling" (simulated)
    3. Dispensing chains to another group
    """
    
    def __init__(self, mule_id: str = "mule"):
        self.mule_id = mule_id
        self.collected_chains: Dict[str, EventChain] = {}
    
    def collect(self, nodes: List[Node]) -> int:
        """
        Collect chains from a group of nodes.
        
        Args:
            nodes: List of nodes to collect from
        
        Returns:
            Number of chains collected
        """
        for node in nodes:
            # Collect the node's chain
            self.collected_chains[node.user_id] = node.my_chain
            
            # Also collect any peer chains the node knows
            for user_id, chain in node.peer_chains.items():
                if user_id not in self.collected_chains:
                    self.collected_chains[user_id] = chain
                elif chain.length > self.collected_chains[user_id].length:
                    self.collected_chains[user_id] = chain
        
        return len(self.collected_chains)
    
    def dispense(self, nodes: List[Node]) -> Dict[str, int]:
        """
        Dispense collected chains to a group of nodes.
        
        Args:
            nodes: List of nodes to dispense to
        
        Returns:
            Dict of node_id -> number of chains received
        """
        results = {}
        for node in nodes:
            received = 0
            for user_id, chain in self.collected_chains.items():
                if user_id != node.user_id:  # Don't send node its own chain
                    if node.receive_chain(chain):
                        received += 1
            results[node.user_id] = received
        return results


# ============================================================================
# SCENARIO A: MILITARY CHAIN OF COMMAND
# ============================================================================

def run_scenario_a():
    """
    Scenario A: The "Chain of Command" (Military)
    
    1. Commander issues an order
    2. Mule delivers order to soldiers
    3. Soldiers acknowledge
    4. Verify non-repudiation via StateVM
    """
    print("\n" + "=" * 60)
    print("SCENARIO A: Military Chain of Command")
    print("=" * 60)
    
    # Create nodes
    print("\n📍 Creating nodes...")
    commander = Node("commander_hq")
    soldier1 = Node("soldier_alpha")
    soldier2 = Node("soldier_bravo")
    soldier3 = Node("soldier_charlie")
    
    soldiers = [soldier1, soldier2, soldier3]
    print(f"   Created: commander_hq, soldier_alpha, soldier_bravo, soldier_charlie")
    
    # Commander issues order
    print("\n📢 Commander issues order...")
    order_payload = {
        "order": "Move to Grid Reference Alpha-7",
        "priority": "HIGH",
        "deadline": "1400 hours"
    }
    order_block = commander.create_event(
        EventType.COMMAND,
        order_payload
    )
    print(f"   Order issued: {order_payload['order']}")
    print(f"   Order hash: {order_block.hash[:16]}...")
    
    # Mule delivers to soldiers
    print("\n🚚 Mule collects from HQ and delivers to soldiers...")
    mule = MuleNode("mule_001")
    mule.collect([commander])
    mule.dispense(soldiers)
    print(f"   Delivered commander's chain to all soldiers")
    
    # Soldiers acknowledge
    print("\n✅ Soldiers acknowledge order...")
    
    # Soldier 1 acknowledges
    ack1_payload = {"status": "Order received", "eta": "15 minutes"}
    ack1 = soldier1.create_event(
        EventType.ACKNOWLEDGE,
        ack1_payload,
        reference_hash=order_block.hash  # CAUSAL LINK!
    )
    print(f"   soldier_alpha acknowledged (ref: {order_block.hash[:16]}...)")
    
    # Soldier 2 acknowledges
    ack2_payload = {"status": "En route", "eta": "20 minutes"}
    ack2 = soldier2.create_event(
        EventType.ACKNOWLEDGE,
        ack2_payload,
        reference_hash=order_block.hash
    )
    print(f"   soldier_bravo acknowledged")
    
    # Soldier 3 does NOT acknowledge (simulating delay/failure)
    print(f"   soldier_charlie: NO ACKNOWLEDGEMENT (delayed)")
    
    # Mule returns to HQ with soldier chains
    print("\n🚚 Mule returns to HQ with acknowledgements...")
    mule.collect(soldiers)
    mule.dispense([commander])
    
    # Verify with StateVM
    print("\n📊 Verifying with StateVM...")
    vm = commander.get_state_vm()
    status = vm.apply_military_logic()
    
    print(f"\n   📋 MILITARY STATUS REPORT:")
    print(f"   Total orders: {status.total_orders}")
    print(f"   Total acknowledgements: {status.total_acknowledgements}")
    
    for order_hash, order_status in status.orders.items():
        print(f"\n   Order: '{order_status.order_payload['order']}'")
        print(f"   Acknowledged by: {order_status.acknowledged_by}")
        unacked = status.get_unacknowledged_units(
            order_hash,
            [s.user_id for s in soldiers]
        )
        print(f"   Pending: {unacked}")
    
    # Assertions
    assert status.total_orders == 1, "Should have 1 order"
    assert status.total_acknowledgements == 2, "Should have 2 acknowledgements"
    assert "soldier_alpha" in status.orders[order_block.hash].acknowledged_by
    assert "soldier_bravo" in status.orders[order_block.hash].acknowledged_by
    assert "soldier_charlie" not in status.orders[order_block.hash].acknowledged_by
    
    print("\n✅ SCENARIO A PASSED: Non-repudiation verified!")
    return True


# ============================================================================
# SCENARIO B: VOTING WITH ATTACK PREVENTION
# ============================================================================

def run_scenario_b():
    """
    Scenario B: The "Conflict" (Voting)
    
    1. Voter casts vote for Alice
    2. Attacker (same voter) tries to reuse nonce for vote for Bob
    3. TEE blocks the attack
    4. Voter legitimately changes vote to Bob
    5. Verify final tally uses last vote
    """
    print("\n" + "=" * 60)
    print("SCENARIO B: Voting with Attack Prevention")
    print("=" * 60)
    
    # Create voters
    print("\n📍 Creating voters...")
    voter_x = Node("voter_x")
    voter_y = Node("voter_y")
    voter_z = Node("voter_z")
    print(f"   Created: voter_x, voter_y, voter_z")
    
    # Initial votes
    print("\n🗳️ Initial voting round...")
    
    # Voter X votes for Alice
    vote_x1 = voter_x.create_event(
        EventType.VOTE,
        {"proposal_id": "election_2025", "vote_for": "Alice"}
    )
    print(f"   voter_x votes for Alice (seq: {vote_x1.sequence})")
    
    # Voter Y votes for Bob
    vote_y = voter_y.create_event(
        EventType.VOTE,
        {"proposal_id": "election_2025", "vote_for": "Bob"}
    )
    print(f"   voter_y votes for Bob (seq: {vote_y.sequence})")
    
    # Voter Z votes for Alice
    vote_z = voter_z.create_event(
        EventType.VOTE,
        {"proposal_id": "election_2025", "vote_for": "Alice"}
    )
    print(f"   voter_z votes for Alice (seq: {vote_z.sequence})")
    
    # ATTACK: Voter X tries to create fake vote with same nonce
    print("\n🔴 ATTACK: Voter X attempts to reuse nonce...")
    attack_blocked = False
    try:
        # Simulate attack by trying to use attempt_replay
        voter_x.tee.attempt_replay("fake_vote_hash", vote_x1.sequence)
    except SecurityError as e:
        attack_blocked = True
        print(f"   ❌ BLOCKED: {str(e)[:60]}...")
    
    assert attack_blocked, "Attack should have been blocked!"
    print("   ✅ TEE prevented nonce reuse attack!")
    
    # Voter X legitimately changes vote
    print("\n🔄 Voter X legitimately changes vote to Bob...")
    vote_x2 = voter_x.create_event(
        EventType.VOTE,
        {"proposal_id": "election_2025", "vote_for": "Bob"}
    )
    print(f"   voter_x votes for Bob (seq: {vote_x2.sequence})")
    
    # Collect all votes
    print("\n📊 Counting votes...")
    vm = UniversalStateVM()
    vm.add_chain(voter_x.my_chain)
    vm.add_chain(voter_y.my_chain)
    vm.add_chain(voter_z.my_chain)
    
    # Count with LAST_VOTE rule (allows vote change)
    tally = vm.apply_voting_logic(
        proposal_id="election_2025",
        rule=VotingRule.LAST_VOTE
    )
    
    print(f"\n   📋 VOTE TALLY (Last Vote Rule):")
    print(f"   Alice: {tally.candidates.get('Alice', 0)} votes")
    print(f"   Bob: {tally.candidates.get('Bob', 0)} votes")
    print(f"   Winner: {tally.winner}")
    
    print(f"\n   Voter history:")
    for voter_id, votes in tally.voter_history.items():
        print(f"   {voter_id}: {' → '.join(votes)}")
    
    # Assertions
    assert tally.candidates.get("Alice", 0) == 1, "Alice should have 1 vote"
    assert tally.candidates.get("Bob", 0) == 2, "Bob should have 2 votes"
    assert tally.winner == "Bob", "Bob should win"
    
    print("\n✅ SCENARIO B PASSED: Attack blocked, vote change allowed!")
    return True


# ============================================================================
# SCENARIO C: DOCUMENT SIGNING
# ============================================================================

def run_scenario_c():
    """
    Scenario C: Document Signing
    
    1. Author creates a document (hash)
    2. Reviewer signs it (references author's block)
    3. Verify cryptographic binding
    """
    print("\n" + "=" * 60)
    print("SCENARIO C: Document Signing")
    print("=" * 60)
    
    # Create nodes
    print("\n📍 Creating nodes...")
    author = Node("author_legal")
    reviewer = Node("reviewer_compliance")
    witness = Node("witness_notary")
    print(f"   Created: author_legal, reviewer_compliance, witness_notary")
    
    # Author creates document
    print("\n📄 Author creates document...")
    document_content = "CONTRACT: Agreement for services..."
    document_hash = hashlib.sha256(document_content.encode()).hexdigest()
    
    doc_block = author.create_event(
        EventType.DOCUMENT,
        {
            "document_hash": document_hash,
            "title": "Service Agreement v1.0",
            "version": 1
        }
    )
    print(f"   Document created: 'Service Agreement v1.0'")
    print(f"   Document hash: {document_hash[:16]}...")
    print(f"   Block hash: {doc_block.hash[:16]}...")
    
    # Share with reviewer
    print("\n📤 Sharing document with reviewer...")
    mule = MuleNode()
    mule.collect([author])
    mule.dispense([reviewer, witness])
    
    # Reviewer signs
    print("\n✍️ Reviewer signs document...")
    sign_block = reviewer.create_event(
        EventType.SIGN,
        {
            "action": "APPROVED",
            "comment": "Reviewed and approved for execution"
        },
        reference_hash=doc_block.hash  # References author's document block!
    )
    print(f"   Reviewer signed (ref: {doc_block.hash[:16]}...)")
    
    # Witness also signs
    print("\n✍️ Witness signs document...")
    witness_block = witness.create_event(
        EventType.SIGN,
        {
            "action": "WITNESSED",
            "comment": "Witnessed signature process"
        },
        reference_hash=doc_block.hash
    )
    print(f"   Witness signed (ref: {doc_block.hash[:16]}...)")
    
    # Collect signatures back to author
    print("\n📥 Collecting signatures...")
    mule.collect([reviewer, witness])
    mule.dispense([author])
    
    # Verify with StateVM
    print("\n📊 Verifying document signatures...")
    vm = author.get_state_vm()
    doc_record = vm.apply_document_logic(document_hash)
    
    print(f"\n   📋 DOCUMENT SIGNATURE RECORD:")
    print(f"   Document: {document_hash[:16]}...")
    print(f"   Author: {doc_record.author_id}")
    print(f"   Signers: {doc_record.signer_ids}")
    
    for sig in doc_record.signatures:
        print(f"\n   Signature by: {sig.signer_id}")
        print(f"   Action: {sig.metadata.get('action')}")
        print(f"   Comment: {sig.metadata.get('comment')}")
    
    # Assertions
    assert doc_record.author_id == "author_legal"
    assert doc_record.is_signed_by("reviewer_compliance")
    assert doc_record.is_signed_by("witness_notary")
    assert len(doc_record.signatures) == 2
    
    print("\n✅ SCENARIO C PASSED: Document signatures verified!")
    return True


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def run_all_scenarios():
    """Run all three scenarios and report results."""
    print("\n" + "=" * 70)
    print(" HARDWARE-ANCHORED EVENT LATTICE - SIMULATION SCENARIOS ")
    print("=" * 70)
    
    results = {}
    
    try:
        results["A: Military"] = run_scenario_a()
    except Exception as e:
        print(f"\n❌ SCENARIO A FAILED: {e}")
        results["A: Military"] = False
    
    try:
        results["B: Voting"] = run_scenario_b()
    except Exception as e:
        print(f"\n❌ SCENARIO B FAILED: {e}")
        results["B: Voting"] = False
    
    try:
        results["C: Documents"] = run_scenario_c()
    except Exception as e:
        print(f"\n❌ SCENARIO C FAILED: {e}")
        results["C: Documents"] = False
    
    # Summary
    print("\n" + "=" * 70)
    print(" SIMULATION RESULTS ")
    print("=" * 70)
    
    all_passed = all(results.values())
    
    for scenario, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"   {scenario}: {status}")
    
    print("\n" + "-" * 70)
    if all_passed:
        print(" ✅ ALL SCENARIOS PASSED!")
        print(" The Hardware-Anchored Event Lattice works as designed.")
    else:
        print(" ❌ SOME SCENARIOS FAILED!")
        print(" Review the output above for details.")
    print("=" * 70 + "\n")
    
    return all_passed


if __name__ == "__main__":
    success = run_all_scenarios()
    exit(0 if success else 1)
