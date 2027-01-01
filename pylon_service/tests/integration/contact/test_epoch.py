from __future__ import annotations

import pytest
from pylon_commons.models import SubnetEpoch
from pylon_commons.types import BlockNumber, NetUid, Tempo


@pytest.mark.asyncio
async def test_get_subnet_epoch_reads_tempo_and_last_epoch_block(open_contact, prepared_subnets):
    """
    Test that the subnet epoch carries the subnet's tempo and the block its last epoch ran at.
    """
    netuid = prepared_subnets[0].netuid
    block = await open_contact.get_latest_block()
    hyperparams = await open_contact.get_hyperparams(netuid, block)

    result = await open_contact.get_subnet_epoch(netuid, block)

    assert hyperparams is not None and hyperparams.tempo is not None
    assert result is not None
    assert result == SubnetEpoch(
        block=block, netuid=netuid, tempo=Tempo(hyperparams.tempo), last_epoch_block=result.last_epoch_block
    )
    assert 0 < result.last_epoch_block <= block.number


@pytest.mark.asyncio
async def test_get_subnet_epoch_last_epoch_block_changes_where_epoch_starts(open_contact, prepared_subnets):
    """
    Test that last_epoch_block reads as its own block from that block on and as an earlier block just before it.
    """
    netuid = prepared_subnets[0].netuid
    latest = await open_contact.get_subnet_epoch(netuid, await open_contact.get_latest_block())
    assert latest is not None
    epoch_block = await open_contact.get_block(latest.last_epoch_block)
    before_epoch_block = await open_contact.get_block(BlockNumber(latest.last_epoch_block - 1))
    assert epoch_block is not None and before_epoch_block is not None

    at_epoch = await open_contact.get_subnet_epoch(netuid, epoch_block)
    before_epoch = await open_contact.get_subnet_epoch(netuid, before_epoch_block)

    assert at_epoch is not None and before_epoch is not None
    assert at_epoch.last_epoch_block == latest.last_epoch_block
    assert before_epoch.last_epoch_block < latest.last_epoch_block


@pytest.mark.asyncio
async def test_get_subnet_epoch_of_missing_subnet_is_none(open_contact, prepared_subnets):
    """
    Test that a netuid with no registered subnet reads as None instead of default storage values.
    """
    # Prepared subnets are the last registered ones, so netuids past them have no subnet.
    missing_netuid = NetUid(max(subnet.netuid for subnet in prepared_subnets) + 100)

    result = await open_contact.get_subnet_epoch(missing_netuid, await open_contact.get_latest_block())

    assert result is None
