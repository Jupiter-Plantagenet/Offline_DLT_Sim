"""
Tests for the network manager.
"""

import random
import pytest
from src.core.types import Message, LogicalTime
from src.core.world_config import WorldConfig, Instant, Uniform
from src.core.scenario import Isolate, Split, Asymmetric
from src.engine.network import NetworkManager


class TestNetworkConnectivity:
    """Tests for network connectivity management."""
    
    def test_initial_full_connectivity(self):
        """Test that all nodes start fully connected."""
        config = WorldConfig(num_nodes=5)
        network = NetworkManager(config, num_nodes=5, rng=random.Random(42))
        
        for i in range(5):
            for j in range(5):
                if i != j:
                    assert network.can_send(i, j)
    
    def test_isolate_partition(self):
        """Test that Isolate partition disconnects nodes."""
        config = WorldConfig(num_nodes=5)
        network = NetworkManager(config, num_nodes=5, rng=random.Random(42))
        
        partition = Isolate(nodes=[0, 1], start=0, end=100)
        events = network.apply_partition(partition, 0)
        
        # Should generate start and end events
        assert len(events) == 2
        
        # Simulate partition start
        network.handle_partition_start({"type": "isolate", "nodes": [0, 1]})
        
        # Isolated nodes can't communicate with anyone
        assert not network.can_send(0, 2)
        assert not network.can_send(2, 0)
        assert not network.can_send(1, 3)
        
        # Non-isolated nodes can still communicate
        assert network.can_send(2, 3)
        assert network.can_send(3, 4)
    
    def test_split_partition(self):
        """Test that Split partition creates two cliques."""
        config = WorldConfig(num_nodes=6)
        network = NetworkManager(config, num_nodes=6, rng=random.Random(42))
        
        partition = Split(group_a=[0, 1, 2], group_b=[3, 4, 5], start=0, end=100)
        network.apply_partition(partition, 0)
        network.handle_partition_start({
            "type": "split",
            "group_a": [0, 1, 2],
            "group_b": [3, 4, 5],
        })
        
        # Within group_a
        assert network.can_send(0, 1)
        assert network.can_send(1, 2)
        
        # Within group_b
        assert network.can_send(3, 4)
        assert network.can_send(4, 5)
        
        # Between groups - blocked
        assert not network.can_send(0, 3)
        assert not network.can_send(2, 5)
        assert not network.can_send(4, 1)
    
    def test_asymmetric_partition(self):
        """Test that Asymmetric partition creates one-way communication."""
        config = WorldConfig(num_nodes=3)
        network = NetworkManager(config, num_nodes=3, rng=random.Random(42))
        
        partition = Asymmetric(sender=0, receiver=1, start=0, end=100)
        network.apply_partition(partition, 0)
        network.handle_partition_start({
            "type": "asymmetric",
            "sender": 0,
            "receiver": 1,
        })
        
        # 0 can send to 1
        assert network.can_send(0, 1)
        
        # 1 cannot send to 0
        assert not network.can_send(1, 0)
        
        # Other connections unaffected
        assert network.can_send(0, 2)
        assert network.can_send(2, 0)
    
    def test_partition_end_restores_connectivity(self):
        """Test that ending a partition restores connectivity."""
        config = WorldConfig(num_nodes=4)
        network = NetworkManager(config, num_nodes=4, rng=random.Random(42))
        
        # Start partition
        network.handle_partition_start({"type": "isolate", "nodes": [0, 1]})
        assert not network.can_send(0, 2)
        
        # End partition
        reconnected = network.handle_partition_end({"type": "isolate", "nodes": [0, 1]})
        
        assert 0 in reconnected
        assert 1 in reconnected
        assert network.can_send(0, 2)
        assert network.can_send(2, 0)


class TestMessageDelivery:
    """Tests for message delivery."""
    
    def test_instant_delivery(self):
        """Test instant message delivery."""
        config = WorldConfig(num_nodes=3, latency=Instant())
        network = NetworkManager(config, num_nodes=3, rng=random.Random(42))
        
        msg = Message.create(
            sender=0,
            recipient=1,
            msg_type="test",
            payload=b"hello",
            sent_at=10,
        )
        
        events = network.send_message(msg, 10)
        
        assert len(events) == 1
        assert events[0].time == 10  # Instant delivery
        assert events[0].target == 1
    
    def test_broadcast_delivery(self):
        """Test broadcast message delivery."""
        config = WorldConfig(num_nodes=4, latency=Instant())
        network = NetworkManager(config, num_nodes=4, rng=random.Random(42))
        
        msg = Message.create(
            sender=0,
            recipient="broadcast",
            msg_type="test",
            payload=b"hello",
            sent_at=10,
        )
        
        events = network.send_message(msg, 10)
        
        # Should deliver to all nodes except sender
        assert len(events) == 3
        targets = {e.target for e in events}
        assert targets == {1, 2, 3}
    
    def test_message_not_delivered_when_partitioned(self):
        """Test that messages are not delivered across partitions."""
        config = WorldConfig(num_nodes=3, latency=Instant())
        network = NetworkManager(config, num_nodes=3, rng=random.Random(42))
        
        # Partition node 0
        network.handle_partition_start({"type": "isolate", "nodes": [0]})
        
        msg = Message.create(
            sender=0,
            recipient=1,
            msg_type="test",
            payload=b"hello",
            sent_at=10,
        )
        
        events = network.send_message(msg, 10)
        
        # Message should not be delivered
        assert len(events) == 0
    
    def test_message_loss(self):
        """Test message loss rate."""
        config = WorldConfig(num_nodes=2, latency=Instant(), message_loss_rate=1.0)
        network = NetworkManager(config, num_nodes=2, rng=random.Random(42))
        
        msg = Message.create(
            sender=0,
            recipient=1,
            msg_type="test",
            payload=b"hello",
            sent_at=10,
        )
        
        events = network.send_message(msg, 10)
        
        # 100% loss rate means no delivery
        assert len(events) == 0
    
    def test_latency_applied(self):
        """Test that latency is applied to message delivery."""
        config = WorldConfig(num_nodes=2, latency=Uniform(5, 10))
        network = NetworkManager(config, num_nodes=2, rng=random.Random(42))
        
        msg = Message.create(
            sender=0,
            recipient=1,
            msg_type="test",
            payload=b"hello",
            sent_at=10,
        )
        
        events = network.send_message(msg, 10)
        
        assert len(events) == 1
        assert events[0].time >= 15  # 10 + min latency of 5
        assert events[0].time <= 20  # 10 + max latency of 10


class TestHelperMethods:
    """Tests for network helper methods."""
    
    def test_get_reachable_peers(self):
        """Test getting reachable peers."""
        config = WorldConfig(num_nodes=5)
        network = NetworkManager(config, num_nodes=5, rng=random.Random(42))
        
        # Initially all peers are reachable
        peers = network.get_reachable_peers(0)
        assert set(peers) == {1, 2, 3, 4}
        
        # After partition
        network.handle_partition_start({"type": "isolate", "nodes": [0]})
        peers = network.get_reachable_peers(0)
        assert peers == []
    
    def test_get_unreachable_peers(self):
        """Test getting unreachable peers."""
        config = WorldConfig(num_nodes=5)
        network = NetworkManager(config, num_nodes=5, rng=random.Random(42))
        
        # Initially no peers are unreachable
        peers = network.get_unreachable_peers(0)
        assert peers == []
        
        # After partition
        network.handle_partition_start({"type": "isolate", "nodes": [0]})
        peers = network.get_unreachable_peers(0)
        assert set(peers) == {1, 2, 3, 4}
