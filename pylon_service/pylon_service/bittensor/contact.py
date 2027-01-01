from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol, cast

import structlog
from bittensor.wallet import Wallet
from pylon_commons.constants import LATEST_BLOCK_MARK
from pylon_commons.currency import Currency, CurrencyRao, Token
from pylon_commons.models import CommitmentVariant, RevealedCommitment, SubnetRevealedCommitments
from pylon_commons.types import (
    AlphaPriceRao,
    BittensorNetwork,
    BlockHash,
    BlockNumber,
    Coldkey,
    CommitmentDataBytes,
    Consensus,
    Dividends,
    Emission,
    EvmAddress,
    ExtrinsicHash,
    ExtrinsicIndex,
    ExtrinsicLength,
    Hotkey,
    Incentive,
    MechanismId,
    NetUid,
    NeuronActive,
    NeuronUid,
    Port,
    PrivateKey,
    PruningScore,
    PublicKey,
    Rank,
    RevealedCommitmentData,
    RevealRound,
    Stake,
    Tempo,
    Timestamp,
    Trust,
    ValidatorPermit,
    ValidatorTrust,
    Weight,
)
from turbobt.block import Block as TurboBtBlock
from turbobt.client import Bittensor
from turbobt.neuron import Neuron as TurboBtNeuron
from turbobt.subnet import CertificateAlgorithm as TurboBtCertificateAlgorithm
from turbobt.subnet import NeuronCertificate as TurboBtNeuronCertificate
from turbobt.subnet import NeuronCertificateKeypair as TurboBtNeuronCertificateKeypair
from turbobt.subnet import SubnetHyperparams as TurboBtSubnetHyperparams
from turbobt.substrate.pallets.chain import Extrinsic as TurboBtExtrinsic
from turbobt.substrate.pallets.chain import SignedBlock
from websockets.exceptions import ConnectionClosed

from pylon_service.bittensor.exceptions import (
    BittensorTransportError,
    RuntimeApiUnavailableException,
    SubnetStateUnavailable,
)
from pylon_service.bittensor.models import (
    AxonInfo,
    AxonProtocol,
    Block,
    CertificateAlgorithm,
    CommitReveal,
    Extrinsic,
    ExtrinsicCall,
    Neuron,
    NeuronCertificate,
    NeuronCertificateKeypair,
    RawEvmKeyAssociationInfo,
    Stakes,
    SubnetCommitments,
    SubnetEpoch,
    SubnetHyperparams,
    SubnetNeurons,
    SubnetPrice,
    SubnetPriceEntry,
    SubnetPrices,
    SubnetState,
)
from pylon_service.bittensor.utils import map_to_commitment, map_to_revealed_commitment
from pylon_service.metrics import Attr, Param, bittensor_operation_duration, track_operation

logger = structlog.stdlib.get_logger(__name__)

unknown_hotkey = Hotkey("N/A")
RECONNECT_EXCEPTIONS = (AttributeError, ConnectionClosed, OSError, RuntimeError, TypeError)

# Subtensor keys per-mechanism storage by mechanism_id * GLOBAL_MAX_SUBNET_COUNT + netuid
# (pallets/subtensor/src/subnets/mechanism.rs, get_mechanism_storage_index).
GLOBAL_MAX_SUBNET_COUNT = 4096
U16_MAX = 65535


@dataclass(frozen=True)
class MechanismMetrics:
    """
    Raw per-UID mechanism storage; missing UIDs read as 0, like Subtensor's getters.
    """

    incentives: list[int]
    last_updates: list[int]

    def incentive(self, uid: int) -> Incentive:
        return Incentive(self.incentives[uid] / U16_MAX if uid < len(self.incentives) else 0.0)

    def last_update(self, uid: int) -> Timestamp:
        return Timestamp(self.last_updates[uid] if uid < len(self.last_updates) else 0)


class BittensorPort(Protocol):
    wallet: Wallet | None
    hotkey: Hotkey

    async def get_block(self, number: BlockNumber) -> Block | None: ...
    async def get_latest_block(self) -> Block: ...
    async def get_block_timestamp(self, block: Block) -> Timestamp: ...
    async def get_neurons_list(self, netuid: NetUid, block: Block) -> list[Neuron]: ...
    async def get_hyperparams(self, netuid: NetUid, block: Block) -> SubnetHyperparams | None: ...
    async def get_certificates(self, netuid: NetUid, block: Block) -> dict[Hotkey, NeuronCertificate]: ...
    async def get_certificate(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> NeuronCertificate | None: ...
    async def generate_certificate_keypair(
        self, netuid: NetUid, algorithm: CertificateAlgorithm
    ) -> NeuronCertificateKeypair | None: ...
    async def get_subnet_state(self, netuid: NetUid, block: Block) -> SubnetState | None: ...
    async def commit_weights(
        self, netuid: NetUid, mechanism_id: MechanismId, weights: dict[NeuronUid, Weight]
    ) -> RevealRound: ...
    async def set_weights(
        self, netuid: NetUid, mechanism_id: MechanismId, weights: dict[NeuronUid, Weight]
    ) -> None: ...
    async def get_neurons(self, netuid: NetUid, block: Block) -> SubnetNeurons: ...
    async def get_mechanism_metrics(
        self, netuid: NetUid, mechanism_id: MechanismId, block: Block
    ) -> MechanismMetrics | None: ...
    async def get_alpha_prices(self, block: Block) -> SubnetPrices: ...
    async def get_alpha_price(self, netuid: NetUid, block: Block) -> SubnetPrice: ...
    async def get_subnet_epoch(self, netuid: NetUid, block: Block) -> SubnetEpoch | None: ...
    async def get_commitment(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> CommitmentVariant | None: ...
    async def get_commitments(self, netuid: NetUid, block: Block) -> SubnetCommitments: ...
    async def set_commitment(self, netuid: NetUid, data: CommitmentDataBytes) -> None: ...
    async def get_extrinsic(self, block: Block, extrinsic_index: ExtrinsicIndex) -> Extrinsic | None: ...

    async def get_revealed_commitments(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> list[RevealedCommitment] | None: ...

    async def get_all_revealed_commitments(self, netuid: NetUid, block: Block) -> SubnetRevealedCommitments: ...

    async def set_revealed_commitment(
        self, netuid: NetUid, commitment: RevealedCommitmentData, block_to_reveal: int
    ) -> int: ...

    async def get_drand_last_stored_round(self, block: Block | None = None) -> int: ...

    async def get_evm_key_associations(
        self, netuid: NetUid, block: Block | None = None
    ) -> dict[NeuronUid, RawEvmKeyAssociationInfo]: ...


class AbstractBittensorContact(BittensorPort, ABC):
    """
    Thin external-service boundary for Bittensor/Subtensor transport.
    """

    def __init__(self, wallet: Wallet | None, uri: BittensorNetwork):
        self.wallet = wallet
        self.uri = uri
        try:
            self.hotkey = Hotkey(wallet.hotkey.ss58_address) if wallet else unknown_hotkey
        except Exception:
            self.hotkey = unknown_hotkey

    async def __aenter__(self):
        await self.open()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    @abstractmethod
    async def open(self) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...

    @abstractmethod
    async def recreate(self) -> None: ...

    @abstractmethod
    async def get_block(self, number: BlockNumber) -> Block | None: ...

    @abstractmethod
    async def get_latest_block(self) -> Block: ...

    @abstractmethod
    async def get_block_timestamp(self, block: Block) -> Timestamp: ...

    @abstractmethod
    async def get_neurons_list(self, netuid: NetUid, block: Block) -> list[Neuron]: ...

    @abstractmethod
    async def get_hyperparams(self, netuid: NetUid, block: Block) -> SubnetHyperparams | None: ...

    @abstractmethod
    async def get_certificates(self, netuid: NetUid, block: Block) -> dict[Hotkey, NeuronCertificate]: ...

    @abstractmethod
    async def get_certificate(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> NeuronCertificate | None: ...

    @abstractmethod
    async def generate_certificate_keypair(
        self, netuid: NetUid, algorithm: CertificateAlgorithm
    ) -> NeuronCertificateKeypair | None: ...

    @abstractmethod
    async def get_subnet_state(self, netuid: NetUid, block: Block) -> SubnetState | None: ...

    @abstractmethod
    async def commit_weights(
        self, netuid: NetUid, mechanism_id: MechanismId, weights: dict[NeuronUid, Weight]
    ) -> RevealRound: ...

    @abstractmethod
    async def set_weights(
        self, netuid: NetUid, mechanism_id: MechanismId, weights: dict[NeuronUid, Weight]
    ) -> None: ...

    @abstractmethod
    async def get_neurons(self, netuid: NetUid, block: Block) -> SubnetNeurons: ...

    @abstractmethod
    async def get_mechanism_metrics(
        self, netuid: NetUid, mechanism_id: MechanismId, block: Block
    ) -> MechanismMetrics | None:
        """
        Read a mechanism's per-UID incentive and last update; None if the subnet has no such mechanism.
        """

    @abstractmethod
    async def get_alpha_prices(self, block: Block) -> SubnetPrices:
        """
        Fetches alpha prices (in rao) for all subnets at the given block.
        """

    @abstractmethod
    async def get_alpha_price(self, netuid: NetUid, block: Block) -> SubnetPrice:
        """
        Fetches the alpha price (in rao) for a single subnet at the given block.
        """

    @abstractmethod
    async def get_subnet_epoch(self, netuid: NetUid, block: Block) -> SubnetEpoch | None:
        """
        Reads the subnet's Tempo and LastEpochBlock storage at the given block; None if the subnet does not exist.
        """

    @abstractmethod
    async def get_commitment(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> CommitmentVariant | None:
        """
        Fetches commitment data for a hotkey in a subnet. If no hotkey is provided, the hotkey of the client's wallet
        is used.
        """

    @abstractmethod
    async def get_revealed_commitments(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> list[RevealedCommitment] | None:
        """
        Fetches revealed commitments for a hotkey in a subnet. If no hotkey is provided, the hotkey of the client's wallet
        is used.
        """

    @abstractmethod
    async def get_all_revealed_commitments(self, netuid: NetUid, block: Block) -> SubnetRevealedCommitments:
        """
        Fetches all revealed commitments for a subnet at the given block.
        """

    @abstractmethod
    async def set_revealed_commitment(
        self, netuid: NetUid, commitment: RevealedCommitmentData, block_to_reveal: int
    ) -> int:
        """
        Sets revealed commitment on chain with retry logic.

        Returns:
            Reveal round for revealed commitment created.
        """

    @abstractmethod
    async def get_drand_last_stored_round(self, block: Block | None = None) -> int:
        """
        Fetches the last stored drand round from the blockchain.

        Args:
            block: The optional block to query the last stored round at.

        Returns:
            The last stored drand round.
        """

    @abstractmethod
    async def get_commitments(self, netuid: NetUid, block: Block) -> SubnetCommitments: ...

    @abstractmethod
    async def set_commitment(self, netuid: NetUid, data: CommitmentDataBytes) -> None: ...

    @abstractmethod
    async def get_extrinsic(self, block: Block, extrinsic_index: ExtrinsicIndex) -> Extrinsic | None: ...

    @abstractmethod
    async def get_evm_key_associations(
        self, netuid: NetUid, block: Block | None = None
    ) -> dict[NeuronUid, RawEvmKeyAssociationInfo]: ...


class TurboBtContact(AbstractBittensorContact):
    def __init__(self, wallet: Wallet | None, uri: BittensorNetwork):
        super().__init__(wallet, uri)
        self._raw_client: Bittensor | None = None
        self._is_client_ready = asyncio.Event()

    async def _get_bt_client(self) -> Bittensor:
        if self._raw_client is None:
            raise AttributeError("The contact is not open.")
        async with asyncio.timeout(5):
            await self._is_client_ready.wait()
        return self._raw_client

    async def open(self) -> None:
        assert self._raw_client is None, "The contact is already open."
        logger.info("opening_turbobt_contact", uri=self.uri)
        self._raw_client = Bittensor(wallet=self.wallet, uri=self.uri)
        await asyncio.shield(self._raw_client.__aenter__())
        self._is_client_ready.set()

    async def recreate(self) -> None:
        await self._recreate_bt_client()

    async def close(self) -> None:
        logger.info("closing_turbobt_contact", uri=self.uri)
        assert self._raw_client is not None, "The contact is already closed."
        async with asyncio.timeout(5):
            await self._is_client_ready.wait()
        raw_client = self._raw_client
        self._raw_client = None
        self._is_client_ready.clear()
        await asyncio.shield(raw_client.__aexit__(None, None, None))

    async def _recreate_bt_client(self) -> None:
        assert self._raw_client is not None, "The contact is None so cannot be recreated."
        logger.info("recreating_bittensor_contact", uri=self.uri)
        if not self._is_client_ready.is_set():
            async with asyncio.timeout(5):
                await self._is_client_ready.wait()
            return
        self._is_client_ready.clear()
        try:
            old_client = self._raw_client
            try:
                await asyncio.shield(old_client.__aexit__(None, None, None))
            except Exception as exc:
                logger.warning(
                    "old_bittensor_contact_close_failed",
                    uri=self.uri,
                    error=self._transport_gist(exc),
                )
            self._raw_client = Bittensor(wallet=self.wallet, uri=self.uri)
            await asyncio.shield(self._raw_client.__aenter__())
        finally:
            self._is_client_ready.set()

    def _transport_gist(self, exc: BaseException) -> str:
        message = str(exc).strip()
        return f"{type(exc).__name__}: {message}" if message else type(exc).__name__

    def _transport_error(self, operation_name: str, exc: BaseException) -> BittensorTransportError:
        return BittensorTransportError(operation=operation_name, uri=str(self.uri), original_exception=exc)

    async def _protect_turbobt[T](self, operation_name: str, coro_factory: Callable[[Bittensor], Awaitable[T]]) -> T:
        bt_client = await self._get_bt_client()
        try:
            return await asyncio.shield(coro_factory(bt_client))
        except asyncio.CancelledError as cancelled_error:
            logger.info("bittensor_operation_cancelled", operation=operation_name, uri=self.uri)
            try:
                await asyncio.shield(self._recreate_bt_client())
            except asyncio.CancelledError:
                logger.info(
                    "contact_recreation_cancelled",
                    operation=operation_name,
                    uri=self.uri,
                )
            except Exception as exc:
                logger.warning(
                    "contact_recreation_failed",
                    operation=operation_name,
                    uri=self.uri,
                    error=self._transport_gist(exc),
                )
            raise cancelled_error from None
        except RECONNECT_EXCEPTIONS as exc:
            logger.info(
                "recoverable_transport_error",
                operation=operation_name,
                uri=self.uri,
                error=self._transport_gist(exc),
            )
            try:
                await asyncio.shield(self._recreate_bt_client())
            except Exception as recreate_exc:
                raise self._transport_error(operation_name, recreate_exc) from recreate_exc
            bt_client = await self._get_bt_client()
            try:
                return await asyncio.shield(coro_factory(bt_client))
            except RECONNECT_EXCEPTIONS as retry_exc:
                raise self._transport_error(operation_name, retry_exc) from retry_exc

    def _resolve_hotkey(self, hotkey: Hotkey | None) -> Hotkey:
        if hotkey:
            return hotkey
        if self.wallet is None:
            raise ValueError("No hotkey provided while the contact has no wallet.")
        return Hotkey(self.wallet.hotkey.ss58_address)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "hotkey": Attr("hotkey")},
    )
    async def get_block(self, number: BlockNumber) -> Block | None:
        block_obj = await self._protect_turbobt("get_block", lambda c: c.block(number).get())
        if block_obj is None or block_obj.number is None or block_obj.hash is None:
            return None
        return Block(number=BlockNumber(block_obj.number), hash=BlockHash(block_obj.hash))

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "hotkey": Attr("hotkey")},
    )
    async def get_latest_block(self) -> Block:
        block = await self.get_block(BlockNumber(LATEST_BLOCK_MARK))
        assert block is not None, "Latest block should always exist"
        return block

    async def get_block_timestamp(self, block: Block) -> Timestamp:
        async def _get_timestamp(bt_client: Bittensor):
            turbobt_block: TurboBtBlock = await bt_client.block(block.number).get()
            return await turbobt_block.get_timestamp()

        timestamp = await self._protect_turbobt("get_block_timestamp", _get_timestamp)
        return Timestamp(int(timestamp.timestamp()))

    @staticmethod
    async def _translate_neuron(neuron: TurboBtNeuron, stakes: Stakes) -> Neuron:
        return Neuron(
            uid=NeuronUid(neuron.uid),
            coldkey=Coldkey(neuron.coldkey),
            hotkey=Hotkey(neuron.hotkey),
            active=NeuronActive(neuron.active),
            axon_info=AxonInfo(
                ip=neuron.axon_info.ip,
                port=Port(neuron.axon_info.port),
                protocol=AxonProtocol(neuron.axon_info.protocol),
            ),
            stake=Stake(neuron.stake),
            rank=Rank(neuron.rank),
            emission=Emission(Currency[Token.ALPHA](neuron.emission)),
            incentive=Incentive(neuron.incentive),
            consensus=Consensus(neuron.consensus),
            trust=Trust(neuron.trust),
            validator_trust=ValidatorTrust(neuron.validator_trust),
            dividends=Dividends(neuron.dividends),
            last_update=Timestamp(neuron.last_update),
            validator_permit=ValidatorPermit(neuron.validator_permit),
            pruning_score=PruningScore(neuron.pruning_score),
            stakes=stakes,
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_neurons_list(self, netuid: NetUid, block: Block) -> list[Neuron]:
        neurons = await self._protect_turbobt(
            "get_neurons_list", lambda c: c.subnet(netuid).list_neurons(block_hash=block.hash)
        )
        state = await self.get_subnet_state(netuid, block)
        if state is None:
            raise SubnetStateUnavailable(f"Subnet state not available for netuid={netuid} at block={block.number}")
        stakes = state.hotkeys_stakes
        return [await self._translate_neuron(neuron, stakes[Hotkey(neuron.hotkey)]) for neuron in neurons]

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_neurons(self, netuid: NetUid, block: Block) -> SubnetNeurons:
        neurons = await self.get_neurons_list(netuid, block)
        return SubnetNeurons(block=block, neurons={neuron.hotkey: neuron for neuron in neurons})

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_mechanism_metrics(
        self, netuid: NetUid, mechanism_id: MechanismId, block: Block
    ) -> MechanismMetrics | None:
        async def read(client: Bittensor) -> MechanismMetrics | None:
            state = client.subtensor.state
            # Runtimes that predate mechanisms lack MechanismCountCurrent; turbobt's getStorage would then fail with
            # an AttributeError, so treat the subnet as having only mechanism 0.
            await state.substrate._init_runtime()
            metadata = state.substrate._metadata
            assert metadata is not None, "Runtime metadata should be loaded"
            pallet = metadata.get_metadata_pallet("SubtensorModule")
            count = None
            if pallet.get_storage_function("MechanismCountCurrent") is not None:
                count = await state.getStorage("SubtensorModule.MechanismCountCurrent", netuid, block_hash=block.hash)
            if not 0 <= mechanism_id < (count or 1):
                return None
            index = mechanism_id * GLOBAL_MAX_SUBNET_COUNT + netuid
            incentives = await state.getStorage("SubtensorModule.Incentive", index, block_hash=block.hash)
            last_updates = await state.getStorage("SubtensorModule.LastUpdate", index, block_hash=block.hash)
            return MechanismMetrics(
                incentives=[int(value) for value in incentives or []],
                last_updates=[int(value) for value in last_updates or []],
            )

        return await self._protect_turbobt("get_mechanism_metrics", read)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "hotkey": Attr("hotkey")},
    )
    async def get_alpha_prices(self, block: Block) -> SubnetPrices:
        # No None/empty guard is needed here (unlike get_block/get_certificates): the SwapRuntimeApi
        # call either raises a meaningful turbobt error (UnknownBlock for a pruned/unknown block,
        # KeyError if the runtime API is absent) or returns a SCALE-decoded list. An empty list is the
        # worst harmless case and simply yields an empty `prices` dict. Verified against the localchain
        # in tests/integration/contact/test_prices.py.
        result = cast(
            "list[dict[str, int]]",
            await self._protect_turbobt(
                "get_alpha_prices",
                lambda c: c.subtensor.api_call("SwapRuntimeApi", "current_alpha_price_all", block_hash=block.hash),
            ),
        )
        prices = {
            NetUid(entry["netuid"]): SubnetPriceEntry(value=AlphaPriceRao(CurrencyRao[Token.TAO](entry["price"])))
            for entry in result
        }
        return SubnetPrices(block=block, prices=prices)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_alpha_price(self, netuid: NetUid, block: Block) -> SubnetPrice:
        # No None guard is needed (see get_alpha_prices): the SwapRuntimeApi call decodes to an int
        # (an unknown netuid yields the runtime default price, not None) or raises a meaningful turbobt
        # error. Verified against the localchain in tests/integration/contact/test_prices.py.
        result = cast(
            "int",
            await self._protect_turbobt(
                "get_alpha_price",
                lambda c: c.subtensor.api_call(
                    "SwapRuntimeApi", "current_alpha_price", block_hash=block.hash, netuid=netuid
                ),
            ),
        )
        return SubnetPrice(
            block=block, netuid=netuid, price=SubnetPriceEntry(value=AlphaPriceRao(CurrencyRao[Token.TAO](result)))
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_subnet_epoch(self, netuid: NetUid, block: Block) -> SubnetEpoch | None:
        async def read(client: Bittensor) -> SubnetEpoch | None:
            state = client.subtensor.state
            # turbobt's getStorage returns None for a key that was never written instead of the storage default, so
            # a subnet that does not exist reads NetworksAdded as None.
            if not await state.getStorage("SubtensorModule.NetworksAdded", netuid, block_hash=block.hash):
                return None
            # A runtime without LastEpochBlock would make turbobt's getStorage fail with an AttributeError.
            metadata = state.substrate._metadata
            assert metadata is not None, "Runtime metadata should be loaded"
            if metadata.get_metadata_pallet("SubtensorModule").get_storage_function("LastEpochBlock") is None:
                raise RuntimeApiUnavailableException(
                    detail=f"SubtensorModule.LastEpochBlock storage is not available in the runtime of {self.uri}."
                )
            tempo = await state.getStorage("SubtensorModule.Tempo", netuid, block_hash=block.hash)
            last_epoch_block = await state.getStorage("SubtensorModule.LastEpochBlock", netuid, block_hash=block.hash)
            if tempo is None:
                raise SubnetStateUnavailable(f"Tempo not stored for netuid={netuid} at block={block.number}")
            # Subnet registration and the dynamic-tempo migration write LastEpochBlock for every subnet, so an
            # unwritten key means a block from before the runtime that introduced it. The metadata guard above does
            # not catch that: turbobt loads metadata for the node's current runtime, not for the block's.
            if last_epoch_block is None:
                raise RuntimeApiUnavailableException(
                    detail=f"SubtensorModule.LastEpochBlock is not stored for netuid={netuid} at block {block.number}."
                )
            return SubnetEpoch(
                block=block,
                netuid=netuid,
                tempo=Tempo(int(tempo)),
                last_epoch_block=BlockNumber(int(last_epoch_block)),
            )

        return await self._protect_turbobt("get_subnet_epoch", read)

    @staticmethod
    async def _translate_hyperparams(params: TurboBtSubnetHyperparams) -> SubnetHyperparams:
        translated_params: dict[str, Any] = dict(params)
        if (commit_reveal := translated_params.get("commit_reveal_weights_enabled")) is not None:
            translated_params["commit_reveal_weights_enabled"] = (
                CommitReveal.V4 if commit_reveal else CommitReveal.DISABLED
            )
        return SubnetHyperparams(**translated_params)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_hyperparams(self, netuid: NetUid, block: Block) -> SubnetHyperparams | None:
        params = await self._protect_turbobt(
            "get_hyperparams", lambda c: c.subnet(netuid).get_hyperparameters(block_hash=block.hash)
        )
        if not params:
            return None
        return await self._translate_hyperparams(params)

    @staticmethod
    async def _translate_certificate(certificate: TurboBtNeuronCertificate) -> NeuronCertificate:
        return NeuronCertificate(
            algorithm=CertificateAlgorithm(certificate["algorithm"]),
            public_key=PublicKey(certificate["public_key"]),
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_certificates(self, netuid: NetUid, block: Block) -> dict[Hotkey, NeuronCertificate]:
        certificates = await self._protect_turbobt(
            "get_certificates", lambda c: c.subnet(netuid).neurons.get_certificates(block_hash=block.hash)
        )
        if not certificates:
            return {}
        return {
            Hotkey(hotkey): await self._translate_certificate(certificate)
            for hotkey, certificate in certificates.items()
        }

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_certificate(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> NeuronCertificate | None:
        resolved_hotkey = self._resolve_hotkey(hotkey)
        certificate = await self._protect_turbobt(
            "get_certificate",
            lambda c: c.subnet(netuid).neuron(hotkey=resolved_hotkey).get_certificate(block_hash=block.hash),
        )
        if certificate:
            certificate = await self._translate_certificate(certificate)
        return certificate

    @staticmethod
    async def _translate_certificate_keypair(keypair: TurboBtNeuronCertificateKeypair) -> NeuronCertificateKeypair:
        return NeuronCertificateKeypair(
            algorithm=CertificateAlgorithm(keypair["algorithm"]),
            public_key=PublicKey(keypair["public_key"]),
            private_key=PrivateKey(keypair["private_key"]),
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def generate_certificate_keypair(
        self, netuid: NetUid, algorithm: CertificateAlgorithm
    ) -> NeuronCertificateKeypair | None:
        keypair = await self._protect_turbobt(
            "generate_certificate_keypair",
            lambda c: c.subnet(netuid).neurons.generate_certificate_keypair(
                algorithm=TurboBtCertificateAlgorithm(algorithm)
            ),
        )
        if keypair:
            keypair = await self._translate_certificate_keypair(keypair)
        return keypair

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_subnet_state(self, netuid: NetUid, block: Block) -> SubnetState | None:
        state = await self._protect_turbobt("get_subnet_state", lambda c: c.subnet(netuid).get_state(block.hash))
        if state is None:
            return None
        return SubnetState(**state)  # type: ignore[arg-type]

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def commit_weights(
        self,
        netuid: NetUid,
        mechanism_id: MechanismId,
        weights: dict[NeuronUid, Weight],
    ) -> RevealRound:
        from pylon_service.settings import settings

        normalized_weights = {int(uid): float(weight) for uid, weight in weights.items()}
        block_time = settings.block_duration_seconds
        reveal_round = await self._protect_turbobt(
            "commit_weights",
            lambda c: c.subnet(netuid).weights.commit(
                normalized_weights, mechanism_id=mechanism_id, block_time=block_time
            ),
        )
        return RevealRound(reveal_round)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def set_weights(self, netuid: NetUid, mechanism_id: MechanismId, weights: dict[NeuronUid, Weight]) -> None:
        normalized_weights = {int(uid): float(weight) for uid, weight in weights.items()}
        await self._protect_turbobt(
            "set_weights",
            lambda c: c.subnet(netuid).weights.set(normalized_weights, mechanism_id=mechanism_id),
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_commitment(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> CommitmentVariant | None:
        resolved_hotkey = self._resolve_hotkey(hotkey)
        result = await self._protect_turbobt(
            "get_commitment", lambda c: c.subnet(netuid).commitments.get(resolved_hotkey, block_hash=block.hash)
        )
        if result is None:
            return None
        return map_to_commitment(result, resolved_hotkey)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_revealed_commitments(
        self, netuid: NetUid, block: Block, hotkey: Hotkey | None = None
    ) -> list[RevealedCommitment] | None:
        resolved_hotkey = self._resolve_hotkey(hotkey)
        raw_commitments = await self._protect_turbobt(
            "get_revealed_commitments",
            lambda c: c.subnet(netuid).commitments.get_revealed(resolved_hotkey, block_hash=block.hash),
        )
        if raw_commitments is None:
            return None
        return [map_to_revealed_commitment(result, resolved_hotkey) for result in raw_commitments]

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_commitments(self, netuid: NetUid, block: Block) -> SubnetCommitments:
        raw_commitments = await self._protect_turbobt(
            "get_commitments", lambda c: c.subnet(netuid).commitments.fetch(block_hash=block.hash)
        )
        commitments = {
            Hotkey(hotkey_str): map_to_commitment(result, Hotkey(hotkey_str))
            for hotkey_str, result in raw_commitments.items()
        }
        return SubnetCommitments(block=block, commitments=commitments)

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def get_all_revealed_commitments(self, netuid: NetUid, block: Block) -> SubnetRevealedCommitments:
        raw_commitments = await self._protect_turbobt(
            "get_revealed_commitments", lambda c: c.subnet(netuid).commitments.fetch_revealed(block_hash=block.hash)
        )
        commitments: dict[Hotkey, list[RevealedCommitment]] = {}
        for hotkey_str, results in raw_commitments.items():
            hotkey = Hotkey(hotkey_str)
            commitments[hotkey] = [map_to_revealed_commitment(result, hotkey) for result in results]
        return SubnetRevealedCommitments(block=block, commitments=commitments)

    @track_operation(
        bittensor_operation_duration,
        labels={
            "uri": Attr("uri"),
            "netuid": Param("netuid"),
            "hotkey": Attr("hotkey"),
        },
    )
    async def set_revealed_commitment(
        self, netuid: NetUid, commitment: RevealedCommitmentData, block_to_reveal: int
    ) -> int:
        from pylon_service.settings import settings

        block_time = settings.block_duration_seconds
        return await self._protect_turbobt(
            "set_revealed_commitment",
            lambda c: c.subnet(netuid).commitments.set_revealed(commitment, block_to_reveal, block_time),
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "hotkey": Attr("hotkey")},
    )
    async def get_drand_last_stored_round(self, block: Block | None = None) -> int:
        logger.debug("fetching_drand_last_stored_round", uri=self.uri)
        return await self._protect_turbobt(
            "get_drand_last_stored_round",
            lambda c: c.drand.get_last_stored_round(block.hash if block else None),
        )

    @track_operation(
        bittensor_operation_duration,
        labels={"uri": Attr("uri"), "netuid": Param("netuid"), "hotkey": Attr("hotkey")},
    )
    async def set_commitment(self, netuid: NetUid, data: CommitmentDataBytes) -> None:
        await self._protect_turbobt("set_commitment", lambda c: c.subnet(netuid).commitments.set(bytes(data)))

    async def get_extrinsic(self, block: Block, extrinsic_index: ExtrinsicIndex) -> Extrinsic | None:
        signed_block = await self._get_signed_block(block)
        if signed_block is None:
            return None

        extrinsics: list[TurboBtExtrinsic] = signed_block["block"]["extrinsics"]  # type: ignore[assignment]
        if extrinsic_index >= len(extrinsics):
            return None

        raw_extrinsic = extrinsics[extrinsic_index]
        return self._translate_extrinsic(raw_extrinsic, block.number, extrinsic_index)

    async def _get_signed_block(self, block: Block) -> SignedBlock | None:
        return await self._protect_turbobt("get_signed_block", lambda c: c.subtensor.chain.getBlock(block.hash))

    async def get_evm_key_associations(
        self, netuid: NetUid, block: Block | None = None
    ) -> dict[NeuronUid, RawEvmKeyAssociationInfo]:
        associations = await self._protect_turbobt(
            "get_evm_key_associations",
            lambda c: c.subnet(netuid).associated_evm_addresses.fetch(block_hash=block.hash if block else None),
        )
        return {
            NeuronUid(uid): RawEvmKeyAssociationInfo(
                evm_address=EvmAddress(association_info.h160_address),
                last_block_where_ownership_was_proven=BlockNumber(association_info.last_block),
            )
            for uid, association_info in associations.items()
        }

    @staticmethod
    def _translate_extrinsic(
        raw_extrinsic: TurboBtExtrinsic, block_number: BlockNumber, extrinsic_index: ExtrinsicIndex
    ) -> Extrinsic:
        call_data = raw_extrinsic.get("call", {})
        call = ExtrinsicCall(
            call_module=call_data.get("call_module", ""),
            call_function=call_data.get("call_function", ""),
            call_args=call_data.get("call_args", []),
            **{k: v for k, v in call_data.items() if k not in ("call_module", "call_function", "call_args")},
        )

        return Extrinsic(
            block_number=block_number,
            extrinsic_index=extrinsic_index,
            extrinsic_hash=ExtrinsicHash(raw_extrinsic.get("extrinsic_hash", "")),
            extrinsic_length=ExtrinsicLength(raw_extrinsic.get("extrinsic_length", 0)),
            address=raw_extrinsic.get("address"),
            call=call,
            **{
                k: v
                for k, v in raw_extrinsic.items()
                if k not in ("extrinsic_hash", "extrinsic_length", "address", "call")
            },
        )


@dataclass(slots=True)
class ContactFactory:
    contact_cls: type[AbstractBittensorContact] = TurboBtContact

    def create(self, wallet: Wallet | None, uri: BittensorNetwork) -> AbstractBittensorContact:
        return self.contact_cls(wallet=wallet, uri=uri)
