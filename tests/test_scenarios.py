"""
Tests for built-in scenarios.
"""

import pytest
from src.core.world_config import WorldConfig
from src.protocols.naive_broadcast import NaiveBroadcastProtocol
from src.protocols.example_crdt import CRDTProtocol
from src.engine.simulator import Simulator
from scenarios.builtin import SCENARIOS


class TestBuiltinScenarios:
    """Tests for built-in scenarios."""
    
    def test_all_scenarios_execute(self):
        """Test that all built-in scenarios execute without errors."""
        config = WorldConfig(num_nodes=10, max_time=600)
        
        for name, scenario in SCENARIOS.items():
            result = Simulator(
                world_config=config,
                scenario=scenario,
                protocol_class=CRDTProtocol,
                seed=42,
            ).run()
            
            # Should complete without errors
            assert result is not None
            assert result.metrics is not None
            assert result.event_log is not None
    
    def test_clean_partition_no_traffic(self):
        """Test the clean_partition_no_traffic scenario."""
        config = WorldConfig(num_nodes=10, max_time=300)
        scenario = SCENARIOS["clean_partition_no_traffic"]
        
        result = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=CRDTProtocol,
            seed=42,
        ).run()
        
        # CRDT should achieve consistency
        assert result.success
        
        # Should have created 6 transactions
        assert result.metrics.total_transactions_created == 6
    
    def test_network_split_with_crdt(self):
        """Test network_split scenario with CRDT protocol."""
        config = WorldConfig(num_nodes=10, max_time=400)
        scenario = SCENARIOS["network_split"]
        
        result = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=CRDTProtocol,
            seed=42,
        ).run()
        
        # CRDT should achieve consistency after split heals
        assert result.metrics.final_consistency
    
    def test_hot_key_conflict(self):
        """Test hot_key_conflict scenario."""
        config = WorldConfig(num_nodes=10, max_time=400)
        scenario = SCENARIOS["hot_key_conflict"]
        
        result = Simulator(
            world_config=config,
            scenario=scenario,
            protocol_class=CRDTProtocol,
            seed=42,
        ).run()
        
        # Should have transactions on hot keys
        assert result.metrics.total_transactions_created > 0


class TestScenarioAssertions:
    """Tests for scenario assertions."""
    
    def test_eventual_consistency_assertion(self):
        """Test that EventualConsistency assertion works correctly."""
        from src.core.scenario import Scenario, ScriptedTraffic, EventualConsistency
        from src.core.types import Operation
        
        config = WorldConfig(num_nodes=3, max_time=100)
        
        # Scenario that should achieve consistency
        scenario = Scenario(
            name="test_consistency",
            description="Test",
            partitions=[],
            traffic=[
                ScriptedTraffic(transactions=[
                    (10, 0, [Operation("write", "k1", b"v1")]),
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
        
        assert "EventualConsistency" in result.assertion_details
        assert result.assertion_details["EventualConsistency"].passed
