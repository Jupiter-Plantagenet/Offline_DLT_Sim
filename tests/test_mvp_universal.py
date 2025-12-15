"""
Tests for the MVP Universal - Hardware-Anchored Event Lattice.

This module tests the core components of the offline state machine:
- TEE Anchor (tee_anchor.py)
- Event Schema (event_schema.py)
- State Engine (state_engine.py)
- Simulation Scenarios (simulation_scenarios.py)
"""

import sys
import os
import time
import hashlib
import json

# Add mvp_universal to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'mvp_universal'))

from tee_anchor import HardwareAnchor, SecurityError, create_anchor
from event_schema import (
    EventBlock, EventChain, EventType, GENESIS_HASH,
    ChainValidationError
)
from state_engine import UniversalStateVM, VotingRule


# ============================================================================
# TEE ANCHOR TESTS
# ============================================================================

class TestTEEAnchor:
    """Tests for the HardwareAnchor (TEE simulation)."""
    
    def test_create_anchor(self):
        """Test creating a new hardware anchor."""
        anchor = create_anchor("test_user")
        assert anchor.user_id == "test_user"
        assert anchor.counter == 0
        assert anchor.public_key is not None
    
    def test_sign_increments_counter(self):
        """Test that signing increments the monotonic counter."""
        anchor = create_anchor("test_user")
        
        sig1, seq1 = anchor.sign("payload1")
        assert seq1 == 1
        assert anchor.counter == 1
        
        sig2, seq2 = anchor.sign("payload2")
        assert seq2 == 2
        assert anchor.counter == 2
    
    def test_different_payloads_different_signatures(self):
        """Test that different payloads produce different signatures."""
        anchor = create_anchor("test_user")
        
        sig1, _ = anchor.sign("payload_a")
        sig2, _ = anchor.sign("payload_b")
        
        assert sig1 != sig2
    
    def test_replay_attack_blocked(self):
        """Test that attempting to reuse a nonce is blocked."""
        anchor = create_anchor("test_user")
        
        # Sign something first
        sig, seq = anchor.sign("legitimate_payload")
        assert seq == 1
        
        # Attempt to reuse the nonce
        try:
            anchor.attempt_replay("evil_payload", seq)
            assert False, "Should have raised SecurityError"
        except SecurityError:
            pass  # Expected
    
    def test_cannot_skip_sequence(self):
        """Test that sequence numbers cannot be skipped."""
        anchor = create_anchor("test_user")
        
        # Sign first
        anchor.sign("payload")
        assert anchor.counter == 1
        
        # Try to skip to sequence 5
        try:
            anchor.attempt_replay("skip_payload", 5)
            assert False, "Should have raised SecurityError"
        except SecurityError:
            pass  # Expected
    
    def test_verify_own_signature(self):
        """Test verifying signatures from own TEE."""
        anchor = create_anchor("test_user")
        
        payload_hash = "test_payload_hash"
        sig, seq = anchor.sign(payload_hash)
        
        # Verify
        result = anchor.verify_signature(payload_hash, seq, sig, "test_user")
        assert result is True


# ============================================================================
# EVENT SCHEMA TESTS
# ============================================================================

class TestEventBlock:
    """Tests for EventBlock structure."""
    
    def test_create_event_block(self):
        """Test creating an event block."""
        block = EventBlock(
            author_id="user_1",
            sequence=1,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload={"message": "test"},
            signature="sig123",
            timestamp=time.time()
        )
        
        assert block.author_id == "user_1"
        assert block.sequence == 1
        assert block.event_type == EventType.GENESIS
    
    def test_block_hash_computation(self):
        """Test that block hash is computed correctly."""
        block = EventBlock(
            author_id="user_1",
            sequence=1,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload={},
            signature="sig",
            timestamp=12345.0
        )
        
        hash1 = block.hash
        assert len(hash1) == 64  # SHA256 hex
        
        # Same block should have same hash
        assert block.hash == hash1
    
    def test_different_blocks_different_hashes(self):
        """Test that different blocks have different hashes."""
        block1 = EventBlock(
            author_id="user_1",
            sequence=1,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload={"a": 1},
            signature="sig1",
            timestamp=12345.0
        )
        
        block2 = EventBlock(
            author_id="user_1",
            sequence=1,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload={"a": 2},  # Different payload
            signature="sig2",
            timestamp=12345.0
        )
        
        assert block1.hash != block2.hash
    
    def test_block_serialization(self):
        """Test block to/from dict serialization."""
        block = EventBlock(
            author_id="user_1",
            sequence=5,
            event_type=EventType.VOTE,
            prev_hash="abc123",
            reference_hash=GENESIS_HASH,
            payload={"vote_for": "Alice"},
            signature="sig",
            timestamp=12345.0
        )
        
        # To dict
        data = block.to_dict()
        assert data["author_id"] == "user_1"
        assert data["sequence"] == 5
        assert data["event_type"] == "vote"
        
        # From dict
        restored = EventBlock.from_dict(data)
        assert restored.author_id == block.author_id
        assert restored.sequence == block.sequence
        assert restored.event_type == block.event_type


class TestEventChain:
    """Tests for EventChain structure."""
    
    def _create_test_block(self, user_id, sequence, prev_hash, event_type=EventType.GENESIS):
        """Helper to create test blocks."""
        return EventBlock(
            author_id=user_id,
            sequence=sequence,
            event_type=event_type,
            prev_hash=prev_hash,
            reference_hash=GENESIS_HASH,
            payload={},
            signature=f"sig_{sequence}",
            timestamp=time.time()
        )
    
    def test_create_chain(self):
        """Test creating an empty chain."""
        chain = EventChain(user_id="user_1")
        assert chain.user_id == "user_1"
        assert chain.length == 0
        assert chain.head is None
    
    def test_append_genesis_block(self):
        """Test appending genesis block."""
        chain = EventChain(user_id="user_1")
        
        genesis = self._create_test_block("user_1", 1, GENESIS_HASH)
        chain.append(genesis)
        
        assert chain.length == 1
        assert chain.head == genesis
    
    def test_append_validates_sequence(self):
        """Test that append validates sequence ordering."""
        chain = EventChain(user_id="user_1")
        
        # Add genesis
        genesis = self._create_test_block("user_1", 1, GENESIS_HASH)
        chain.append(genesis)
        
        # Try to add block with wrong sequence (skip to 3)
        bad_block = self._create_test_block("user_1", 3, genesis.hash, EventType.VOTE)
        
        try:
            chain.append(bad_block)
            assert False, "Should have raised ChainValidationError"
        except ChainValidationError:
            pass  # Expected
    
    def test_append_validates_prev_hash(self):
        """Test that append validates prev_hash linkage."""
        chain = EventChain(user_id="user_1")
        
        # Add genesis
        genesis = self._create_test_block("user_1", 1, GENESIS_HASH)
        chain.append(genesis)
        
        # Try to add block with wrong prev_hash
        bad_block = self._create_test_block("user_1", 2, "wrong_hash", EventType.VOTE)
        
        try:
            chain.append(bad_block)
            assert False, "Should have raised ChainValidationError"
        except ChainValidationError:
            pass  # Expected
    
    def test_append_validates_author(self):
        """Test that append validates author matches chain owner."""
        chain = EventChain(user_id="user_1")
        
        # Try to add block from different author
        wrong_author = self._create_test_block("user_2", 1, GENESIS_HASH)
        
        try:
            chain.append(wrong_author)
            assert False, "Should have raised ChainValidationError"
        except ChainValidationError:
            pass  # Expected
    
    def test_valid_chain_multiple_blocks(self):
        """Test a valid chain with multiple blocks."""
        chain = EventChain(user_id="user_1")
        
        # Genesis
        b1 = self._create_test_block("user_1", 1, GENESIS_HASH)
        chain.append(b1)
        
        # Second block
        b2 = self._create_test_block("user_1", 2, b1.hash, EventType.VOTE)
        chain.append(b2)
        
        # Third block
        b3 = self._create_test_block("user_1", 3, b2.hash, EventType.VOTE)
        chain.append(b3)
        
        assert chain.length == 3
        assert chain.head == b3
        assert chain.validate_chain() is True
    
    def test_get_blocks_by_type(self):
        """Test filtering blocks by event type."""
        chain = EventChain(user_id="user_1")
        
        b1 = self._create_test_block("user_1", 1, GENESIS_HASH, EventType.GENESIS)
        chain.append(b1)
        
        b2 = self._create_test_block("user_1", 2, b1.hash, EventType.VOTE)
        chain.append(b2)
        
        b3 = self._create_test_block("user_1", 3, b2.hash, EventType.VOTE)
        chain.append(b3)
        
        votes = chain.get_blocks_by_type(EventType.VOTE)
        assert len(votes) == 2
        
        genesis = chain.get_blocks_by_type(EventType.GENESIS)
        assert len(genesis) == 1


# ============================================================================
# STATE ENGINE TESTS
# ============================================================================

class TestUniversalStateVM:
    """Tests for the UniversalStateVM."""
    
    def _create_chain_with_blocks(self, user_id, blocks_data):
        """Helper to create a chain with specified blocks."""
        chain = EventChain(user_id=user_id)
        prev_hash = GENESIS_HASH
        
        for i, (event_type, payload, ref_hash) in enumerate(blocks_data, 1):
            block = EventBlock(
                author_id=user_id,
                sequence=i,
                event_type=event_type,
                prev_hash=prev_hash,
                reference_hash=ref_hash or GENESIS_HASH,
                payload=payload,
                signature=f"sig_{i}",
                timestamp=time.time() + i
            )
            chain.blocks.append(block)  # Direct append to skip validation
            prev_hash = block.hash
        
        return chain
    
    def test_create_vm(self):
        """Test creating an empty VM."""
        vm = UniversalStateVM()
        assert len(vm.chains) == 0
    
    def test_add_chain(self):
        """Test adding chains to VM."""
        vm = UniversalStateVM()
        
        chain = EventChain(user_id="user_1")
        vm.add_chain(chain)
        
        assert "user_1" in vm.chains
        assert vm.get_chain("user_1") == chain
    
    def test_voting_logic_single_vote(self):
        """Test voting logic with single votes per user."""
        vm = UniversalStateVM()
        
        # Create voters
        voter1_chain = self._create_chain_with_blocks("voter_1", [
            (EventType.GENESIS, {}, None),
            (EventType.VOTE, {"vote_for": "Alice"}, None),
        ])
        
        voter2_chain = self._create_chain_with_blocks("voter_2", [
            (EventType.GENESIS, {}, None),
            (EventType.VOTE, {"vote_for": "Bob"}, None),
        ])
        
        voter3_chain = self._create_chain_with_blocks("voter_3", [
            (EventType.GENESIS, {}, None),
            (EventType.VOTE, {"vote_for": "Alice"}, None),
        ])
        
        vm.add_chain(voter1_chain)
        vm.add_chain(voter2_chain)
        vm.add_chain(voter3_chain)
        
        tally = vm.apply_voting_logic()
        
        assert tally.candidates["Alice"] == 2
        assert tally.candidates["Bob"] == 1
        assert tally.winner == "Alice"
    
    def test_voting_logic_vote_retraction(self):
        """Test voting logic with vote changes (LAST_VOTE rule)."""
        vm = UniversalStateVM()
        
        # Voter changes their vote
        voter_chain = self._create_chain_with_blocks("voter_1", [
            (EventType.GENESIS, {}, None),
            (EventType.VOTE, {"vote_for": "Alice"}, None),
            (EventType.VOTE, {"vote_for": "Bob"}, None),  # Changed mind
        ])
        
        vm.add_chain(voter_chain)
        
        tally = vm.apply_voting_logic(rule=VotingRule.LAST_VOTE)
        
        assert tally.candidates.get("Alice", 0) == 0
        assert tally.candidates["Bob"] == 1
        assert tally.voter_history["voter_1"] == ["Alice", "Bob"]
    
    def test_voting_logic_first_vote_rule(self):
        """Test voting logic with FIRST_VOTE rule."""
        vm = UniversalStateVM()
        
        voter_chain = self._create_chain_with_blocks("voter_1", [
            (EventType.GENESIS, {}, None),
            (EventType.VOTE, {"vote_for": "Alice"}, None),
            (EventType.VOTE, {"vote_for": "Bob"}, None),
        ])
        
        vm.add_chain(voter_chain)
        
        tally = vm.apply_voting_logic(rule=VotingRule.FIRST_VOTE)
        
        assert tally.candidates["Alice"] == 1
        assert tally.candidates.get("Bob", 0) == 0
    
    def test_military_logic_command_and_ack(self):
        """Test military logic with commands and acknowledgements."""
        vm = UniversalStateVM()
        
        # Commander issues order
        cmd_chain = self._create_chain_with_blocks("commander", [
            (EventType.GENESIS, {}, None),
            (EventType.COMMAND, {"order": "Move to Alpha"}, None),
        ])
        
        # Get the order block hash
        order_hash = cmd_chain.blocks[1].hash
        
        # Soldier acknowledges
        soldier_chain = self._create_chain_with_blocks("soldier_1", [
            (EventType.GENESIS, {}, None),
            (EventType.ACKNOWLEDGE, {"status": "Received"}, order_hash),
        ])
        
        vm.add_chain(cmd_chain)
        vm.add_chain(soldier_chain)
        
        status = vm.apply_military_logic()
        
        assert status.total_orders == 1
        assert status.total_acknowledgements == 1
        assert "soldier_1" in status.orders[order_hash].acknowledged_by
    
    def test_document_logic(self):
        """Test document signature tracking."""
        vm = UniversalStateVM()
        
        doc_hash = "sha256:abc123document"
        
        # Author creates document
        author_chain = self._create_chain_with_blocks("author", [
            (EventType.GENESIS, {}, None),
            (EventType.DOCUMENT, {"document_hash": doc_hash, "title": "Contract"}, None),
        ])
        
        doc_block_hash = author_chain.blocks[1].hash
        
        # Reviewer signs
        reviewer_chain = self._create_chain_with_blocks("reviewer", [
            (EventType.GENESIS, {}, None),
            (EventType.SIGN, {"action": "APPROVED"}, doc_block_hash),
        ])
        
        vm.add_chain(author_chain)
        vm.add_chain(reviewer_chain)
        
        record = vm.apply_document_logic(doc_hash)
        
        assert record.author_id == "author"
        assert record.is_signed_by("reviewer")
        assert len(record.signatures) == 1


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestMVPUniversalIntegration:
    """Full integration tests for the MVP Universal system."""
    
    def test_full_military_scenario(self):
        """Test complete military chain of command flow."""
        # Create nodes with TEE
        commander_tee = create_anchor("commander")
        soldier_tee = create_anchor("soldier")
        
        # Commander creates chain and order
        cmd_chain = EventChain(user_id="commander")
        
        # Genesis for commander
        gen_sig, gen_seq = commander_tee.sign("genesis")
        cmd_genesis = EventBlock(
            author_id="commander",
            sequence=gen_seq,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload={},
            signature=gen_sig,
            timestamp=time.time()
        )
        cmd_chain.append(cmd_genesis)
        
        # Order
        order_payload = {"order": "Advance", "priority": "HIGH"}
        order_sig, order_seq = commander_tee.sign(json.dumps(order_payload))
        order_block = EventBlock(
            author_id="commander",
            sequence=order_seq,
            event_type=EventType.COMMAND,
            prev_hash=cmd_genesis.hash,
            reference_hash=GENESIS_HASH,
            payload=order_payload,
            signature=order_sig,
            timestamp=time.time()
        )
        cmd_chain.append(order_block)
        
        # Soldier creates chain and acknowledges
        sol_chain = EventChain(user_id="soldier")
        
        sol_gen_sig, sol_gen_seq = soldier_tee.sign("genesis")
        sol_genesis = EventBlock(
            author_id="soldier",
            sequence=sol_gen_seq,
            event_type=EventType.GENESIS,
            prev_hash=GENESIS_HASH,
            reference_hash=GENESIS_HASH,
            payload={},
            signature=sol_gen_sig,
            timestamp=time.time()
        )
        sol_chain.append(sol_genesis)
        
        # Acknowledge order
        ack_payload = {"status": "Moving out"}
        ack_sig, ack_seq = soldier_tee.sign(json.dumps(ack_payload))
        ack_block = EventBlock(
            author_id="soldier",
            sequence=ack_seq,
            event_type=EventType.ACKNOWLEDGE,
            prev_hash=sol_genesis.hash,
            reference_hash=order_block.hash,  # Causal link!
            payload=ack_payload,
            signature=ack_sig,
            timestamp=time.time()
        )
        sol_chain.append(ack_block)
        
        # Verify with VM
        vm = UniversalStateVM()
        vm.add_chain(cmd_chain)
        vm.add_chain(sol_chain)
        
        status = vm.apply_military_logic()
        
        assert status.total_orders == 1
        assert status.total_acknowledgements == 1
        assert "soldier" in status.orders[order_block.hash].acknowledged_by
    
    def test_double_vote_attack_blocked(self):
        """Test that TEE prevents double-voting."""
        voter_tee = create_anchor("voter")
        
        # First vote
        sig1, seq1 = voter_tee.sign("vote_alice")
        assert seq1 == 1
        
        # Attacker tries to use same sequence
        try:
            voter_tee.attempt_replay("vote_bob", 1)
            assert False, "Should have blocked replay"
        except SecurityError:
            pass  # Expected
        
        # Legitimate second vote (vote change)
        sig2, seq2 = voter_tee.sign("vote_bob")
        assert seq2 == 2


class TestSimulationScenarios:
    """Test that main simulation scenarios run successfully."""
    
    def test_run_scenario_a(self):
        """Test military scenario runs without errors."""
        from simulation_scenarios import run_scenario_a
        result = run_scenario_a()
        assert result is True
    
    def test_run_scenario_b(self):
        """Test voting scenario runs without errors."""
        from simulation_scenarios import run_scenario_b
        result = run_scenario_b()
        assert result is True
    
    def test_run_scenario_c(self):
        """Test document signing scenario runs without errors."""
        from simulation_scenarios import run_scenario_c
        result = run_scenario_c()
        assert result is True
