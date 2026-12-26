// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;
import "forge-std/Test.sol";
import "../src/PrivacyAttempts.sol";

contract PrivacyAttemptsTest is Test {
    address bankA = address(0xA11CE);
    address bankB = address(0xB0B);

    /// keccak256(abi.encode(a)) without allocating memory, so a long search loop stays cheap.
    function h1(uint256 a) internal pure returns (bytes32 r) { assembly { mstore(0, a) r := keccak256(0, 32) } }
    /// keccak256(abi.encode(a, salt)) for the same reason.
    function h2(uint256 a, bytes32 salt) internal pure returns (bytes32 r) { assembly { mstore(0, a) mstore(32, salt) r := keccak256(0, 64) } }

    /// A `private` variable is still readable by anyone through eth_getStorageAt. The test uses vm.load, the same read.
    function test_private_keyword_does_not_hide_balance() public {
        PrivateKeywordLedger l = new PrivateKeywordLedger();
        l.credit(bankA, 1_234_567);
        // Solidity layout: mapping slot = keccak256(abi.encode(key, slotIndex)).
        bytes32 slot = keccak256(abi.encode(bankA, uint256(0)));
        uint256 read = uint256(vm.load(address(l), slot));
        console.log("RESULT private_keyword_value_read", read);
        assertEq(read, 1_234_567);
    }

    /// Unsalted hash of a round trade size: found by trying whole-number amounts from 1 upward.
    function test_unsalted_hash_is_brute_forced() public {
        HashedAmountDvP d = new HashedAmountDvP();
        bytes32 id = keccak256("trade-1");
        d.commit(id, 410_000);
        bytes32 target = d.hashOf(id);
        uint256 found; uint256 trials;
        for (uint256 a = 1; a <= 1_000_000; a++) {
            trials++;
            if (h1(a) == target) { found = a; break; }
        }
        console.log("RESULT hash_bruteforce_found", found);
        console.log("RESULT hash_bruteforce_trials", trials);
        assertEq(found, 410_000);
    }

    /// Salted commitment: the same 1 to 1,000,000 search finds nothing, because the salt is unknown. The real amount, 410,000, is inside that range.
    function test_salted_commitment_resists_the_same_search() public {
        CommitRevealDvP d = new CommitRevealDvP();
        bytes32 id = keccak256("trade-2");
        bytes32 salt = keccak256("a 256-bit secret the outsider never sees");
        d.commit(id, keccak256(abi.encode(uint256(410_000), salt)));
        bytes32 target = d.commitmentOf(id);
        uint256 matches; uint256 trials;
        for (uint256 a = 1; a <= 1_000_000; a++) {
            trials++;
            if (h2(a, bytes32(0)) == target) matches++; // outsider guesses salt = 0
        }
        console.log("RESULT salted_search_trials", trials);
        console.log("RESULT salted_search_matches", matches);
        assertEq(matches, 0);
    }

    /// ...but settling requires revealing the amount in calldata, which every node and block explorer keeps.
    function test_commit_reveal_leaks_amount_in_settlement_calldata() public {
        CommitRevealDvP d = new CommitRevealDvP();
        bytes32 id = keccak256("trade-3");
        bytes32 salt = keccak256("secret");
        uint256 amount = 410_000;
        d.fund(bankB, 1_000_000);
        d.commit(id, keccak256(abi.encode(amount, salt)));
        bytes memory callData = abi.encodeCall(CommitRevealDvP.settle, (id, bankB, bankA, amount, salt));
        vm.recordLogs();
        (bool ok, ) = address(d).call(callData);
        Vm.Log[] memory logs = vm.getRecordedLogs();
        // An outsider reads the transaction input and decodes the 4th argument (offset 4 + 3*32).
        uint256 leaked;
        assembly { leaked := mload(add(callData, add(32, add(4, 96)))) }
        console.log("RESULT reveal_settle_ok", ok ? 1 : 0);
        console.log("RESULT reveal_logs_total", logs.length);
        console.log("RESULT reveal_amount_decoded_from_calldata", leaked);
        assertTrue(ok);
        assertEq(leaked, amount);
        // The one event has only the trade id as an indexed topic and no data: the amount is not in the log.
        assertEq(logs[0].data.length, 0);
    }
}
