// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title CovenantAnchor
/// @notice Stores and publishes computed effective interest rates on-chain.
/// @dev Each facility's latest covenant (rate + hash + timestamp) is stored
///      in a mapping, enabling both Capital Providers and Asset Originators
///      to independently verify the rate. The SHA-256 hash of the full report
///      is also stored for tamper-proof verification of the complete data.
contract CovenantAnchor {
    // ─── Types ─────────────────────────────────────────────────────────────

    /// @notice A covenant entry for a facility.
    /// @param rate The effective interest rate, scaled by 1e18 (e.g. 19.85% → 19850000000000000000).
    /// @param reportHash The SHA-256 hash of the report's canonical JSON.
    /// @param timestamp The block timestamp when the covenant was published.
    struct Covenant {
        uint256 rate;
        bytes32 reportHash;
        uint256 timestamp;
    }

    // ─── Events ────────────────────────────────────────────────────────────

    /// @notice Emitted when a covenant is published on-chain.
    /// @param facilityId The facility identifier (e.g. "EDUCA", "NOMINA"), left-padded to bytes32.
    /// @param rate The effective interest rate, scaled by 1e18.
    /// @param reportHash The SHA-256 hash of the report's canonical JSON.
    /// @param timestamp The block timestamp when the covenant was published.
    event CovenantPublished(
        bytes32 indexed facilityId,
        uint256 rate,
        bytes32 indexed reportHash,
        uint256 timestamp
    );

    // ─── State ──────────────────────────────────────────────────────────────

    /// @notice Total number of covenants published.
    uint256 public covenantCount;

    /// @notice Maps facilityId to its latest covenant.
    mapping(bytes32 => Covenant) public covenants;

    // ─── Functions ─────────────────────────────────────────────────────────

    /// @notice Publish a covenant on-chain — stores the effective rate and report hash.
    /// @param facilityId The facility identifier, left-padded to bytes32.
    /// @param rate The effective interest rate, scaled by 1e18 (e.g. 19.85% → 19850000000000000000).
    /// @param reportHash The SHA-256 hash of the report's canonical JSON.
    function publishCovenant(
        bytes32 facilityId,
        uint256 rate,
        bytes32 reportHash
    ) external {
        covenantCount += 1;
        covenants[facilityId] = Covenant({
            rate: rate,
            reportHash: reportHash,
            timestamp: block.timestamp
        });
        emit CovenantPublished(facilityId, rate, reportHash, block.timestamp);
    }
}