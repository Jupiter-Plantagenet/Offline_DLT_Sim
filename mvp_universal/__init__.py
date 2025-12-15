# MVP Universal - Hardware-Anchored Event Lattice

"""
MVP Universal Package

A Universal Offline State Machine that functions without internet connectivity.
Uses a Hardware-Anchored Event Lattice architecture for secure, verifiable
operations across multiple domains.

Modules:
    tee_anchor: Simulated Trusted Execution Environment
    event_schema: EventBlock and EventChain data structures
    state_engine: UniversalStateVM for state derivation
    simulation_scenarios: Proof-of-concept demonstrations

Usage:
    from mvp_universal import Node, UniversalStateVM
    
    node = Node("user_001")
    block = node.create_event(EventType.VOTE, {"vote_for": "Alice"})
"""

from tee_anchor import HardwareAnchor, SecurityError, create_anchor
from event_schema import EventBlock, EventChain, EventType, GENESIS_HASH
from state_engine import UniversalStateVM, VotingRule

__version__ = "1.0.0"
__all__ = [
    "HardwareAnchor",
    "SecurityError", 
    "create_anchor",
    "EventBlock",
    "EventChain",
    "EventType",
    "GENESIS_HASH",
    "UniversalStateVM",
    "VotingRule",
]
