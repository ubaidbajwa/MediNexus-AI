"""Client identity security regression tests.

Security control:
    MED-SEC-015: Client identity pseudonymization.
"""

import re

import pytest
from starlette.types import Scope

from medinexus.core.client_identity import ClientIdentityResolver


@pytest.fixture
def resolver() -> ClientIdentityResolver:
    """Create an independent resolver for each test."""

    return ClientIdentityResolver()


def make_scope(
    client: tuple[str, int] | None,
    headers: list[tuple[bytes, bytes]] | None = None,
) -> Scope:
    """Create a synthetic HTTP identity test scope."""

    return {
        "type": "http",
        "client": client,
        "headers": headers or [],
    }


def test_identifier_is_pseudonymous(resolver: ClientIdentityResolver) -> None:
    """MED-SEC-015: Return a bounded hexadecimal identifier."""

    key = resolver.resolve(make_scope(("192.0.2.10", 12345)))

    assert re.fullmatch(r"[0-9a-f]{64}", key)
    assert "192.0.2.10" not in key


def test_source_port_does_not_change_identity(resolver: ClientIdentityResolver) -> None:
    """MED-SEC-015: Prevent quota changes through source ports."""

    first = resolver.resolve(make_scope(("192.0.2.10", 12345)))

    second = resolver.resolve(make_scope(("192.0.2.10", 54321)))

    assert first == second


def test_distinct_addresses_have_distinct_keys(
    resolver: ClientIdentityResolver,
) -> None:
    """MED-SEC-015: Maintain independent IP-based identities."""

    first = resolver.resolve(make_scope(("192.0.2.10", 12345)))

    second = resolver.resolve(make_scope(("192.0.2.20", 12345)))

    assert first != second


@pytest.mark.parametrize(
    ("first_address", "second_address"),
    [
        ("192.0.2.10", "::ffff:192.0.2.10"),
        (
            "2001:db8::1",
            "2001:0db8:0:0:0:0:0:1",
        ),
    ],
    ids=[
        "ipv4-mapped-ipv6",
        "equivalent-ipv6-representation",
    ],
)
def test_equivalent_ip_addresses_normalized(
    resolver: ClientIdentityResolver,
    first_address: str,
    second_address: str,
) -> None:
    """MED-SEC-015: Normalize equivalent IP representations."""

    first = resolver.resolve(make_scope((first_address, 12345)))

    second = resolver.resolve(make_scope((second_address, 12345)))

    assert first == second


def test_untrusted_identity_headers_ignored(resolver: ClientIdentityResolver) -> None:
    """MED-SEC-015: Ignore client-controlled identity headers."""

    original = resolver.resolve(make_scope(("192.0.2.10", 12345)))

    spoofed = resolver.resolve(
        make_scope(
            ("192.0.2.10", 12345),
            headers=[
                (b"x-forwarded-for", b"198.51.100.10"),
                (b"x-real-ip", b"198.51.100.20"),
                (b"cf-connecting-ip", b"198.51.100.30"),
                (b"forwarded", b"for=198.51.100.40"),
                (b"x-client-id", b"synthetic-client"),
            ],
        )
    )

    assert original == spoofed


@pytest.mark.parametrize(
    "invalid_client",
    [
        None,
        ("invalid-address", 12345),
    ],
    ids=[
        "missing-client-address",
        "malformed-client-address",
    ],
)
def test_unknown_clients_share_identity(
    resolver: ClientIdentityResolver,
    invalid_client: tuple[str, int] | None,
) -> None:
    """MED-SEC-015: Bound unknown clients to a shared identity."""

    expected = resolver.resolve(make_scope(None))

    actual = resolver.resolve(make_scope(invalid_client))

    assert expected == actual


def test_independent_resolver_secrets() -> None:
    """MED-SEC-015: Prevent stable cross-instance identifiers."""

    first_resolver = ClientIdentityResolver()
    second_resolver = ClientIdentityResolver()

    scope = make_scope(("192.0.2.10", 12345))

    assert first_resolver.resolve(scope) != second_resolver.resolve(scope)
