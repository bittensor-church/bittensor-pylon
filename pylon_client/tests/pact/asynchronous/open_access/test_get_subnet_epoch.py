import pytest
from httpx import codes
from pact import Pact

from pylon_client.artanis import BlockNumber, NetUid
from tests.pact.builders import build_epoch
from tests.pact.constants import BLOCK_NUMBER, NETUID, OPEN_ACCESS_TOKEN


@pytest.mark.asyncio
async def test_get_latest_epoch_success(pact: Pact, get_epoch_response_matcher: dict, pylon_client_factory):
    (
        pact.upon_receiving("a request for latest subnet epoch")
        .given("epoch exists", netuid=NETUID)
        .with_request("GET", f"/api/_unstable/openaccess/subnet/{NETUID}/block/latest/epoch")
        .with_header("Authorization", f"Bearer {OPEN_ACCESS_TOKEN}")
        .will_respond_with(codes.OK)
        .with_body(get_epoch_response_matcher, content_type="application/json")
    )

    with pact.serve() as srv:
        client = pylon_client_factory(str(srv.url))
        async with client:
            response = await client.unstable.open_access.get_latest_epoch(netuid=NetUid(NETUID))

    assert response == build_epoch(netuid=NETUID)


@pytest.mark.asyncio
async def test_get_epoch_success(pact: Pact, get_epoch_response_matcher: dict, pylon_client_factory):
    (
        pact.upon_receiving("a request for subnet epoch at specific block")
        .given("epoch exists at block", netuid=NETUID, block_number=BLOCK_NUMBER)
        .with_request("GET", f"/api/_unstable/openaccess/subnet/{NETUID}/block/{BLOCK_NUMBER}/epoch")
        .with_header("Authorization", f"Bearer {OPEN_ACCESS_TOKEN}")
        .will_respond_with(codes.OK)
        .with_body(get_epoch_response_matcher, content_type="application/json")
    )

    with pact.serve() as srv:
        client = pylon_client_factory(str(srv.url))
        async with client:
            response = await client.unstable.open_access.get_epoch(
                netuid=NetUid(NETUID), block_number=BlockNumber(BLOCK_NUMBER)
            )

    assert response == build_epoch(netuid=NETUID)
