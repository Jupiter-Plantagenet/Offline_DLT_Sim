"""
Demo script for the Offline DLT Simulator.

Run with: python demo.py
"""

from src.engine.simulator import Simulator
from src.core.world_config import WorldConfig
from src.protocols.example_crdt import CRDTProtocol
from src.protocols.naive_broadcast import NaiveBroadcastProtocol
from scenarios.builtin import SCENARIOS

print("=" * 60)
print("Offline DLT Simulator - Demo")
print("=" * 60)

config = WorldConfig(num_nodes=10, max_time=500)
scenario = SCENARIOS['network_split']

print(f"\nScenario: {scenario.name}")
print(f"Description: {scenario.description}")
print(f"Nodes: {config.num_nodes}")
print(f"Max time: {config.max_time}")

# Test with Naive Broadcast (will fail consistency)
print("\n--- Naive Broadcast Protocol ---")
result = Simulator(config, scenario, NaiveBroadcastProtocol, seed=42).run()
print(f"  Consistency achieved: {result.metrics.final_consistency}")
print(f"  Transactions created: {result.metrics.total_transactions_created}")
print(f"  Messages sent: {result.metrics.total_messages_sent}")
print(f"  All assertions passed: {result.success}")

# Test with CRDT (will achieve consistency)
print("\n--- CRDT Protocol ---")
result = Simulator(config, scenario, CRDTProtocol, seed=42).run()
print(f"  Consistency achieved: {result.metrics.final_consistency}")
print(f"  Transactions created: {result.metrics.total_transactions_created}")
print(f"  Messages sent: {result.metrics.total_messages_sent}")
print(f"  All assertions passed: {result.success}")

print("\n" + "=" * 60)
print("The CRDT protocol achieves consistency even with partitions,")
print("while Naive Broadcast fails. This demonstrates why partition-")
print("tolerant protocols are essential for distributed systems.")
print("=" * 60)
