import pytest
from litestar.status_codes import HTTP_200_OK, HTTP_404_NOT_FOUND
from litestar.testing import AsyncTestClient
from pylon_commons.models import Block, SubnetEpoch
from pylon_commons.types import BlockHash, BlockNumber, NetUid, Tempo


@pytest.mark.asyncio
async def test_unstable_open_access_get_latest_epoch_returns_epoch(
    open_access_test_client: AsyncTestClient, mock_bt_client_factory
):
    """
    Test that the latest epoch endpoint returns the subnet's tempo and last epoch block at the latest block.
    """
    block = Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))
    epoch = SubnetEpoch(block=block, netuid=NetUid(1), tempo=Tempo(360), last_epoch_block=BlockNumber(993))
    async with mock_bt_client_factory() as mock_client:
        async with mock_client.mock_behavior(get_latest_block=[block, block], get_subnet_epoch=[epoch]):
            response = await open_access_test_client.get("/api/_unstable/openaccess/subnet/1/block/latest/epoch")

        assert mock_client.calls["get_subnet_epoch"] == [(NetUid(1), block)]

    assert response.status_code == HTTP_200_OK, response.content
    assert response.json() == {
        "block": {"number": 1000, "hash": "0xlatest"},
        "netuid": 1,
        "tempo": 360,
        "last_epoch_block": 993,
    }


@pytest.mark.asyncio
async def test_unstable_open_access_get_epoch_at_block_returns_epoch(
    open_access_test_client: AsyncTestClient, mock_bt_client_factory
):
    """
    Test that the epoch endpoint returns the subnet's tempo and last epoch block at the requested block.
    """
    latest_block = Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))
    block = Block(number=BlockNumber(500), hash=BlockHash("0xblock500"))
    epoch = SubnetEpoch(block=block, netuid=NetUid(1), tempo=Tempo(99), last_epoch_block=BlockNumber(499))
    async with mock_bt_client_factory() as mock_client:
        async with mock_client.mock_behavior(
            get_block=[block], get_latest_block=[latest_block], get_subnet_epoch=[epoch]
        ):
            response = await open_access_test_client.get("/api/_unstable/openaccess/subnet/1/block/500/epoch")

        assert mock_client.calls["get_block"] == [(BlockNumber(500),)]
        assert mock_client.calls["get_subnet_epoch"] == [(NetUid(1), block)]

    assert response.status_code == HTTP_200_OK, response.content
    assert response.json() == {
        "block": {"number": 500, "hash": "0xblock500"},
        "netuid": 1,
        "tempo": 99,
        "last_epoch_block": 499,
    }


@pytest.mark.asyncio
async def test_unstable_open_access_get_epoch_block_not_found_returns_404(
    open_access_test_client: AsyncTestClient, mock_bt_client_factory
):
    """
    Test that an unknown block returns 404 without reading the subnet's epoch storage.
    """
    async with mock_bt_client_factory() as mock_client:
        async with mock_client.mock_behavior(get_block=[None]):
            response = await open_access_test_client.get("/api/_unstable/openaccess/subnet/1/block/999999999/epoch")

        assert "get_subnet_epoch" not in mock_client.calls

    assert response.status_code == HTTP_404_NOT_FOUND, response.content
    assert response.json() == {"status_code": 404, "detail": "Block 999999999 not found."}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url,block_behaviors",
    [
        pytest.param(
            "/api/_unstable/openaccess/subnet/77/block/latest/epoch",
            {"get_latest_block": [Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))] * 2},
            id="latest_block",
        ),
        pytest.param(
            "/api/_unstable/openaccess/subnet/77/block/1000/epoch",
            {
                "get_block": [Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))],
                "get_latest_block": [Block(number=BlockNumber(1000), hash=BlockHash("0xlatest"))],
            },
            id="at_block",
        ),
    ],
)
async def test_unstable_open_access_get_epoch_subnet_not_found_returns_404(
    open_access_test_client: AsyncTestClient, mock_bt_client_factory, url, block_behaviors
):
    """
    Test that a subnet that does not exist at the block returns 404.
    """
    async with mock_bt_client_factory() as mock_client:
        async with mock_client.mock_behavior(**block_behaviors, get_subnet_epoch=[None]):
            response = await open_access_test_client.get(url)

    assert response.status_code == HTTP_404_NOT_FOUND, response.content
    assert response.json() == {"status_code": 404, "detail": "Subnet 77 not found at block 1000."}
