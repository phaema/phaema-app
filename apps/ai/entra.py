# SPDX-License-Identifier: AGPL-3.0-or-later
"""Microsoft Entra ID access tokens for the AI assistant, so Microsoft 365 Copilot can act as the person using it.

The council exposes a scope (PHAEMA_AI_ENTRA_SCOPE, "ai.read") on an app registration in its own tenant, and the
Copilot Studio agent signs each person in with Entra ID for that scope. PHAEMA then accepts the token only if:

- single sign-on is set up and switched on (the token must come from the same tenant: PHAEMA_SSO_ISSUER);
- the signature checks out against the tenant's published keys, and it has not expired;
- it is for one of PHAEMA_AI_ENTRA_AUDIENCES (the app registration's Application ID);
- it is a person's token (delegated, with the scope), never an app's own token;
- the person has signed in to PHAEMA with the council's own sign-in at least once, which links their Entra ID
  object ID (oid) to their PHAEMA account. Tokens are never matched by email address or name.

The token is not kept. The person is checked again on every request, like any other sign-in to the assistant.
"""
import logging
import time

from django.conf import settings

log = logging.getLogger(__name__)

_keys = {}  # jwks address -> (PyJWKClient, made at)
KEY_CLIENT_SECONDS = 3600


class EntraRefused(Exception):
    """The token cannot be used. The message is safe to send back."""


def accepted():
    """Whether Entra ID tokens are accepted at all."""
    from apps.connectors import sso

    return bool(settings.PHAEMA_AI_ENTRA_AUDIENCES) and sso.enabled()


def issuer():
    return settings.PHAEMA_SSO_ISSUER.rstrip("/")


def looks_like_jwt(value):
    return isinstance(value, str) and value.count(".") == 2 and value.startswith("ey")


def _key_client(jwks_uri):
    import jwt

    found = _keys.get(jwks_uri)
    if found is None or time.time() - found[1] > KEY_CLIENT_SECONDS:
        found = (jwt.PyJWKClient(jwks_uri, cache_keys=True, timeout=10), time.time())
        _keys[jwks_uri] = found
    return found[0]


def _signing_key(token):
    from apps.connectors import sso

    return _key_client(sso.discovery()["jwks_uri"]).get_signing_key_from_jwt(token).key


def read(token):
    """Check the token and return its claims."""
    import jwt

    from apps.connectors import sso

    if not accepted():
        raise EntraRefused("This PHAEMA does not accept Microsoft Entra ID tokens for the AI assistant.")
    try:
        found = sso.discovery()
        claims = jwt.decode(
            token, _signing_key(token), algorithms=["RS256"], audience=list(settings.PHAEMA_AI_ENTRA_AUDIENCES),
            issuer=found["issuer"], leeway=60, options={"require": ["exp", "iat", "iss", "aud", "oid"]})
    except sso.SsoError as err:
        raise EntraRefused(str(err)) from err
    except jwt.PyJWTError as err:
        log.warning("Entra ID token refused for the AI assistant: %s", err)
        raise EntraRefused("The Microsoft Entra ID token could not be checked (signature, issuer, audience or "
                           "expiry).") from err
    except Exception as err:  # the tenant's keys could not be fetched
        log.warning("Entra ID keys not available for the AI assistant: %s", err)
        raise EntraRefused("Microsoft Entra ID could not be reached to check the token. Try again shortly.") from err
    scopes = str(claims.get("scp") or "").split()
    if not scopes:
        raise EntraRefused("App-only tokens are not accepted: the AI assistant acts for a person.")
    if settings.PHAEMA_AI_ENTRA_SCOPE not in scopes:
        raise EntraRefused(f"The token does not include the {settings.PHAEMA_AI_ENTRA_SCOPE} scope.")
    return claims


def user_for(token):
    """The PHAEMA account the token is for."""
    from apps.connectors.models import SsoIdentity

    claims = read(token)
    links = list(SsoIdentity.objects.select_related("user")
                 .filter(issuer=str(claims["iss"]), object_id=str(claims["oid"]))[:2])
    if len(links) != 1:
        raise EntraRefused("No PHAEMA account is linked to this Microsoft account yet. Sign in to PHAEMA once with "
                           "your council account, then try again.")
    return links[0].user
