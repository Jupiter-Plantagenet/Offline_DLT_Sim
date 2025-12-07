"""
Built-in Scenarios for the Offline DLT Simulator.

These scenarios provide common test cases for DLT protocols.
"""

from src.core.scenario import (
    Scenario,
    Isolate,
    Split,
    PartialMesh,
    Churn,
    StaggeredRejoin,
    UniformTraffic,
    HotKeyTraffic,
    ScriptedTraffic,
    EventualConsistency,
    NoOrphanedTransactions,
    NoConflictLoss,
)
from src.core.types import Operation


# =============================================================================
# Basic Partition Scenarios
# =============================================================================

clean_partition_no_traffic = Scenario(
    name="clean_partition_no_traffic",
    description="20% nodes offline, reconnect after 6 txs, no main network activity",
    partitions=[
        Isolate(nodes=[0, 1], start=0, end=100),
    ],
    traffic=[
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "k1", b"v1")]),
            (20, 0, [Operation("write", "k2", b"v2")]),
            (30, 1, [Operation("write", "k3", b"v3")]),
            (40, 1, [Operation("write", "k4", b"v4")]),
            (50, 0, [Operation("write", "k5", b"v5")]),
            (60, 1, [Operation("write", "k6", b"v6")]),
        ]),
    ],
    assertions=[
        EventualConsistency(grace_period=50),
    ],
)


partition_with_light_traffic = Scenario(
    name="partition_with_light_traffic",
    description="20% offline, 6 offline txs, 12 online txs",
    partitions=[
        Isolate(nodes=[0, 1], start=0, end=100),
    ],
    traffic=[
        # Offline node transactions
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "offline_k1", b"v1")]),
            (20, 0, [Operation("write", "offline_k2", b"v2")]),
            (30, 1, [Operation("write", "offline_k3", b"v3")]),
            (40, 1, [Operation("write", "offline_k4", b"v4")]),
            (50, 0, [Operation("write", "offline_k5", b"v5")]),
            (60, 1, [Operation("write", "offline_k6", b"v6")]),
        ]),
        # Online node transactions
        ScriptedTraffic(transactions=[
            (15, 2, [Operation("write", "online_k1", b"v1")]),
            (25, 3, [Operation("write", "online_k2", b"v2")]),
            (35, 4, [Operation("write", "online_k3", b"v3")]),
            (45, 5, [Operation("write", "online_k4", b"v4")]),
            (55, 6, [Operation("write", "online_k5", b"v5")]),
            (65, 7, [Operation("write", "online_k6", b"v6")]),
            (70, 2, [Operation("write", "online_k7", b"v7")]),
            (75, 3, [Operation("write", "online_k8", b"v8")]),
            (80, 4, [Operation("write", "online_k9", b"v9")]),
            (85, 5, [Operation("write", "online_k10", b"v10")]),
            (90, 6, [Operation("write", "online_k11", b"v11")]),
            (95, 7, [Operation("write", "online_k12", b"v12")]),
        ]),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
        NoOrphanedTransactions(),
    ],
)


partition_with_heavy_traffic = Scenario(
    name="partition_with_heavy_traffic",
    description="20% offline, 6 offline txs, 100+ online txs",
    partitions=[
        Isolate(nodes=[0, 1], start=0, end=200),
    ],
    traffic=[
        # Offline node transactions
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "offline_k1", b"v1")]),
            (40, 0, [Operation("write", "offline_k2", b"v2")]),
            (70, 1, [Operation("write", "offline_k3", b"v3")]),
            (100, 1, [Operation("write", "offline_k4", b"v4")]),
            (130, 0, [Operation("write", "offline_k5", b"v5")]),
            (160, 1, [Operation("write", "offline_k6", b"v6")]),
        ]),
        # Heavy online traffic
        UniformTraffic(
            rate=0.5,
            start=0,
            end=200,
            key_space=50,
            origin_nodes=[2, 3, 4, 5, 6, 7, 8, 9],
        ),
    ],
    assertions=[
        EventualConsistency(grace_period=200),
    ],
)


staggered_rejoin = Scenario(
    name="staggered_rejoin",
    description="20% offline, rejoin at different times",
    partitions=[
        StaggeredRejoin(
            nodes=[0, 1],
            partition_start=0,
            rejoin_times={0: 100, 1: 150},
        ),
    ],
    traffic=[
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "k1", b"v1")]),
            (20, 1, [Operation("write", "k2", b"v2")]),
            (30, 2, [Operation("write", "k3", b"v3")]),
            (40, 3, [Operation("write", "k4", b"v4")]),
        ]),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
    ],
)


# =============================================================================
# Advanced Scenarios
# =============================================================================

network_split = Scenario(
    name="network_split",
    description="Network splits into two equal halves",
    partitions=[
        Split(
            group_a=[0, 1, 2, 3, 4],
            group_b=[5, 6, 7, 8, 9],
            start=0,
            end=100,
        ),
    ],
    traffic=[
        UniformTraffic(rate=0.5, start=0, end=150, key_space=20),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
        NoConflictLoss(),
    ],
)


hot_key_conflict = Scenario(
    name="hot_key_conflict",
    description="Partitioned nodes write to same keys",
    partitions=[
        Split(
            group_a=[0, 1],
            group_b=[2, 3, 4, 5, 6, 7, 8, 9],
            start=0,
            end=100,
        ),
    ],
    traffic=[
        HotKeyTraffic(
            rate=0.5,
            start=0,
            end=100,
            hot_keys=["account_A", "account_B"],
        ),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
        NoConflictLoss(),
    ],
)


partial_mesh_offline = Scenario(
    name="partial_mesh_offline",
    description="3 nodes form offline mesh, rest online",
    partitions=[
        PartialMesh(
            mesh_nodes=[0, 1, 2],
            start=0,
            end=100,
        ),
    ],
    traffic=[
        # Mesh nodes transact among themselves
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "mesh_k1", b"v1")]),
            (20, 1, [Operation("write", "mesh_k2", b"v2")]),
            (30, 2, [Operation("write", "mesh_k3", b"v3")]),
        ]),
        # Online nodes transact
        UniformTraffic(
            rate=0.3,
            start=0,
            end=100,
            key_space=20,
            origin_nodes=[3, 4, 5, 6, 7, 8, 9],
        ),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
    ],
)


cascading_reconnect = Scenario(
    name="cascading_reconnect",
    description="Nodes rejoin while others are mid-sync",
    partitions=[
        StaggeredRejoin(
            nodes=[0, 1, 2],
            partition_start=0,
            rejoin_times={0: 50, 1: 60, 2: 70},
        ),
    ],
    traffic=[
        ScriptedTraffic(transactions=[
            (10, 0, [Operation("write", "k1", b"v1")]),
            (15, 1, [Operation("write", "k2", b"v2")]),
            (20, 2, [Operation("write", "k3", b"v3")]),
            (25, 3, [Operation("write", "k4", b"v4")]),
            (30, 4, [Operation("write", "k5", b"v5")]),
        ]),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
    ],
)


churn = Scenario(
    name="churn",
    description="Nodes flapping online/offline randomly",
    partitions=[
        Churn(
            nodes=[0, 1, 2],
            start=0,
            end=500,
            mean_online_duration=30,
            mean_offline_duration=20,
        ),
    ],
    traffic=[
        UniformTraffic(rate=0.3, start=0, end=500, key_space=30),
    ],
    assertions=[
        EventualConsistency(grace_period=100),
    ],
)


# =============================================================================
# Scenario Registry
# =============================================================================

SCENARIOS = {
    # Basic
    "clean_partition_no_traffic": clean_partition_no_traffic,
    "partition_with_light_traffic": partition_with_light_traffic,
    "partition_with_heavy_traffic": partition_with_heavy_traffic,
    "staggered_rejoin": staggered_rejoin,
    # Advanced
    "network_split": network_split,
    "hot_key_conflict": hot_key_conflict,
    "partial_mesh_offline": partial_mesh_offline,
    "cascading_reconnect": cascading_reconnect,
    "churn": churn,
}
