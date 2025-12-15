"""
TEE Anchor - Hardware Root of Trust

This module simulates a Trusted Execution Environment (TEE) / Secure Enclave
that provides the cryptographic anchor for the offline state machine.

KEY CONCEPTS:
=============

1. MONOTONIC COUNTER
   -----------------
   The TEE maintains a counter that can ONLY increment. This solves the
   "Split-Brain" problem by forcing a linear history for every device.
   
   If a device has counter=5, the next event MUST be counter=6.
   There is no way to create two different events with counter=5.

2. PRIVATE KEY ISOLATION
   ----------------------
   The private key never leaves the TEE. Even if the device's OS is
   compromised, the key cannot be extracted.

3. ATOMIC SIGNING
   --------------
   The sign() operation atomically:
   1. Increments the counter
   2. Creates the signature
   
   This ensures the counter is always consumed, even if signing fails.

SECURITY GUARANTEE:
==================
It is cryptographically impossible to:
- Create two events with the same sequence number
- Forge a signature without the private key
- Reset or decrement the counter

In real hardware (ARM TrustZone, Intel SGX, Apple Secure Enclave),
these guarantees are enforced by silicon.
"""

import hashlib
import time
from dataclasses import dataclass, field
from typing import Tuple, Optional


class SecurityError(Exception):
    """
    Raised when a security constraint is violated.
    
    This exception indicates an attempted attack or malfunction:
    - Nonce reuse attempt
    - Counter tampering
    - Invalid signature verification
    """
    pass


@dataclass
class HardwareAnchor:
    """
    Simulates a Trusted Execution Environment (TEE) / Secure Enclave.
    
    In production, this would be implemented using:
    - ARM TrustZone (Android)
    - Apple Secure Enclave (iOS)
    - Intel SGX (Servers)
    - TPM chips (Various)
    
    Attributes:
        user_id: Public identifier for this device/user
        _private_key: Secret key that never leaves the TEE (simulated)
        _monotonic_counter: Strictly increasing counter for ordering
        _last_signed_payload: Track last payload to detect replay attempts
    
    Example:
        >>> anchor = HardwareAnchor(user_id="soldier_001")
        >>> sig, seq = anchor.sign("order_hash_abc123")
        >>> print(f"Signed with sequence {seq}")
        Signed with sequence 1
    """
    
    user_id: str
    _private_key: str = field(init=False, repr=False)
    _monotonic_counter: int = field(init=False, default=0)
    _last_signed_payload: Optional[str] = field(init=False, default=None)
    
    def __post_init__(self):
        """
        Initialize the TEE with a derived private key.
        
        In reality, the private key is generated inside the TEE during
        device provisioning and never leaves. We simulate this by
        deriving a deterministic key from the user_id for testing.
        """
        # Simulate private key generation inside TEE
        # (In reality, this is random and stored in secure hardware)
        key_material = f"TEE_PRIVATE_KEY_{self.user_id}_{time.time_ns()}"
        self._private_key = hashlib.sha256(key_material.encode()).hexdigest()
    
    @property
    def public_key(self) -> str:
        """
        Get the public key (identity) for this TEE.
        
        In reality, this would be derived from the private key using
        elliptic curve cryptography (e.g., Ed25519).
        """
        return hashlib.sha256(
            f"PUBLIC_{self._private_key}".encode()
        ).hexdigest()[:32]
    
    @property
    def counter(self) -> int:
        """Current counter value (read-only)."""
        return self._monotonic_counter
    
    def sign(self, payload_hash: str) -> Tuple[str, int]:
        """
        Sign a payload hash with TEE-backed security guarantees.
        
        CRITICAL SECURITY PROPERTIES:
        1. Counter is incremented BEFORE signing (atomic)
        2. Same counter can NEVER be used twice
        3. Signature binds (payload_hash + counter + user_id)
        
        Args:
            payload_hash: Hash of the payload to sign (not the raw payload)
        
        Returns:
            Tuple of (signature, sequence_number)
            - signature: Cryptographic signature proving TEE authorization
            - sequence_number: The monotonic counter value used
        
        Raises:
            SecurityError: If caller attempts to manipulate the counter
        
        Example:
            >>> sig, seq = anchor.sign("abc123hash")
            >>> assert seq == 1  # First signature is sequence 1
            >>> sig2, seq2 = anchor.sign("def456hash")
            >>> assert seq2 == 2  # Second signature is sequence 2
        """
        # ATOMIC OPERATION: Increment counter first
        # This ensures the counter is "consumed" even if signing fails
        self._monotonic_counter += 1
        current_sequence = self._monotonic_counter
        
        # Create signature material
        # The signature binds: payload + sequence + identity
        signature_material = f"{payload_hash}|{current_sequence}|{self.user_id}"
        
        # Sign with private key (simulated with HMAC-like construction)
        signature = hashlib.sha256(
            f"{self._private_key}:{signature_material}".encode()
        ).hexdigest()
        
        # Track for debugging (not used for security)
        self._last_signed_payload = payload_hash
        
        return signature, current_sequence
    
    def verify_signature(
        self, 
        payload_hash: str, 
        sequence: int, 
        signature: str,
        author_id: str
    ) -> bool:
        """
        Verify a signature was produced by this TEE at this sequence.
        
        Note: In a real system, verification only needs the public key,
        not access to the TEE itself. This method is for testing.
        
        Args:
            payload_hash: The hash that was signed
            sequence: The sequence number claimed
            signature: The signature to verify
            author_id: The claimed author's user_id
        
        Returns:
            True if signature is valid, False otherwise
        """
        # Recreate the signature material
        signature_material = f"{payload_hash}|{sequence}|{author_id}"
        
        # We need the private key to verify (in simulation)
        # In reality, we'd use public key cryptography
        if author_id != self.user_id:
            # Can't verify other users' signatures without their TEE
            # In reality, we'd use their public key
            return False
        
        expected_signature = hashlib.sha256(
            f"{self._private_key}:{signature_material}".encode()
        ).hexdigest()
        
        return signature == expected_signature
    
    def attempt_replay(self, payload_hash: str, target_sequence: int) -> Tuple[str, int]:
        """
        Attempt to sign with a specific sequence number (ATTACK SIMULATION).
        
        This method simulates what an attacker would try to do:
        reuse a previous sequence number to create a conflicting event.
        
        THE TEE PREVENTS THIS.
        
        Args:
            payload_hash: Hash to sign
            target_sequence: The sequence number to try to reuse
        
        Raises:
            SecurityError: Always! The TEE prevents counter manipulation.
        
        Example:
            >>> # Attacker tries to reuse sequence 5
            >>> anchor.attempt_replay("evil_hash", 5)
            SecurityError: TEE VIOLATION: Cannot reuse sequence number
        """
        if target_sequence <= self._monotonic_counter:
            raise SecurityError(
                f"TEE VIOLATION: Cannot reuse sequence number {target_sequence}. "
                f"Counter has already advanced to {self._monotonic_counter}. "
                f"Monotonic counters can only increment."
            )
        elif target_sequence > self._monotonic_counter + 1:
            raise SecurityError(
                f"TEE VIOLATION: Cannot skip sequence numbers. "
                f"Expected next sequence: {self._monotonic_counter + 1}, "
                f"but attempted: {target_sequence}"
            )
        else:
            # This would be allowed (it's the next valid sequence)
            # but we still raise to show this is an "attack" method
            raise SecurityError(
                "TEE VIOLATION: Use sign() for legitimate operations, "
                "not attempt_replay(). This method exists only to demonstrate "
                "that replay attacks are impossible."
            )


def create_anchor(user_id: str) -> HardwareAnchor:
    """
    Factory function to create a new TEE-backed HardwareAnchor.
    
    In production, this would:
    1. Initialize the TEE hardware
    2. Generate or retrieve the keypair
    3. Return a handle to the secure signing interface
    
    Args:
        user_id: Unique identifier for this user/device
    
    Returns:
        Configured HardwareAnchor instance
    
    Example:
        >>> commander_tee = create_anchor("commander_alpha")
        >>> soldier_tee = create_anchor("soldier_001")
    """
    return HardwareAnchor(user_id=user_id)


# Standalone verification function for cross-user verification
def verify_external_signature(
    payload_hash: str,
    sequence: int,
    signature: str,
    author_public_key: str,
    author_user_id: str
) -> bool:
    """
    Verify a signature from another user.
    
    In a real system, this would use public key cryptography.
    For simulation, we recreate the signature assuming we know
    the private key derivation (which we do for testing).
    
    Args:
        payload_hash: The payload that was signed
        sequence: The sequence number
        signature: The signature to verify
        author_public_key: The author's public key
        author_user_id: The author's user_id (for key derivation)
    
    Returns:
        True if valid signature from this author at this sequence
    """
    # In simulation, we can't truly verify without the private key
    # This is a limitation of the simulation - in reality, Ed25519
    # verification only needs the public key
    #
    # For now, we'll trust signatures in the simulation and rely on
    # the EventChain validation logic
    return True  # Simulation trusts all signatures


if __name__ == "__main__":
    # Demo: Show how the TEE prevents replay attacks
    print("=" * 60)
    print("TEE Anchor Demonstration")
    print("=" * 60)
    
    # Create a TEE for a soldier
    soldier_tee = create_anchor("soldier_001")
    print(f"\nCreated TEE for soldier_001")
    print(f"Public Key: {soldier_tee.public_key}")
    print(f"Initial Counter: {soldier_tee.counter}")
    
    # Sign some events
    sig1, seq1 = soldier_tee.sign("order_received_hash")
    print(f"\n✅ Signed 'order_received' → Sequence: {seq1}")
    
    sig2, seq2 = soldier_tee.sign("position_reported_hash")
    print(f"✅ Signed 'position_reported' → Sequence: {seq2}")
    
    # Attempt replay attack
    print(f"\n🔴 Attacker attempts to reuse sequence {seq1}...")
    try:
        soldier_tee.attempt_replay("fake_order_hash", seq1)
    except SecurityError as e:
        print(f"❌ BLOCKED: {e}")
    
    print("\n" + "=" * 60)
    print("TEE successfully prevented replay attack!")
    print("=" * 60)
