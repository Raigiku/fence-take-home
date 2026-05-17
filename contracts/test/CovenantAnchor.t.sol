// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "forge-std/Test.sol";
import {CovenantAnchor} from "../src/CovenantAnchor.sol";

/// @title CovenantAnchorTest
/// @notice Unit tests for the CovenantAnchor smart contract.
contract CovenantAnchorTest is Test {
    CovenantAnchor public anchor;

    /// @notice Default Anvil account (index 0)
    address public constant DEPLOYER = 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266;

    /// @dev 1e18 scale factor for rate conversion (19.85% → 19850000000000000000)
    uint256 public constant RATE_SCALE = 1e18;

    function setUp() public {
        anchor = new CovenantAnchor();
    }

    // ─── publishCovenant ────────────────────────────────────────────────────

    function test_publishCovenant_emits_event() public {
        bytes32 reportHash = keccak256("test-report-hash");
        bytes32 facilityId = bytes32(bytes("EDUCA"));
        uint256 rate = 19_850_000_000_000_000_000; // 19.85% scaled by 1e18

        vm.expectEmit(true, false, true, true);
        emit CovenantAnchor.CovenantPublished(facilityId, rate, reportHash, block.timestamp);
        anchor.publishCovenant(facilityId, rate, reportHash);
    }

    function test_publishCovenant_increments_count() public {
        assertEq(anchor.covenantCount(), 0);

        anchor.publishCovenant(bytes32(bytes("EDUCA")), 19_850_000_000_000_000_000, keccak256("hash1"));
        assertEq(anchor.covenantCount(), 1);

        anchor.publishCovenant(bytes32(bytes("NOMINA")), 22_100_000_000_000_000_000, keccak256("hash2"));
        assertEq(anchor.covenantCount(), 2);
    }

    function test_publishCovenant_stores_covenant() public {
        bytes32 facilityId = bytes32(bytes("EDUCA"));
        uint256 rate = 19_850_000_000_000_000_000; // 19.85%
        bytes32 reportHash = keccak256("test-report-hash");

        anchor.publishCovenant(facilityId, rate, reportHash);

        (uint256 storedRate, bytes32 storedHash, uint256 storedTimestamp) = anchor.covenants(facilityId);

        assertEq(storedRate, rate);
        assertEq(storedHash, reportHash);
        assertGt(storedTimestamp, 0);
    }

    function test_publishCovenant_overwrites_previous() public {
        bytes32 facilityId = bytes32(bytes("EDUCA"));
        uint256 rate1 = 19_850_000_000_000_000_000;
        uint256 rate2 = 21_500_000_000_000_000_000;
        bytes32 hash1 = keccak256("report-v1");
        bytes32 hash2 = keccak256("report-v2");

        anchor.publishCovenant(facilityId, rate1, hash1);
        anchor.publishCovenant(facilityId, rate2, hash2);

        (uint256 storedRate, bytes32 storedHash,) = anchor.covenants(facilityId);

        assertEq(storedRate, rate2);
        assertEq(storedHash, hash2);
    }

    function test_publishCovenant_multiple_facilities() public {
        bytes32 hash1 = keccak256("report-1");
        bytes32 hash2 = keccak256("report-2");
        bytes32 hash3 = keccak256("report-3");

        anchor.publishCovenant(bytes32(bytes("EDUCA")), 19_850_000_000_000_000_000, hash1);
        anchor.publishCovenant(bytes32(bytes("NOMINA")), 22_100_000_000_000_000_000, hash2);
        anchor.publishCovenant(bytes32(bytes("PAYEARLY")), 15_000_000_000_000_000_000, hash3);

        assertEq(anchor.covenantCount(), 3);

        // Verify each facility has its own rate
        (uint256 rateA,,) = anchor.covenants(bytes32(bytes("EDUCA")));
        (uint256 rateB,,) = anchor.covenants(bytes32(bytes("NOMINA")));
        (uint256 rateC,,) = anchor.covenants(bytes32(bytes("PAYEARLY")));
        assertEq(rateA, 19_850_000_000_000_000_000);
        assertEq(rateB, 22_100_000_000_000_000_000);
        assertEq(rateC, 15_000_000_000_000_000_000);
    }

    // ─── Fuzz tests ────────────────────────────────────────────────────────

    function testFuzz_publishCovenant_arbitrary_hash(bytes32 reportHash) public {
        anchor.publishCovenant(bytes32(bytes("EDUCA")), 19_850_000_000_000_000_000, reportHash);
        assertEq(anchor.covenantCount(), 1);
    }

    function testFuzz_publishCovenant_arbitrary_facility(
        bytes32 facilityId,
        uint256 rate,
        bytes32 reportHash
    ) public {
        vm.assume(facilityId != bytes32(0));
        anchor.publishCovenant(facilityId, rate, reportHash);
        assertEq(anchor.covenantCount(), 1);

        (uint256 storedRate, bytes32 storedHash,) = anchor.covenants(facilityId);
        assertEq(storedRate, rate);
        assertEq(storedHash, reportHash);
    }
}