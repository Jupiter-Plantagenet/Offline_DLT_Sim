"""
Traffic Generator for the Offline DLT Simulator.

Generates transaction injection events based on traffic primitives.
"""

import random
from dataclasses import dataclass
from typing import List

from ..core.types import Event, EventType, LogicalTime, NodeId, Operation, Transaction
from ..core.scenario import (
    Traffic,
    UniformTraffic,
    HotKeyTraffic,
    PairwiseTraffic,
    CrossPartitionTraffic,
    BurstTraffic,
    ScriptedTraffic,
)


@dataclass
class TrafficGenerator:
    """
    Generates transaction injection events from traffic primitives.
    
    Attributes:
        num_nodes: Number of nodes in the simulation
        rng: Random number generator for deterministic behavior
    """
    num_nodes: int
    rng: random.Random
    
    def generate_events(self, traffic: Traffic) -> List[Event]:
        """
        Generate transaction injection events for a traffic primitive.
        
        Args:
            traffic: Traffic primitive to generate events for
            
        Returns:
            List of TX_INJECT events
        """
        if isinstance(traffic, UniformTraffic):
            return self._generate_uniform(traffic)
        elif isinstance(traffic, HotKeyTraffic):
            return self._generate_hot_key(traffic)
        elif isinstance(traffic, PairwiseTraffic):
            return self._generate_pairwise(traffic)
        elif isinstance(traffic, CrossPartitionTraffic):
            return self._generate_cross_partition(traffic)
        elif isinstance(traffic, BurstTraffic):
            return self._generate_burst(traffic)
        elif isinstance(traffic, ScriptedTraffic):
            return self._generate_scripted(traffic)
        else:
            raise ValueError(f"Unknown traffic type: {type(traffic)}")
    
    def _generate_uniform(self, traffic: UniformTraffic) -> List[Event]:
        """Generate uniform random traffic."""
        events: List[Event] = []
        
        # Determine origin nodes
        origin_nodes = traffic.origin_nodes
        if origin_nodes is None:
            origin_nodes = list(range(self.num_nodes))
        
        # Generate transactions at the specified rate
        duration = traffic.end - traffic.start
        expected_count = int(traffic.rate * duration)
        
        for _ in range(expected_count):
            # Random time within the window
            time = self.rng.randint(traffic.start, traffic.end - 1)
            
            # Random origin node
            origin = self.rng.choice(origin_nodes)
            
            # Random key
            key = f"key_{self.rng.randint(0, traffic.key_space - 1)}"
            
            # Random value
            value = self.rng.randbytes(8)
            
            # Create operation
            op = Operation(op_type="write", key=key, value=value)
            
            events.append(Event(
                time=time,
                event_type=EventType.TX_INJECT,
                target=origin,
                data={"operations": [op]},
            ))
        
        return events
    
    def _generate_hot_key(self, traffic: HotKeyTraffic) -> List[Event]:
        """Generate traffic concentrated on specific keys."""
        events: List[Event] = []
        
        origin_nodes = traffic.origin_nodes
        if origin_nodes is None:
            origin_nodes = list(range(self.num_nodes))
        
        duration = traffic.end - traffic.start
        expected_count = int(traffic.rate * duration)
        
        for _ in range(expected_count):
            time = self.rng.randint(traffic.start, traffic.end - 1)
            origin = self.rng.choice(origin_nodes)
            key = self.rng.choice(traffic.hot_keys)
            value = self.rng.randbytes(8)
            
            op = Operation(op_type="write", key=key, value=value)
            
            events.append(Event(
                time=time,
                event_type=EventType.TX_INJECT,
                target=origin,
                data={"operations": [op]},
            ))
        
        return events
    
    def _generate_pairwise(self, traffic: PairwiseTraffic) -> List[Event]:
        """Generate traffic between specific node pairs."""
        events: List[Event] = []
        
        duration = traffic.end - traffic.start
        expected_per_pair = int(traffic.rate * duration)
        
        for sender, receiver in traffic.pairs:
            for _ in range(expected_per_pair):
                time = self.rng.randint(traffic.start, traffic.end - 1)
                
                # Key includes both sender and receiver
                key = f"pair_{sender}_{receiver}"
                value = self.rng.randbytes(8)
                
                op = Operation(op_type="write", key=key, value=value)
                
                events.append(Event(
                    time=time,
                    event_type=EventType.TX_INJECT,
                    target=sender,
                    data={"operations": [op], "target_node": receiver},
                ))
        
        return events
    
    def _generate_cross_partition(self, traffic: CrossPartitionTraffic) -> List[Event]:
        """Generate traffic from offline nodes targeting online nodes."""
        events: List[Event] = []
        
        duration = traffic.end - traffic.start
        expected_count = int(traffic.rate * duration)
        
        for _ in range(expected_count):
            time = self.rng.randint(traffic.start, traffic.end - 1)
            origin = self.rng.choice(traffic.offline_nodes)
            target = self.rng.choice(traffic.online_nodes)
            
            key = f"cross_{origin}_{target}"
            value = self.rng.randbytes(8)
            
            op = Operation(op_type="write", key=key, value=value)
            
            events.append(Event(
                time=time,
                event_type=EventType.TX_INJECT,
                target=origin,
                data={"operations": [op], "target_node": target},
            ))
        
        return events
    
    def _generate_burst(self, traffic: BurstTraffic) -> List[Event]:
        """Generate a burst of transactions at a specific time."""
        events: List[Event] = []
        
        origin_nodes = traffic.origin_nodes
        if origin_nodes is None:
            origin_nodes = list(range(self.num_nodes))
        
        for i in range(traffic.count):
            origin = self.rng.choice(origin_nodes)
            key = f"key_{self.rng.randint(0, traffic.key_space - 1)}"
            value = self.rng.randbytes(8)
            
            op = Operation(op_type="write", key=key, value=value)
            
            events.append(Event(
                time=traffic.at,
                event_type=EventType.TX_INJECT,
                target=origin,
                data={"operations": [op]},
            ))
        
        return events
    
    def _generate_scripted(self, traffic: ScriptedTraffic) -> List[Event]:
        """Generate exactly specified transactions."""
        events: List[Event] = []
        
        for time, node, operations in traffic.transactions:
            events.append(Event(
                time=time,
                event_type=EventType.TX_INJECT,
                target=node,
                data={"operations": operations},
            ))
        
        return events
