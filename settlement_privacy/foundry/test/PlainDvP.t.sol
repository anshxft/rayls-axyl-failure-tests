// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;
import "forge-std/Test.sol";
import "../src/PlainDvP.sol";

contract PlainDvPTest is Test {
    MockToken bond; MockToken deposit; PlainDvP dvp;
    address bankA = address(0xA11CE); // seller of the bond
    address bankB = address(0xB0B);   // buyer, pays with a tokenised deposit
    address outsider = address(0xCAFE);

    function setUp() public {
        bond = new MockToken("bond"); deposit = new MockToken("deposit"); dvp = new PlainDvP();
        bond.mint(bankA, 1_000_000e18); deposit.mint(bankB, 5_000_000e18); deposit.mint(bankA, 250_000e18);
        vm.prank(bankA); bond.approve(address(dvp), type(uint256).max);
        vm.prank(bankB); deposit.approve(address(dvp), type(uint256).max);
    }

    function test_settle_and_what_an_outsider_reads() public {
        // A third party reads both banks' balances before the trade, with one call each.
        vm.startPrank(outsider);
        uint256 aBond0 = bond.balanceOf(bankA); uint256 bDep0 = deposit.balanceOf(bankB);
        vm.stopPrank();
        vm.recordLogs();
        uint256 g = gasleft();
        dvp.settle(bond, deposit, bankA, bankB, 400_000e18, 410_000e18);
        g -= gasleft();
        Vm.Log[] memory logs = vm.getRecordedLogs();
        // ERC-20 Transfer logs carry the amount in the clear.
        bytes32 transferTopic = keccak256("Transfer(address,address,uint256)");
        uint256 plainAmountLogs; uint256 firstAmount;
        for (uint256 i = 0; i < logs.length; i++) {
            if (logs[i].topics[0] == transferTopic && logs[i].data.length == 32) {
                plainAmountLogs++;
                if (plainAmountLogs == 1) firstAmount = abi.decode(logs[i].data, (uint256));
            }
        }
        uint256 aBond1 = bond.balanceOf(bankA); uint256 bDep1 = deposit.balanceOf(bankB);
        console.log("RESULT gas_settle", g);
        console.log("RESULT logs_total", logs.length);
        console.log("RESULT logs_with_plain_amount", plainAmountLogs);
        console.log("RESULT bankA_bond_before", aBond0 / 1e18);
        console.log("RESULT bankA_bond_after", aBond1 / 1e18);
        console.log("RESULT bankB_deposit_before", bDep0 / 1e18);
        console.log("RESULT bankB_deposit_after", bDep1 / 1e18);
        console.log("RESULT first_logged_amount", firstAmount / 1e18);
        assertEq(aBond1, 600_000e18); assertEq(bDep1, 4_590_000e18);
        assertEq(plainAmountLogs, 2);
    }

    function test_either_leg_fails_then_nothing_moves() public {
        vm.prank(bankB); deposit.approve(address(dvp), 1); // buyer cannot cover the cash leg
        vm.expectRevert();
        dvp.settle(bond, deposit, bankA, bankB, 400_000e18, 410_000e18);
        assertEq(bond.balanceOf(bankA), 1_000_000e18);
        assertEq(bond.balanceOf(bankB), 0);
    }
}
