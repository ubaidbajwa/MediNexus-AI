"""Privacy-conscious client identification for request rate limiting."""

import hmac
import secrets
from ipaddress import IPv6Address, ip_address

from starlette.types import Scope


class ClientIdentityResolver:
    """Derive bounded pseudonymous client identifiers."""

    def __init__(self) -> None:
        self._secret = secrets.token_bytes(32)

    def resolve(self, scope: Scope) -> str:
        """Resolve identity from the server-supplied client address."""

        client = scope.get("client")
        normalized = "unknown-client"

        if client and isinstance(client[0], str):
            try:
                address = ip_address(client[0])

                if isinstance(address, IPv6Address):
                    mapped_address = address.ipv4_mapped

                    if mapped_address is not None:
                        address = mapped_address

                normalized = address.packed.hex()

            except ValueError:
                pass

        return hmac.digest(
            self._secret,
            normalized.encode("ascii"),
            "sha256",
        ).hex()
