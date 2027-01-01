from typing import Any, cast

from pylon_client._internal.api.abstract_async import (
    AbstractAsyncIdentityApi,
    AbstractAsyncOpenAccessApi,
)
from pylon_client._internal.pylon_commons._unstable.requests import (
    GetAllRevealedCommitmentsRequest,
    GetCertificateRequest,
    GetCommitmentRequest,
    GetCommitmentsRequest,
    GetDrandLastStoredRoundRequest,
    GetEpochRequest,
    GetEvmLogsRequest,
    GetExtrinsicRequest,
    GetIdentitiesRequest,
    GetLatestBlockInfoRequest,
    GetLatestEpochRequest,
    GetLatestEvmAssociationsRequest,
    GetLatestNeuronsRequest,
    GetLatestPriceRequest,
    GetLatestPricesRequest,
    GetLatestValidatorsRequest,
    GetNeuronsRequest,
    GetOwnCommitmentRequest,
    GetOwnRevealedCommitmentsRequest,
    GetPriceRequest,
    GetPricesRequest,
    GetRecentNeuronsRequest,
    GetRevealedCommitmentsRequest,
    GetValidatorsRequest,
    GetWeightsStatusRequest,
    SetCommitmentRequest,
    SetRevealedCommitmentRequest,
    SetWeightsRequest,
)
from pylon_client._internal.pylon_commons.apiver import ApiVersion
from pylon_client._internal.pylon_commons.exceptions import PylonMisconfigured
from pylon_client._internal.pylon_commons.types import (
    BlockNumber,
    CommitmentDataBytes,
    CommitmentDataHex,
    ExtrinsicIndex,
    Hotkey,
    MechanismId,
    NetUid,
    RevealedCommitmentData,
    Weight,
)
from pylon_client._internal.pylon_commons.types import evm as evm_types


class AsyncOpenAccessApi(AbstractAsyncOpenAccessApi):
    api_version = ApiVersion.UNSTABLE

    async def _get_neurons_request(
        self, netuid: NetUid, block_number: BlockNumber, mechanism_id: MechanismId = MechanismId(0)
    ) -> GetNeuronsRequest:
        return GetNeuronsRequest(
            netuid=netuid,
            block_number=block_number,
            mechanism_id=mechanism_id,
        )

    async def _get_latest_neurons_request(
        self, netuid: NetUid, mechanism_id: MechanismId = MechanismId(0)
    ) -> GetLatestNeuronsRequest:
        return GetLatestNeuronsRequest(netuid=netuid, mechanism_id=mechanism_id)

    async def _get_recent_neurons_request(self, netuid: NetUid) -> GetRecentNeuronsRequest:
        return GetRecentNeuronsRequest(netuid=netuid)

    async def _get_commitments_request(self, netuid: NetUid) -> GetCommitmentsRequest:
        return GetCommitmentsRequest(netuid=netuid)

    async def _get_all_revealed_commitments_request(self, netuid: NetUid) -> GetAllRevealedCommitmentsRequest:
        return GetAllRevealedCommitmentsRequest(netuid=netuid)

    async def _get_commitment_request(self, netuid: NetUid, hotkey: Hotkey) -> GetCommitmentRequest:
        return GetCommitmentRequest(netuid=netuid, hotkey=hotkey)

    async def _get_revealed_commitments_request(self, netuid: NetUid, hotkey: Hotkey) -> GetRevealedCommitmentsRequest:
        return GetRevealedCommitmentsRequest(netuid=netuid, hotkey=hotkey)

    async def _get_validators_request(self, netuid: NetUid, block_number: BlockNumber) -> GetValidatorsRequest:
        return GetValidatorsRequest(netuid=netuid, block_number=block_number)

    async def _get_latest_validators_request(self, netuid: NetUid) -> GetLatestValidatorsRequest:
        return GetLatestValidatorsRequest(netuid=netuid)

    async def _get_latest_block_info_request(self) -> GetLatestBlockInfoRequest:
        return GetLatestBlockInfoRequest()

    async def _get_latest_prices_request(self) -> GetLatestPricesRequest:
        return GetLatestPricesRequest()

    async def _get_prices_request(self, block_number: BlockNumber) -> GetPricesRequest:
        return GetPricesRequest(block_number=block_number)

    async def _get_latest_price_request(self, netuid: NetUid) -> GetLatestPriceRequest:
        return GetLatestPriceRequest(netuid=netuid)

    async def _get_price_request(self, netuid: NetUid, block_number: BlockNumber) -> GetPriceRequest:
        return GetPriceRequest(netuid=netuid, block_number=block_number)

    async def _get_latest_epoch_request(self, netuid: NetUid) -> GetLatestEpochRequest:
        return GetLatestEpochRequest(netuid=netuid)

    async def _get_epoch_request(self, netuid: NetUid, block_number: BlockNumber) -> GetEpochRequest:
        return GetEpochRequest(netuid=netuid, block_number=block_number)

    async def _get_extrinsic_request(
        self, block_number: BlockNumber, extrinsic_index: ExtrinsicIndex
    ) -> GetExtrinsicRequest:
        return GetExtrinsicRequest(block_number=block_number, extrinsic_index=extrinsic_index)

    async def _get_drand_last_stored_round_request(self) -> GetDrandLastStoredRoundRequest:
        return GetDrandLastStoredRoundRequest()

    async def _get_latest_evm_associations_request(self, netuid: NetUid) -> GetLatestEvmAssociationsRequest:
        return GetLatestEvmAssociationsRequest(netuid=netuid)

    async def _get_evm_logs_request(
        self,
        contract_address: evm_types.Address,
        from_block: evm_types.BlockNumber,
        to_block: evm_types.BlockNumber,
        abi: list[dict[str, Any]],
    ) -> GetEvmLogsRequest:
        return GetEvmLogsRequest(
            contract_address=contract_address,
            from_block=from_block,
            to_block=to_block,
            abi=abi,
        )

    async def _get_certificate_request(self, netuid: NetUid, hotkey: Hotkey) -> GetCertificateRequest:
        return GetCertificateRequest(netuid=netuid, hotkey=hotkey)


class AsyncIdentityApi(AbstractAsyncIdentityApi):
    api_version = ApiVersion.UNSTABLE

    async def _fetch_netuid(self) -> None:
        response = await self._send_request(GetIdentitiesRequest())
        if self.identity_name not in response.identities:
            raise PylonMisconfigured(f"Identity '{self.identity_name}' is not configured on the server.")
        self._netuid = response.identities[self.identity_name]

    async def _get_neurons_request(
        self, block_number: BlockNumber, mechanism_id: MechanismId = MechanismId(0)
    ) -> GetNeuronsRequest:
        return GetNeuronsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            block_number=block_number,
            mechanism_id=mechanism_id,
        )

    async def _get_latest_neurons_request(self, mechanism_id: MechanismId = MechanismId(0)) -> GetLatestNeuronsRequest:
        return GetLatestNeuronsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            mechanism_id=mechanism_id,
        )

    async def _get_recent_neurons_request(self) -> GetRecentNeuronsRequest:
        return GetRecentNeuronsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
        )

    async def _put_weights_request(self, weights: dict[Hotkey, Weight], mechanism_id: MechanismId) -> SetWeightsRequest:
        return SetWeightsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            weights=weights,
            mechanism_id=mechanism_id,
        )

    async def _get_weights_status_request(
        self,
        mechanism_id: MechanismId,
        block_number: BlockNumber,
    ) -> GetWeightsStatusRequest:
        return GetWeightsStatusRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            mechanism_id=mechanism_id,
            block_number=block_number,
        )

    async def _get_commitments_request(self) -> GetCommitmentsRequest:
        return GetCommitmentsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
        )

    async def _get_all_revealed_commitments_request(self) -> GetAllRevealedCommitmentsRequest:
        return GetAllRevealedCommitmentsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
        )

    async def _get_commitment_request(self, hotkey: Hotkey) -> GetCommitmentRequest:
        return GetCommitmentRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            hotkey=hotkey,
        )

    async def _get_revealed_commitments_request(self, hotkey: Hotkey) -> GetRevealedCommitmentsRequest:
        return GetRevealedCommitmentsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            hotkey=hotkey,
        )

    async def _get_own_commitment_request(self) -> GetOwnCommitmentRequest:
        return GetOwnCommitmentRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
        )

    async def _get_own_revealed_commitments_request(self) -> GetOwnRevealedCommitmentsRequest:
        return GetOwnRevealedCommitmentsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
        )

    async def _set_commitment_request(
        self, commitment: CommitmentDataBytes | CommitmentDataHex
    ) -> SetCommitmentRequest:
        return SetCommitmentRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            commitment=cast(CommitmentDataBytes, commitment),
        )

    async def _set_revealed_commitment_request(
        self, commitment: str, blocks_until_reveal: int = 360
    ) -> SetRevealedCommitmentRequest:
        return SetRevealedCommitmentRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            commitment=RevealedCommitmentData(commitment),
            blocks_until_reveal=blocks_until_reveal,
        )

    async def _get_validators_request(self, block_number: BlockNumber) -> GetValidatorsRequest:
        return GetValidatorsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            block_number=block_number,
        )

    async def _get_latest_validators_request(self) -> GetLatestValidatorsRequest:
        return GetLatestValidatorsRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
        )

    async def _get_latest_block_info_request(self) -> GetLatestBlockInfoRequest:
        return GetLatestBlockInfoRequest()

    async def _get_latest_prices_request(self) -> GetLatestPricesRequest:
        return GetLatestPricesRequest()

    async def _get_prices_request(self, block_number: BlockNumber) -> GetPricesRequest:
        return GetPricesRequest(block_number=block_number)

    async def _get_latest_price_request(self) -> GetLatestPriceRequest:
        return GetLatestPriceRequest(netuid=self.netuid, identity_name=self.identity_name)

    async def _get_price_request(self, block_number: BlockNumber) -> GetPriceRequest:
        return GetPriceRequest(netuid=self.netuid, identity_name=self.identity_name, block_number=block_number)

    async def _get_latest_epoch_request(self) -> GetLatestEpochRequest:
        return GetLatestEpochRequest(netuid=self.netuid, identity_name=self.identity_name)

    async def _get_epoch_request(self, block_number: BlockNumber) -> GetEpochRequest:
        return GetEpochRequest(netuid=self.netuid, identity_name=self.identity_name, block_number=block_number)

    async def _get_extrinsic_request(
        self, block_number: BlockNumber, extrinsic_index: ExtrinsicIndex
    ) -> GetExtrinsicRequest:
        return GetExtrinsicRequest(block_number=block_number, extrinsic_index=extrinsic_index)

    async def _get_drand_last_stored_round_request(self) -> GetDrandLastStoredRoundRequest:
        return GetDrandLastStoredRoundRequest()

    async def _get_latest_evm_associations_request(self) -> GetLatestEvmAssociationsRequest:
        return GetLatestEvmAssociationsRequest(netuid=self.netuid, identity_name=self.identity_name)

    async def _get_certificate_request(self, hotkey: Hotkey) -> GetCertificateRequest:
        return GetCertificateRequest(
            netuid=self.netuid,
            identity_name=self.identity_name,
            hotkey=hotkey,
        )
