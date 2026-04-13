"""
Plaid API client — fetches and normalises bank transactions.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import plaid
from plaid.api import plaid_api
from plaid.model.transactions_get_request import TransactionsGetRequest
from plaid.model.transactions_get_request_options import TransactionsGetRequestOptions

from shared.config import get_settings
from shared.models import Transaction

logger = logging.getLogger(__name__)

_PLAID_ENV_MAP = {
    "sandbox": plaid.Environment.Sandbox,
    "development": plaid.Environment.Development,
    "production": plaid.Environment.Production,
}


def _get_plaid_client() -> plaid_api.PlaidApi:
    settings = get_settings()
    configuration = plaid.Configuration(
        host=_PLAID_ENV_MAP.get(settings.plaid_env, plaid.Environment.Sandbox),
        api_key={
            "clientId": settings.plaid_client_id,
            "secret": settings.plaid_secret,
        },
    )
    api_client = plaid.ApiClient(configuration)
    return plaid_api.PlaidApi(api_client)


def fetch_transactions(
    access_token: str,
    user_id: str,
    days_back: int = 90,
) -> list[Transaction]:
    """
    Fetch up to `days_back` days of transactions for a user.
    Returns normalised Transaction objects.
    """
    client = _get_plaid_client()
    end_date = datetime.now(timezone.utc).date()
    start_date = (datetime.now(timezone.utc) - timedelta(days=days_back)).date()

    options = TransactionsGetRequestOptions(count=500, offset=0)
    request = TransactionsGetRequest(
        access_token=access_token,
        start_date=start_date,
        end_date=end_date,
        options=options,
    )

    transactions: list[Transaction] = []
    try:
        response = client.transactions_get(request)
        for txn in response["transactions"]:
            transactions.append(
                Transaction(
                    id=str(uuid4()),
                    user_id=user_id,
                    merchant_raw=txn.get("merchant_name") or txn.get("name", ""),
                    amount=Decimal(str(txn["amount"])),
                    currency=txn.get("iso_currency_code", "USD"),
                    date=datetime.combine(txn["date"], datetime.min.time(), tzinfo=timezone.utc),
                    account_id=txn["account_id"],
                    plaid_transaction_id=txn["transaction_id"],
                    metadata={
                        "category": txn.get("category", []),
                        "payment_channel": txn.get("payment_channel"),
                        "pending": txn.get("pending", False),
                    },
                )
            )
    except plaid.ApiException as exc:
        logger.exception("Plaid API error for user %s: %s", user_id, exc)
        raise

    logger.info("Fetched %d transactions for user %s", len(transactions), user_id)
    return transactions


def create_link_token(user_id: str) -> str:
    """Generate a Plaid Link token for frontend OAuth flow."""
    from plaid.model.link_token_create_request import LinkTokenCreateRequest
    from plaid.model.link_token_create_request_user import LinkTokenCreateRequestUser
    from plaid.model.products import Products
    from plaid.model.country_code import CountryCode

    client = _get_plaid_client()
    request = LinkTokenCreateRequest(
        products=[Products("transactions")],
        client_name="BillBuster",
        country_codes=[CountryCode("US")],
        language="en",
        user=LinkTokenCreateRequestUser(client_user_id=user_id),
    )
    response = client.link_token_create(request)
    return response["link_token"]


def exchange_public_token(public_token: str) -> str:
    """Exchange a Plaid public token for a permanent access token."""
    from plaid.model.item_public_token_exchange_request import (
        ItemPublicTokenExchangeRequest,
    )

    client = _get_plaid_client()
    request = ItemPublicTokenExchangeRequest(public_token=public_token)
    response = client.item_public_token_exchange(request)
    return response["access_token"]
