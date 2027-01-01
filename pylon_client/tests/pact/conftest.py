from pathlib import Path

import pytest

from tests.pact.constants import HOTKEY_1, HOTKEY_2
from tests.pact.matchers import (
    certificate_response_matcher,
    commitment_response_matcher,
    commitments_response_matcher,
    epoch_response_matcher,
    evm_associations_response_matcher,
    evm_empty_logs_response_matcher,
    evm_logs_response_matcher,
    extrinsic_response_matcher,
    get_weights_status_response_matcher,
    latest_block_info_response_matcher,
    neurons_response_matcher,
    price_response_matcher,
    prices_response_matcher,
    revealed_commitments_response_matcher,
    set_commitment_response_matcher,
    set_revealed_commitment_response_matcher,
    set_weights_response_matcher,
    single_revealed_commitment_response_matcher,
    v1_commitments_response_matcher,
    validators_response_matcher,
)

PACTS_DIR = Path(__file__).parent / "pacts"


@pytest.fixture(scope="session")
def pacts_dir() -> Path:
    PACTS_DIR.mkdir(parents=True, exist_ok=True)
    return PACTS_DIR


@pytest.fixture
def get_neurons_response_matcher() -> dict:
    return neurons_response_matcher(HOTKEY_1, HOTKEY_2)


@pytest.fixture
def get_validators_response_matcher() -> dict:
    return validators_response_matcher(HOTKEY_1, HOTKEY_2)


@pytest.fixture
def get_commitment_response_matcher() -> dict:
    return commitment_response_matcher(HOTKEY_1)


@pytest.fixture
def get_commitments_response_matcher() -> dict:
    return commitments_response_matcher(HOTKEY_1, HOTKEY_2)


@pytest.fixture
def get_commitments_v1_response_matcher() -> dict:
    return v1_commitments_response_matcher(HOTKEY_1, HOTKEY_2)


@pytest.fixture
def get_extrinsic_response_matcher() -> dict:
    return extrinsic_response_matcher()


@pytest.fixture
def put_weights_response_matcher() -> dict:
    return set_weights_response_matcher()


@pytest.fixture
def post_commitment_response_matcher() -> dict:
    return set_commitment_response_matcher()


@pytest.fixture
def post_revealed_commitment_response_matcher() -> dict:
    return set_revealed_commitment_response_matcher()


@pytest.fixture
def get_revealed_commitments_response_matcher() -> dict:
    return revealed_commitments_response_matcher(HOTKEY_1, HOTKEY_2)


@pytest.fixture
def get_own_revealed_commitments_response_matcher() -> dict:
    return single_revealed_commitment_response_matcher(HOTKEY_1)


@pytest.fixture
def get_latest_block_info_response_matcher() -> dict:
    return latest_block_info_response_matcher()


@pytest.fixture
def get_certificate_response_matcher() -> dict:
    return certificate_response_matcher()


@pytest.fixture
def get_weights_status_response_fixture() -> dict:
    return get_weights_status_response_matcher()


@pytest.fixture
def get_prices_response_matcher() -> dict:
    return prices_response_matcher()


@pytest.fixture
def get_price_response_matcher() -> dict:
    return price_response_matcher()


@pytest.fixture
def get_epoch_response_matcher() -> dict:
    return epoch_response_matcher()


@pytest.fixture
def get_latest_evm_associations_response_matcher() -> dict:
    return evm_associations_response_matcher(HOTKEY_1, HOTKEY_2)


@pytest.fixture
def get_evm_logs_response_matcher() -> dict:
    return evm_logs_response_matcher()


@pytest.fixture
def get_evm_empty_logs_response_matcher() -> dict:
    return evm_empty_logs_response_matcher()
