import pytest
from litestar.status_codes import HTTP_200_OK, HTTP_404_NOT_FOUND
from pylon_commons.models import Block, SubnetEpoch
from pylon_commons.types import BlockHash, BlockNumber, NetUid, Tempo


@pytest.mark.asyncio
async def test_unstable_identity_get_latest_epoch_returns_epoch(identity_test_client_factory, mock_bt_client_factory):
    """
    Test that the identity latest epoch endpoint returns the identity subnet's epoch state at the latest block.
    """
    block = Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))
    epoch = SubnetEpoch(block=block, netuid=NetUid(1), tempo=Tempo(360), last_epoch_block=BlockNumber(993))
    async with mock_bt_client_factory("sn1") as mock_client:
        async with mock_client.mock_behavior(get_latest_block=[block, block], get_subnet_epoch=[epoch]):
            async with identity_test_client_factory("sn1") as client:
                response = await client.get("/api/_unstable/identity/sn1/subnet/1/block/latest/epoch")

        assert mock_client.calls["get_subnet_epoch"] == [(NetUid(1), block)]

    assert response.status_code == HTTP_200_OK, response.content
    assert response.json() == {
        "block": {"number": 1000, "hash": "0xlatest"},
        "netuid": 1,
        "tempo": 360,
        "last_epoch_block": 993,
    }


@pytest.mark.asyncio
async def test_unstable_identity_get_epoch_at_block_returns_epoch(identity_test_client_factory, mock_bt_client_factory):
    """
    Test that the identity epoch endpoint returns the identity subnet's epoch state at the requested block.
    """
    latest_block = Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))
    block = Block(number=BlockNumber(500), hash=BlockHash("0xblock500"))
    epoch = SubnetEpoch(block=block, netuid=NetUid(1), tempo=Tempo(99), last_epoch_block=BlockNumber(499))
    async with mock_bt_client_factory("sn1") as mock_client:
        async with mock_client.mock_behavior(
            get_block=[block], get_latest_block=[latest_block], get_subnet_epoch=[epoch]
        ):
            async with identity_test_client_factory("sn1") as client:
                response = await client.get("/api/_unstable/identity/sn1/subnet/1/block/500/epoch")

        assert mock_client.calls["get_subnet_epoch"] == [(NetUid(1), block)]

    assert response.status_code == HTTP_200_OK, response.content
    assert response.json() == {
        "block": {"number": 500, "hash": "0xblock500"},
        "netuid": 1,
        "tempo": 99,
        "last_epoch_block": 499,
    }


@pytest.mark.asyncio
async def test_unstable_identity_get_epoch_block_not_found_returns_404(
    identity_test_client_factory, mock_bt_client_factory
):
    """
    Test that an unknown block returns 404 on the identity epoch endpoint.
    """
    async with mock_bt_client_factory("sn1") as mock_client:
        async with mock_client.mock_behavior(get_block=[None]):
            async with identity_test_client_factory("sn1") as client:
                response = await client.get("/api/_unstable/identity/sn1/subnet/1/block/999999999/epoch")

    assert response.status_code == HTTP_404_NOT_FOUND, response.content
    assert response.json() == {"status_code": 404, "detail": "Block 999999999 not found."}
