from http import HTTPMethod

import pytest

from pylon_client._internal.pylon_commons._unstable.endpoints import Endpoint as EndpointUnstable
from pylon_client.artanis import BlockHash, BlockNumber, NetUid, Tempo
from pylon_client.artanis.unstable import Block, GetEpochResponse
from tests.unit.asynchronous.base_test import IdentityEndpointTest


class TestIdentityGetLatestEpoch(IdentityEndpointTest):
    endpoint = EndpointUnstable.SUBNET_LATEST_EPOCH
    route_params = {"identity_name": "sn1", "netuid": 1}
    http_method = HTTPMethod.GET

    async def make_endpoint_call(self, client):
        return await client.unstable.identity.get_latest_epoch()

    @pytest.fixture
    def success_response(self) -> GetEpochResponse:
        return GetEpochResponse(
            block=Block(number=BlockNumber(1000), hash=BlockHash("0x123")),
            netuid=NetUid(1),
            tempo=Tempo(360),
            last_epoch_block=BlockNumber(993),
        )


class TestIdentityGetEpoch(IdentityEndpointTest):
    endpoint = EndpointUnstable.SUBNET_EPOCH
    route_params = {"identity_name": "sn1", "netuid": 1, "block_number": 500}
    http_method = HTTPMethod.GET

    async def make_endpoint_call(self, client):
        return await client.unstable.identity.get_epoch(block_number=BlockNumber(500))

    @pytest.fixture
    def success_response(self) -> GetEpochResponse:
        return GetEpochResponse(
            block=Block(number=BlockNumber(500), hash=BlockHash("0x500")),
            netuid=NetUid(1),
            tempo=Tempo(360),
            last_epoch_block=BlockNumber(361),
        )
