"""
Tests for protocol implementations.
"""

import pytest
from src.core.types import Operation, Transaction, Message, LogicalTime
from src.core.world_config import WorldConfig
from src.core.scenario import Scenario, Isolate, ScriptedTraffic, EventualConsistency
from src.protocols.naive_broadcast import NaiveBroadcastProtocol, NaiveBroadcastState
from src.protocols.example_crdt import CRDTProtocol, CRDTState
from src.engine.simulator import Simulator


class TestNaiveBroadcastProtocol:
    """Tests for the Naive Broadcast Protocol."""
    
    def test_init(self):
        """Test protocol initialization."""
        protocol = NaiveBroadcastProtocol()
        state = protocol.init(0, {})
        
        assert isinstance(state, NaiveBroadcastState)
        assert state.node_id == 0
        assert state.kv_store == {}
        assert state.seen_txs == set()
    
    def test_on_transaction(self):
        """Test handling a local transaction."""
        protocol = NaiveBroadcastProtocol()
        state = protocol.init(0, {})
        
        tx = Transaction.create(
            origin=0,
            created_at=10,
            operations=[Operation("write", "key1", b"value1")],
        )
        
        new_state, messages = protocol.on_transaction(state, tx, 10)
        
        # Transaction should be applied
        assert new_state.kv_store["key1"] == b"value1"
        assert tx.id in new_state.seen_txs
        assert tx.id in new_state.committed_txs
        
        # Should broadcast
        assert len(messages) == 1
        assert messages[0].recipient == "broadcast"
        assert messages[0].msg_type == "tx"
    
    def test_on_message_applies_transaction(self):
        """Test that receiving a transaction message applies it."""
        protocol = NaiveBroadcastProtocol()
        state = protocol.init(1, {})
        
        # Create a transaction from node 0
        tx = Transaction.create(
            origin=0,
            created_at=10,
            operations=[Operation("write", "key1", b"value1")],
        )
        
        # Create message containing the transaction
        import json
        msg = Message.create(
            sender=0,
            recipient=1,
            msg_type="tx",
            payload=json.dumps(tx.to_dict()).encode(),
            sent_at=10,
        )
        
        new_state, messages = protocol.on_message(state, msg, 15)
        
        # Transaction should be applied
        assert new_state.kv_store["key1"] == b"value1"
        assert tx.id in new_state.seen_txs
    
    def test_duplicate_transaction_ignored(self):
        """Test that duplicate transactions are ignored."""
        protocol = NaiveBroadcastProtocol()
        state = protocol.init(0, {})
        
        tx = Transaction.create(
            origin=0,
            created_at=10,
            operations=[Operation("write", "key1", b"value1")],
        )
        
        # Apply once
        state, _ = protocol.on_transaction(state, tx, 10)
        
        # Try to apply again
        state, messages = protocol.on_transaction(state, tx, 20)
        
        # Should not broadcast again
        assert len(messages) == 0
    
    def test_get_state_snapshot(self):
        """Test getting state snapshot."""
        protocol = NaiveBroadcastProtocol()
        state = protocol.init(0, {})
        
        tx = Transaction.create(
            origin=0,
            created_at=10,
            operations=[
                Operation("write", "key1", b"value1"),
                Operation("write", "key2", b"value2"),
            ],
        )
        
        state, _ = protocol.on_transaction(state, tx, 10)
        
        snapshot = protocol.get_state_snapshot(state)
        
        assert snapshot == {"key1": b"value1", "key2": b"value2"}


class TestCRDTProtocol:
    """Tests for the CRDT Protocol."""
    
    def test_init(self):
        """Test protocol initialization."""
        protocol = CRDTProtocol()
        state = protocol.init(0, {})
        
        assert isinstance(state, CRDTState)
        assert state.node_id == 0
        assert state.lww_store == {}
        assert state.lamport_clock == 0
    
    def test_on_transaction_increments_clock(self):
        """Test that transactions increment the Lamport clock."""
        protocol = CRDTProtocol()
        state = protocol.init(0, {})
        
        tx = Transaction.create(
            origin=0,
            created_at=10,
            operations=[Operation("write", "key1", b"value1")],
        )
        
        new_state, _ = protocol.on_transaction(state, tx, 10)
        
        assert new_state.lamport_clock == 1
    
    def test_lww_semantics(self):
        """Test Last-Writer-Wins semantics."""
        protocol = CRDTProtocol()
        state = protocol.init(0, {})
        
        # First write
        tx1 = Transaction.create(
            origin=0,
            created_at=10,
            operations=[Operation("write", "key1", b"value1")],
        )
        state, _ = protocol.on_transaction(state, tx1, 10)
        
        # Second write to same key
        tx2 = Transaction.create(
            origin=0,
            created_at=20,
            operations=[Operation("write", "key1", b"value2")],
        )
        state, _ = protocol.on_transaction(state, tx2, 20)
        
        # Should have the later value
        snapshot = protocol.get_state_snapshot(state)
        assert snapshot["key1"] == b"value2"
    
    def test_merge_prefers_higher_timestamp(self):
        """Test that merge prefers higher timestamps."""
        protocol = CRDTProtocol()
        state = protocol.init(0, {})
        
        # Local write with timestamp 5
        state.lamport_clock = 5
        tx = Transaction.create(
            origin=0,
            created_at=10,
            operations=[Operation("write", "key1", b"local")],
        )
        state, _ = protocol.on_transaction(state, tx, 10)
        
        # Receive remote update with higher timestamp
        import json
        remote_update = {
            "tx_id": "remote_tx",
            "updates": {
                "key1": {
                    "value": b"remote".hex(),
                    "timestamp": 10,
                    "node_id": 1,
                }
            },
            "lamport_clock": 10,
        }
        
        msg = Message.create(
            sender=1,
            recipient=0,
            msg_type="update",
            payload=json.dumps(remote_update).encode(),
            sent_at=20,
        )
        
        state, _ = protocol.on_message(state, msg, 25)
        
        # Should have remote value (higher timestamp)
        snapshot = protocol.get_state_snapshot(state)
        assert snapshot["key1"] == b"remote"


class TestSimulatorIntegration:
    """Integration tests using the full simulator."""
    
    def test_no_partition_achieves_consistency(self):
        """Test that without partitions, nodes achieve consistency."""
        config = WorldConfig(num_nodes=3, max_time=200)
        
        scenario = Scenario(
            name="test_no_partition",
            description="Simple test without partitions",
            partitions=[],
            traffic=[
                ScriptedTraffic(transactions=[
                    (10, 0, [Operation("write", "k1", b"v1")]),
                    (20, 1, [Operation("write", "k2", b"v2")]),
                    (30, 2, [Operation("write", "k3", b"v3")]),
                ]),
            ],
            assertions=[EventualConsistency()],
        )
        
        result = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=NaiveBroadcastProtocol,
            seed=42,
        ).run()
        
        # Should achieve consistency
        assert result.success
        assert result.metrics.final_consistency
        
        # All nodes should have all keys
        for node_id, state in result.final_states.items():
            assert "k1" in state
            assert "k2" in state
            assert "k3" in state
    
    def test_crdt_achieves_consistency_with_partition(self):
        """Test that CRDT protocol achieves consistency even with partitions."""
        config = WorldConfig(num_nodes=4, max_time=300)
        
        scenario = Scenario(
            name="test_crdt_partition",
            description="Test CRDT with partition",
            partitions=[
                Isolate(nodes=[0], start=0, end=100),
            ],
            traffic=[
                ScriptedTraffic(transactions=[
                    (10, 0, [Operation("write", "k1", b"v1")]),  # Offline
                    (20, 1, [Operation("write", "k2", b"v2")]),  # Online
                    (30, 2, [Operation("write", "k3", b"v3")]),  # Online
                ]),
            ],
            assertions=[EventualConsistency(grace_period=150)],
        )
        
        result = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=CRDTProtocol,
            seed=42,
        ).run()
        
        # CRDT should achieve consistency
        assert result.success
        assert result.metrics.final_consistency
    
    def test_deterministic_execution(self):
        """Test that same seed produces identical results."""
        config = WorldConfig(num_nodes=3, max_time=100)
        
        scenario = Scenario(
            name="test_determinism",
            description="Test deterministic execution",
            partitions=[],
            traffic=[
                ScriptedTraffic(transactions=[
                    (10, 0, [Operation("write", "k1", b"v1")]),
                ]),
            ],
            assertions=[],
        )
        
        result1 = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=NaiveBroadcastProtocol,
            seed=12345,
        ).run()
        
        result2 = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=NaiveBroadcastProtocol,
            seed=12345,
        ).run()
        
        # Results should be identical
        assert result1.final_states == result2.final_states
        assert len(result1.event_log) == len(result2.event_log)
    
    def test_metrics_collected(self):
        """Test that metrics are properly collected."""
        config = WorldConfig(num_nodes=3, max_time=100)
        
        scenario = Scenario(
            name="test_metrics",
            description="Test metrics collection",
            partitions=[],
            traffic=[
                ScriptedTraffic(transactions=[
                    (10, 0, [Operation("write", "k1", b"v1")]),
                    (20, 1, [Operation("write", "k2", b"v2")]),
                ]),
            ],
            assertions=[],
        )
        
        result = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=NaiveBroadcastProtocol,
            seed=42,
        ).run()
        
        # Should have created 2 transactions
        assert result.metrics.total_transactions_created == 2
        
        # Should have sent messages (broadcasts)
        assert result.metrics.total_messages_sent > 0
        
        # Should have delivered messages
        assert result.metrics.total_messages_delivered > 0
