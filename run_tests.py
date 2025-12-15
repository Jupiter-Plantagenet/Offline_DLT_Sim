#!/usr/bin/env python
"""
Test runner script for the Offline DLT Simulator.

This script runs all tests without relying on pytest plugins that may
conflict with other packages in the environment.
"""

import sys
import traceback

# Add current directory to path
sys.path.insert(0, '.')

def run_test(test_class, test_name):
    """Run a single test and return success status."""
    try:
        instance = test_class()
        getattr(instance, test_name)()
        print(f"  PASS: {test_name}")
        return True
    except AssertionError as e:
        print(f"  FAIL: {test_name}: {e}")
        return False
    except Exception as e:
        print(f"  ERROR: {test_name}: {type(e).__name__}: {e}")
        traceback.print_exc()
        return False


def run_test_class(test_class):
    """Run all tests in a test class."""
    print(f"\n{test_class.__name__}:")
    passed = 0
    failed = 0
    
    for name in dir(test_class):
        if name.startswith('test_'):
            if run_test(test_class, name):
                passed += 1
            else:
                failed += 1
    
    return passed, failed


def main():
    """Run all tests."""
    print("=" * 60)
    print("Offline DLT Simulator - Test Suite")
    print("=" * 60)
    
    total_passed = 0
    total_failed = 0
    
    # Import and run test classes
    try:
        from tests.test_engine import TestEventLoop, TestEventLoopIntegration
        for cls in [TestEventLoop, TestEventLoopIntegration]:
            p, f = run_test_class(cls)
            total_passed += p
            total_failed += f
    except Exception as e:
        print(f"Error importing test_engine: {e}")
        traceback.print_exc()
    
    try:
        from tests.test_network import TestNetworkConnectivity, TestMessageDelivery, TestHelperMethods
        for cls in [TestNetworkConnectivity, TestMessageDelivery, TestHelperMethods]:
            p, f = run_test_class(cls)
            total_passed += p
            total_failed += f
    except Exception as e:
        print(f"Error importing test_network: {e}")
        traceback.print_exc()
    
    try:
        from tests.test_protocols import TestNaiveBroadcastProtocol, TestCRDTProtocol, TestSimulatorIntegration
        for cls in [TestNaiveBroadcastProtocol, TestCRDTProtocol, TestSimulatorIntegration]:
            p, f = run_test_class(cls)
            total_passed += p
            total_failed += f
    except Exception as e:
        print(f"Error importing test_protocols: {e}")
        traceback.print_exc()
    
    try:
        from tests.test_scenarios import TestBuiltinScenarios, TestScenarioAssertions
        for cls in [TestBuiltinScenarios, TestScenarioAssertions]:
            p, f = run_test_class(cls)
            total_passed += p
            total_failed += f
    except Exception as e:
        print(f"Error importing test_scenarios: {e}")
        traceback.print_exc()
    
    # MVP Universal Tests (Hardware-Anchored Event Lattice)
    try:
        from tests.test_mvp_universal import (
            TestTEEAnchor, 
            TestEventBlock, 
            TestEventChain,
            TestUniversalStateVM,
            TestMVPUniversalIntegration,
            TestSimulationScenarios
        )
        print("\n" + "-" * 40)
        print("MVP Universal Tests")
        print("-" * 40)
        for cls in [
            TestTEEAnchor, 
            TestEventBlock, 
            TestEventChain,
            TestUniversalStateVM,
            TestMVPUniversalIntegration,
            TestSimulationScenarios
        ]:
            p, f = run_test_class(cls)
            total_passed += p
            total_failed += f
    except Exception as e:
        print(f"Error importing test_mvp_universal: {e}")
        traceback.print_exc()
    
    # Summary
    print("\n" + "=" * 60)
    print(f"Results: {total_passed} passed, {total_failed} failed")
    print("=" * 60)
    
    return 0 if total_failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
