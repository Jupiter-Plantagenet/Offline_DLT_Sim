"""
Main Simulator for the Offline DLT Simulator.

The Simulator orchestrates the entire simulation by:
1. Loading WorldConfig, Scenario, and Protocol
2. Executing the event loop
3. Collecting metrics
4. Evaluating assertions
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type

from ..core.types import (
    Event,
    EventType,
    Key,
    LogicalTime,
    Message,
    NodeId,
    Operation,
    Transaction,
)
from ..core.world_config import WorldConfig
from ..core.scenario import Scenario
from ..core.protocol import Protocol, ProtocolState
from ..metrics.collector import MetricsCollector
from ..metrics.analyzer import SimulationMetrics, compute_metrics
from ..metrics.assertions import AssertionResult, evaluate_assertions
from .event_loop import EventLoop
from .network import NetworkManager
from .traffic import TrafficGenerator


@dataclass
class SimulationResult:
    """
    Result of a simulation run.
    
    Attributes:
        success: True if all assertions passed
        metrics: Computed simulation metrics
        event_log: Complete event history
        final_states: Final key-value state of each node
        assertion_details: Per-assertion results with details
    """
    success: bool
    metrics: SimulationMetrics
    event_log: List[Dict[str, Any]]
    final_states: Dict[NodeId, Dict[Key, bytes]]
    assertion_details: Dict[str, AssertionResult]


class Simulator:
    """
    Main simulation orchestrator.
    
    The Simulator brings together all components:
    - Event loop for discrete-event simulation
    - Network manager for connectivity and message delivery
    - Traffic generator for transaction injection
    - Metrics collector for logging and analysis
    - Protocol instances for each node
    
    Usage:
        result = Simulator(
            world_config=WorldConfig.EASY(),
            scenario=SCENARIOS['clean_partition_no_traffic'],
            protocol_class=NaiveBroadcastProtocol,
        ).run()
    """
    
    def __init__(
        self,
        world_config: WorldConfig,
        scenario: Scenario,
        protocol_class: Type[Protocol],
        protocol_config: Optional[Dict[str, Any]] = None,
        seed: Optional[int] = None,
    ):
        """
        Initialize the simulator.
        
        Args:
            world_config: Configuration for the simulation world
            scenario: Scenario to execute
            protocol_class: Protocol implementation to use
            protocol_config: Optional protocol-specific configuration
            seed: Random seed for reproducibility (None = random)
        """
        # Apply scenario overrides to world config
        if scenario.world_overrides:
            for key, value in scenario.world_overrides.items():
                if hasattr(world_config, key):
                    setattr(world_config, key, value)
        
        self.world_config = world_config
        self.scenario = scenario
        self.protocol_class = protocol_class
        self.protocol_config = protocol_config or {}
        
        # Initialize random number generator
        self.seed = seed if seed is not None else random.randint(0, 2**32 - 1)
        self.rng = random.Random(self.seed)
        
        # Initialize components
        self.event_loop = EventLoop(max_time=world_config.max_time)
        self.network = NetworkManager(
            config=world_config,
            num_nodes=world_config.num_nodes,
            rng=random.Random(self.seed),
        )
        self.traffic_gen = TrafficGenerator(
            num_nodes=world_config.num_nodes,
            rng=random.Random(self.seed + 1),
        )
        self.metrics = MetricsCollector()
        
        # Initialize protocol instances
        self.protocol = protocol_class()
        self.node_states: Dict[NodeId, ProtocolState] = {}
        
        # Track seen messages for deduplication
        self._seen_messages: Dict[NodeId, set] = {
            i: set() for i in range(world_config.num_nodes)
        }
        
        self._initialized = False
    
    def _initialize(self) -> None:
        """Initialize the simulation."""
        if self._initialized:
            return
        
        # Initialize node states
        for node_id in range(self.world_config.num_nodes):
            state = self.protocol.init(node_id, self.protocol_config)
            self.node_states[node_id] = state
            self.metrics.log_event(0, "node_init", node_id, {})
        
        # Schedule tick events for all nodes
        for node_id in range(self.world_config.num_nodes):
            for tick_time in range(
                self.world_config.tick_rate,
                self.world_config.max_time,
                self.world_config.tick_rate,
            ):
                self.event_loop.schedule(Event(
                    time=tick_time,
                    event_type=EventType.NODE_TICK,
                    target=node_id,
                    data=None,
                ))
        
        # Schedule partition events
        for partition in self.scenario.partitions:
            events = self.network.apply_partition(partition, 0)
            self.event_loop.schedule_many(events)
        
        # Schedule traffic events
        for traffic in self.scenario.traffic:
            events = self.traffic_gen.generate_events(traffic)
            self.event_loop.schedule_many(events)
        
        self._initialized = True
    
    def run(self) -> SimulationResult:
        """
        Execute the full simulation.
        
        Returns:
            SimulationResult with metrics, logs, and assertion results
        """
        self._initialize()
        
        # Run the event loop
        self.event_loop.run_all(self._handle_event)
        
        # Collect final states
        final_states: Dict[NodeId, Dict[Key, bytes]] = {}
        for node_id, state in self.node_states.items():
            final_states[node_id] = self.protocol.get_state_snapshot(state)
        
        # Compute metrics
        metrics = compute_metrics(
            self.metrics.get_log(),
            final_states,
            self.world_config,
        )
        
        # Evaluate assertions
        assertion_results = evaluate_assertions(
            self.scenario.assertions,
            self.metrics.get_log(),
            final_states,
            metrics,
        )
        
        # Check if all assertions passed
        success = all(r.passed for r in assertion_results.values())
        
        return SimulationResult(
            success=success,
            metrics=metrics,
            event_log=[e.to_dict() for e in self.metrics.get_log()],
            final_states=final_states,
            assertion_details=assertion_results,
        )
    
    def run_until(self, time: LogicalTime) -> None:
        """
        Run simulation until the specified time.
        
        Useful for debugging and step-by-step analysis.
        
        Args:
            time: Time to run until
        """
        self._initialize()
        self.event_loop.run_until(time, self._handle_event)
    
    def step(self) -> Optional[Event]:
        """
        Execute a single event.
        
        Returns:
            The event that was processed, or None if simulation complete
        """
        self._initialize()
        
        event = self.event_loop.pop()
        if event is None:
            return None
        
        new_events = self._handle_event(event)
        self.event_loop.schedule_many(new_events)
        return event
    
    def get_node_state(self, node_id: NodeId) -> ProtocolState:
        """
        Get the current state of a node.
        
        Args:
            node_id: ID of the node
            
        Returns:
            Current protocol state
        """
        return self.node_states[node_id]
    
    def inject_event(self, event: Event) -> None:
        """
        Manually inject an event into the simulation.
        
        Useful for testing specific scenarios.
        
        Args:
            event: Event to inject
        """
        self._initialize()
        self.event_loop.schedule(event)
    
    def _handle_event(self, event: Event) -> List[Event]:
        """
        Handle a single event and return any new events to schedule.
        
        Args:
            event: Event to handle
            
        Returns:
            List of new events to schedule
        """
        new_events: List[Event] = []
        
        if event.event_type == EventType.NODE_TICK:
            new_events.extend(self._handle_tick(event))
        
        elif event.event_type == EventType.MESSAGE_ARRIVE:
            new_events.extend(self._handle_message(event))
        
        elif event.event_type == EventType.TX_INJECT:
            new_events.extend(self._handle_tx_inject(event))
        
        elif event.event_type == EventType.PARTITION_START:
            new_events.extend(self._handle_partition_start(event))
        
        elif event.event_type == EventType.PARTITION_END:
            new_events.extend(self._handle_partition_end(event))
        
        return new_events
    
    def _handle_tick(self, event: Event) -> List[Event]:
        """Handle a node tick event."""
        node_id = event.target
        if node_id is None:
            return []
        
        state = self.node_states[node_id]
        new_state, messages = self.protocol.on_tick(state, event.time)
        self.node_states[node_id] = new_state
        
        # Send messages
        new_events: List[Event] = []
        for msg in messages:
            self.metrics.log_event(event.time, "message_sent", node_id, {
                "msg_id": msg.id,
                "to": msg.recipient,
                "type": msg.msg_type,
            })
            new_events.extend(self.network.send_message(msg, event.time))
        
        return new_events
    
    def _handle_message(self, event: Event) -> List[Event]:
        """Handle a message arrival event."""
        node_id = event.target
        message: Message = event.data
        
        if node_id is None:
            return []
        
        # Deduplicate messages
        if message.id in self._seen_messages[node_id]:
            self.metrics.log_event(event.time, "message_duplicate", node_id, {
                "msg_id": message.id,
            })
            return []
        self._seen_messages[node_id].add(message.id)
        
        self.metrics.log_event(event.time, "message_delivered", node_id, {
            "msg_id": message.id,
            "from": message.sender,
            "type": message.msg_type,
        })
        
        state = self.node_states[node_id]
        new_state, messages = self.protocol.on_message(state, message, event.time)
        self.node_states[node_id] = new_state
        
        # Send response messages
        new_events: List[Event] = []
        for msg in messages:
            self.metrics.log_event(event.time, "message_sent", node_id, {
                "msg_id": msg.id,
                "to": msg.recipient,
                "type": msg.msg_type,
            })
            new_events.extend(self.network.send_message(msg, event.time))
        
        return new_events
    
    def _handle_tx_inject(self, event: Event) -> List[Event]:
        """Handle a transaction injection event."""
        node_id = event.target
        if node_id is None:
            return []
        
        # Create transaction from event data
        operations = event.data.get("operations", [])
        tx = Transaction.create(
            origin=node_id,
            created_at=event.time,
            operations=operations,
        )
        
        self.metrics.log_event(event.time, "tx_created", node_id, {
            "tx_id": tx.id,
            "ops": [op.to_dict() for op in tx.operations],
        })
        
        state = self.node_states[node_id]
        new_state, messages = self.protocol.on_transaction(state, tx, event.time)
        self.node_states[node_id] = new_state
        
        # Send messages
        new_events: List[Event] = []
        for msg in messages:
            self.metrics.log_event(event.time, "message_sent", node_id, {
                "msg_id": msg.id,
                "to": msg.recipient,
                "type": msg.msg_type,
            })
            new_events.extend(self.network.send_message(msg, event.time))
        
        return new_events
    
    def _handle_partition_start(self, event: Event) -> List[Event]:
        """Handle a partition start event."""
        self.metrics.log_event(event.time, "partition_start", None, event.data)
        self.network.handle_partition_start(event.data)
        
        new_events: List[Event] = []
        
        # Notify affected nodes if reconnect_mode is 'aware'
        if self.world_config.reconnect_mode == "aware":
            # Determine which nodes are affected
            partition_type = event.data.get("type")
            affected_nodes: List[NodeId] = []
            
            if partition_type == "isolate":
                affected_nodes = event.data.get("nodes", [])
            elif partition_type == "split":
                affected_nodes = event.data.get("group_a", []) + event.data.get("group_b", [])
            elif partition_type == "partial_mesh":
                affected_nodes = event.data.get("mesh_nodes", [])
            elif partition_type == "churn":
                affected_nodes = [event.data.get("node")]
            elif partition_type == "staggered_rejoin":
                affected_nodes = event.data.get("nodes", [])
            
            for node_id in affected_nodes:
                if node_id is None:
                    continue
                unreachable = self.network.get_unreachable_peers(node_id)
                if unreachable:
                    state = self.node_states[node_id]
                    new_state, messages = self.protocol.on_partition_detected(
                        state, unreachable, event.time
                    )
                    self.node_states[node_id] = new_state
                    
                    for msg in messages:
                        new_events.extend(self.network.send_message(msg, event.time))
        
        return new_events
    
    def _handle_partition_end(self, event: Event) -> List[Event]:
        """Handle a partition end event."""
        self.metrics.log_event(event.time, "partition_end", None, event.data)
        reconnected_nodes = self.network.handle_partition_end(event.data)
        
        new_events: List[Event] = []
        
        # Notify reconnected nodes if reconnect_mode is 'aware'
        if self.world_config.reconnect_mode == "aware":
            for node_id in reconnected_nodes:
                visible_peers = self.network.get_reachable_peers(node_id)
                
                self.metrics.log_event(event.time, "reconnect", node_id, {
                    "visible_peers": visible_peers,
                })
                
                state = self.node_states[node_id]
                new_state, messages = self.protocol.on_reconnect(
                    state, visible_peers, event.time
                )
                self.node_states[node_id] = new_state
                
                for msg in messages:
                    self.metrics.log_event(event.time, "message_sent", node_id, {
                        "msg_id": msg.id,
                        "to": msg.recipient,
                        "type": msg.msg_type,
                    })
                    new_events.extend(self.network.send_message(msg, event.time))
        
        return new_events
