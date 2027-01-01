import re
import typing

from pydantic import BaseModel, Field, field_validator

from ..apiver import ApiVersion
from ..types import BlockNumber, ExtrinsicIndex, Hotkey, IdentityName, MechanismId, NetUid
from ..types import evm as evm_types
from .bodies import EvmLogsBody, SetCommitmentBody, SetRevealedCommitmentBody, SetWeightsBody
from .models import CertificateAlgorithm
from .responses import (
    GetAllRevealedCommitmentsResponse,
    GetCertificateResponse,
    GetCommitmentResponse,
    GetCommitmentsResponse,
    GetDrandLastStoredRoundResponse,
    GetEpochResponse,
    GetEvmLogsResponse,
    GetExtrinsicResponse,
    GetIdentitiesResponse,
    GetLatestBlockInfoResponse,
    GetLatestEvmAssociationsResponse,
    GetNeuronsResponse,
    GetPriceResponse,
    GetPricesResponse,
    GetRevealedCommitmentsResponse,
    GetValidatorsResponse,
    GetWeightsStatusResponse,
    PylonResponse,
    SetCommitmentResponse,
    SetRevealedCommitmentResponse,
    SetWeightsResponse,
)

PylonResponseT = typing.TypeVar("PylonResponseT", bound=PylonResponse, covariant=True)


class PylonRequest(BaseModel, typing.Generic[PylonResponseT]):
    """
    Base class for all Pylon requests.

    Pylon requests are objects supplied to the Pylon client to make a request. Each class represents an action
    (e.g., setting weights) and defines arguments needed to perform the action.
    Every Pylon request class has its respective response class that will be returned by
    the pylon client after performing a request.
    """

    response_cls: typing.ClassVar[type[PylonResponseT]]  # type: ignore[reportGeneralTypeIssues]

    api_version: ApiVersion = Field(default=ApiVersion.UNSTABLE, exclude=True)

    @property
    def request_type(self) -> str:
        name = type(self).__name__.removesuffix("Request")
        return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name).lower()


# Request class to fetch identities mapping


class GetIdentitiesRequest(PylonRequest[GetIdentitiesResponse]):
    response_cls = GetIdentitiesResponse


# Request classes for endpoints that require authentication either by open access or identity


class AuthenticatedPylonRequest(PylonRequest[PylonResponseT], typing.Generic[PylonResponseT]):
    """
    Request that requires authentication, either by open access or identity.

    The ``identity_name`` field determines the authentication mode used by the
    request translator (e.g. ``HttpTranslator``):

    - **Open access** (``identity_name is None``): the translator uses
      ``open_access_token`` from the client config as a Bearer token and builds
      a URL without the ``/identity/`` segment
      (e.g. ``/api/v1/subnet/{netuid}/...``).
    - **Identity access** (``identity_name`` is set): the translator uses
      ``identity_token`` from the client config as a Bearer token and embeds
      the identity name in the URL path
      (e.g. ``/api/v1/identity/{identity_name}/subnet/{netuid}/...``).
    """

    netuid: NetUid | None = None
    identity_name: IdentityName | None = None


class GetNeuronsRequest(AuthenticatedPylonRequest[GetNeuronsResponse]):
    """
    Class used to fetch the neurons by the Pylon client.
    """

    response_cls = GetNeuronsResponse

    block_number: BlockNumber
    mechanism_id: MechanismId = MechanismId(0)


class GetLatestNeuronsRequest(AuthenticatedPylonRequest[GetNeuronsResponse]):
    """
    Class used to fetch the latest neurons by the Pylon client.
    """

    response_cls = GetNeuronsResponse

    mechanism_id: MechanismId = MechanismId(0)


class GetRecentNeuronsRequest(AuthenticatedPylonRequest[GetNeuronsResponse]):
    """
    Class used to fetch the cached neurons by the Pylon client.
    """

    response_cls = GetNeuronsResponse


class GetLatestPriceRequest(AuthenticatedPylonRequest[GetPriceResponse]):
    """
    Class used to fetch the alpha price for a single subnet at the latest block.
    """

    response_cls = GetPriceResponse


class GetPriceRequest(AuthenticatedPylonRequest[GetPriceResponse]):
    """
    Class used to fetch the alpha price for a single subnet at a specific block.
    """

    response_cls = GetPriceResponse

    block_number: BlockNumber


class GetLatestEpochRequest(AuthenticatedPylonRequest[GetEpochResponse]):
    """
    Class used to fetch the epoch state (tempo and last epoch block) of a single subnet at the latest block.
    """

    response_cls = GetEpochResponse


class GetEpochRequest(AuthenticatedPylonRequest[GetEpochResponse]):
    """
    Class used to fetch the epoch state (tempo and last epoch block) of a single subnet at a specific block.
    """

    response_cls = GetEpochResponse

    block_number: BlockNumber


class GetValidatorsRequest(AuthenticatedPylonRequest[GetValidatorsResponse]):
    """
    Class used to fetch the validators by the Pylon client.
    """

    response_cls = GetValidatorsResponse

    block_number: BlockNumber


class GetLatestValidatorsRequest(AuthenticatedPylonRequest[GetValidatorsResponse]):
    """
    Class used to fetch the latest validators by the Pylon client.
    """

    response_cls = GetValidatorsResponse


class GetCommitmentRequest(AuthenticatedPylonRequest[GetCommitmentResponse]):
    """
    Class used to fetch a commitment for a specific hotkey by the Pylon client.
    """

    response_cls = GetCommitmentResponse

    hotkey: Hotkey


class GetRevealedCommitmentsRequest(AuthenticatedPylonRequest[GetRevealedCommitmentsResponse]):
    """
    Class used to fetch revealed commitments for a specific hotkey by the Pylon client.
    """

    response_cls = GetRevealedCommitmentsResponse
    hotkey: Hotkey


class GetCommitmentsRequest(AuthenticatedPylonRequest[GetCommitmentsResponse]):
    """
    Class used to fetch all commitments for the subnet by the Pylon client.
    """

    response_cls = GetCommitmentsResponse


class GetAllRevealedCommitmentsRequest(AuthenticatedPylonRequest[GetAllRevealedCommitmentsResponse]):
    """
    Class used to fetch all revealed commitments for the subnet by the Pylon client.
    """

    response_cls = GetAllRevealedCommitmentsResponse


class GetLatestBlockInfoRequest(AuthenticatedPylonRequest[GetLatestBlockInfoResponse]):
    """
    Class used to fetch latest block info by the Pylon client.

    This request does not require subnet context as blocks are blockchain-level data.
    """

    response_cls = GetLatestBlockInfoResponse


class GetLatestPricesRequest(AuthenticatedPylonRequest[GetPricesResponse]):
    """
    Class used to fetch alpha prices for all subnets at the latest block.

    This request does not require subnet context as it is blockchain-level data.
    """

    response_cls = GetPricesResponse


class GetPricesRequest(AuthenticatedPylonRequest[GetPricesResponse]):
    """
    Class used to fetch alpha prices for all subnets at a specific block.

    This request does not require subnet context as it is blockchain-level data.
    """

    response_cls = GetPricesResponse

    block_number: BlockNumber


class GetExtrinsicRequest(AuthenticatedPylonRequest[GetExtrinsicResponse]):
    """
    Class used to fetch an extrinsic from a specific block by the Pylon client.

    This request does not require subnet context as extrinsics are block-level data.
    """

    response_cls = GetExtrinsicResponse

    block_number: BlockNumber
    extrinsic_index: ExtrinsicIndex


class GetDrandLastStoredRoundRequest(AuthenticatedPylonRequest[GetDrandLastStoredRoundResponse]):
    """
    Class used to fetch the last stored round for drand by the Pylon client.

    This request does not require subnet context as it is block-level data.
    """

    response_cls = GetDrandLastStoredRoundResponse


# Request classes that require identity authentication.


class IdentityPylonRequest(AuthenticatedPylonRequest[PylonResponseT], typing.Generic[PylonResponseT]):
    """
    Request that requires authentication via identity.
    """

    identity_name: IdentityName  # type: ignore[assignment]


class SetWeightsRequest(SetWeightsBody, IdentityPylonRequest[SetWeightsResponse]):
    """
    Class used to perform setting weights by the Pylon client.
    """

    mechanism_id: MechanismId

    response_cls = SetWeightsResponse


class GetWeightsStatusRequest(IdentityPylonRequest[GetWeightsStatusResponse]):
    """
    Class used to fetch the weight status for the identity by the Pylon client.
    """

    mechanism_id: MechanismId
    block_number: BlockNumber

    response_cls = GetWeightsStatusResponse


class SetCommitmentRequest(SetCommitmentBody, IdentityPylonRequest[SetCommitmentResponse]):
    """
    Class used to set a commitment (model metadata) on chain by the Pylon client.
    """

    response_cls = SetCommitmentResponse


class SetRevealedCommitmentRequest(SetRevealedCommitmentBody, IdentityPylonRequest[SetRevealedCommitmentResponse]):
    """
    Class used to set a revealed commitment (model metadata) on chain by the Pylon client.
    """

    response_cls = SetRevealedCommitmentResponse


class GetOwnCommitmentRequest(IdentityPylonRequest[GetCommitmentResponse]):
    """
    Class used to fetch the commitment for the identity's wallet by the Pylon client.
    """

    response_cls = GetCommitmentResponse


class GetOwnRevealedCommitmentsRequest(IdentityPylonRequest[GetRevealedCommitmentsResponse]):
    """
    Class used to fetch revealed commitments for the identity's wallet by the Pylon client.
    """

    response_cls = GetRevealedCommitmentsResponse


class GetCertificateRequest(AuthenticatedPylonRequest[GetCertificateResponse]):
    """
    Class used to fetch the certificate for a specific hotkey by the Pylon client.
    """

    response_cls = GetCertificateResponse

    hotkey: Hotkey


class GenerateCertificateKeypairRequest(PylonRequest):
    algorithm: CertificateAlgorithm = CertificateAlgorithm.ED25519

    @field_validator("algorithm", mode="before")
    @classmethod
    def validate_algorithm(cls, v):
        if v != CertificateAlgorithm.ED25519:
            raise ValueError("Currently, only algorithm equals 1 is supported which is EdDSA using Ed25519 curve")
        return v


class GetLatestEvmAssociationsRequest(AuthenticatedPylonRequest[GetLatestEvmAssociationsResponse]):
    """
    Class used to fetch the latest EVM associations for the subnet by the Pylon client.
    """

    response_cls = GetLatestEvmAssociationsResponse


class GetEvmLogsRequest(EvmLogsBody, AuthenticatedPylonRequest[GetEvmLogsResponse]):
    """
    Class used to fetch decoded EVM contract logs by the Pylon client.
    """

    response_cls = GetEvmLogsResponse

    contract_address: evm_types.Address
    from_block: evm_types.BlockNumber
    to_block: evm_types.BlockNumber
