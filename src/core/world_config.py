"""
World Configuration for the Offline DLT Simulator.

This module defines the "physics" of the simulation - the fundamental
parameters that control how the simulated world behaves.
"""

from dataclasses import dataclass, field
from typing import Literal, Union
import random
import math

from .types import LogicalTime


# Latency Models

@dataclass
class Instant:
    """Messages are delivered instantly (0 latency)."""
    
    def sample(self, rng: random.Random) -> int:
        """Return latency value."""
        return 0


@dataclass
class Uniform:
    """Messages have uniform random latency between min and max."""
    min_latency: int
    max_latency: int
    
    def sample(self, rng: random.Random) -> int:
        """Return latency value."""
        return rng.randint(self.min_latency, self.max_latency)


@dataclass
class Normal:
    """Messages have normally distributed latency."""
    mean: float
    std: float
    
    def sample(self, rng: random.Random) -> int:
        """Return latency value (minimum 1)."""
        value = rng.gauss(self.mean, self.std)
        return max(1, int(round(value)))


LatencyModel = Union[Instant, Uniform, Normal]


@dataclass
class WorldConfig:
    """
    Configuration for the simulation world.
    
    These are "difficulty settings" that control how challenging
    the network environment is for protocols to handle.
    
    Attributes:
        num_nodes: Number of nodes in the simulation
        tick_rate: How often nodes receive on_tick() calls
        max_time: Simulation end time in logical units
        delivery_mode: Message ordering (instant, fifo, reordering)
        latency: Latency model for message delivery
        message_loss_rate: Probability of message drop (0.0 = reliable)
        duplicate_rate: Probability of message duplication
        partition_mode: Partition type (symmetric or asymmetric)
        clock_mode: Clock synchronization (synchronized or skewed)
        max_clock_skew: Maximum clock drift (only if skewed)
        node_honesty: Node behavior (all_honest or byzantine_capable)
        reconnect_mode: Reconnection awareness (aware or unaware)
    """
    # Scale
    num_nodes: int = 10
    
    # Time
    tick_rate: int = 1
    max_time: LogicalTime = 10000
    
    # Message delivery
    delivery_mode: Literal["instant", "fifo", "reordering"] = "fifo"
    latency: LatencyModel = field(default_factory=Instant)
    message_loss_rate: float = 0.0
    duplicate_rate: float = 0.0
    
    # Partitions
    partition_mode: Literal["symmetric", "asymmetric"] = "symmetric"
    
    # Clocks
    clock_mode: Literal["synchronized", "skewed"] = "synchronized"
    max_clock_skew: int = 0
    
    # Node behavior
    node_honesty: Literal["all_honest", "byzantine_capable"] = "all_honest"
    
    # Reconnection
    reconnect_mode: Literal["aware", "unaware"] = "aware"
    
    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.num_nodes < 1:
            raise ValueError("num_nodes must be at least 1")
        if self.tick_rate < 1:
            raise ValueError("tick_rate must be at least 1")
        if self.max_time < 1:
            raise ValueError("max_time must be at least 1")
        if not 0.0 <= self.message_loss_rate <= 1.0:
            raise ValueError("message_loss_rate must be between 0.0 and 1.0")
        if not 0.0 <= self.duplicate_rate <= 1.0:
            raise ValueError("duplicate_rate must be between 0.0 and 1.0")
        if self.clock_mode == "skewed" and self.max_clock_skew < 0:
            raise ValueError("max_clock_skew must be non-negative")


# Preset configurations

def easy_config(num_nodes: int = 10, max_time: LogicalTime = 10000) -> WorldConfig:
    """
    EASY preset: Ideal conditions for initial protocol development.
    
    - Instant delivery
    - No message loss
    - Symmetric partitions
    - Synchronized clocks
    - All honest nodes
    - Aware reconnection
    """
    return WorldConfig(
        num_nodes=num_nodes,
        max_time=max_time,
        delivery_mode="instant",
        latency=Instant(),
        message_loss_rate=0.0,
        duplicate_rate=0.0,
        partition_mode="symmetric",
        clock_mode="synchronized",
        max_clock_skew=0,
        node_honesty="all_honest",
        reconnect_mode="aware",
    )


def realistic_config(num_nodes: int = 10, max_time: LogicalTime = 10000) -> WorldConfig:
    """
    REALISTIC preset: More challenging conditions for protocol hardening.
    
    - FIFO delivery with Uniform(1,5) latency
    - 1% message loss
    - 0.1% duplicates
    - Symmetric partitions
    - Skewed clocks (max 10)
    - All honest nodes
    - Aware reconnection
    """
    return WorldConfig(
        num_nodes=num_nodes,
        max_time=max_time,
        delivery_mode="fifo",
        latency=Uniform(1, 5),
        message_loss_rate=0.01,
        duplicate_rate=0.001,
        partition_mode="symmetric",
        clock_mode="skewed",
        max_clock_skew=10,
        node_honesty="all_honest",
        reconnect_mode="aware",
    )


def adversarial_config(num_nodes: int = 10, max_time: LogicalTime = 10000) -> WorldConfig:
    """
    ADVERSARIAL preset: Harsh conditions for security analysis.
    
    - Reordering delivery with Normal(3,2) latency
    - 5% message loss
    - 1% duplicates
    - Asymmetric partitions
    - Skewed clocks (max 50)
    - Byzantine capable nodes
    - Unaware reconnection
    """
    return WorldConfig(
        num_nodes=num_nodes,
        max_time=max_time,
        delivery_mode="reordering",
        latency=Normal(3, 2),
        message_loss_rate=0.05,
        duplicate_rate=0.01,
        partition_mode="asymmetric",
        clock_mode="skewed",
        max_clock_skew=50,
        node_honesty="byzantine_capable",
        reconnect_mode="unaware",
    )


# Convenience class attributes for preset access
WorldConfig.EASY = easy_config  # type: ignore
WorldConfig.REALISTIC = realistic_config  # type: ignore
WorldConfig.ADVERSARIAL = adversarial_config  # type: ignore
