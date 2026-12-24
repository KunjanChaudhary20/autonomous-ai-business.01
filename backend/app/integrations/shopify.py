"""Shopify OAuth integration for AABOP.

Tokens are encrypted before persistence. Configure SHOPIFY_API_KEY,
SHOPIFY_API_SECRET, SHOPIFY_REDIRECT_URI, DATABASE_URL and APP_SECRET_KEY.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from urllib.parse import urlencode

import asyncpg
import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import RedirectResponse, JSONResponse

from app.core.config import get_settings

router = APIRouter(prefix="/api/shopify", tags=["shopify"])
SHOPIFY_API_VERSION = os.getenv("SHOPIFY_API_VERSION", "2026-10")
SCOPES = "read_orders,read_products,read_inventory,read_locations,read_customers"
SHOP_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]*\.myshopify\.com$")


def _env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise HTTPException(status_code=503, detail=f"Server configuration missing: {name}")
    return value


def _fernet() -> Fernet:
    secret = get_settings().app_secret_key.encode()
    key = base64.urlsafe_b64encode(hashlib.sha256(secret + b":aabop-shopify-token-encryption").digest())
    return Fernet(key)


def _signed_state(shop: str) -> str:
    payload = json.dumps({"shop": shop, "iat": int(time.time()), "nonce": base64.urlsafe_b64encode(os.urandom(24)).decode()}, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(get_settings().app_secret_key.encode(), body.encode(), hashlib.sha256).hexdigest()
    return body + "." + signature


def _verify_state(state: str, expected_shop: str) -> bool:
    try:
        body, signature = state.split(".", 1)
        expected = hmac.new(get_settings().app_secret_key.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return False
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        age = int(time.time()) - int(payload["iat"])
        return payload["shop"] == expected_shop and 0 <= age <= 600
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return False


def _verify_shopify_hmac(params: dict[str, str], secret: str) -> bool:
    """Verify Shopify OAuth callback HMAC using every query parameter except hmac."""
    supplied = params.get("hmac", "")
    if not supplied or not secret:
        return False
    # Shopify's OAuth callback specification excludes only `hmac`.
    # Keep all other supplied parameters in the sorted canonical message.
    message = "&".join(
        f"{key}={value}"
        for key, value in sorted(params.items())
        if key != "hmac"
    )
    digest = hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, supplied)


async def _db():
    database_url = get_settings().database_url
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured. Add DATABASE_URL in Vercel.")
    return await asyncpg.connect(database_url)


@router.get("/install")
async def shopify_install(shop: str = Query(..., min_length=5, max_length=255)):
    shop = shop.lower().strip()
    if not SHOP_RE.fullmatch(shop):
        raise HTTPException(status_code=400, detail="Enter a valid shop domain, e.g. example.myshopify.com")
    client_id = _env("SHOPIFY_API_KEY")
    redirect_uri = _env("SHOPIFY_REDIRECT_URI")
    state = _signed_state(shop)
    query = urlencode({"client_id": client_id, "scope": SCOPES, "redirect_uri": redirect_uri, "state": state})
    return RedirectResponse(f"https://{shop}/admin/oauth/authorize?{query}", status_code=302)


@router.get("/callback")
async def shopify_callback(request: Request):
    params = dict(request.query_params)
    shop = params.get("shop", "").lower()
    if not SHOP_RE.fullmatch(shop):
        raise HTTPException(status_code=400, detail="Invalid Shopify shop domain")
    secret = _env("SHOPIFY_API_SECRET")
    if not _verify_shopify_hmac(params, secret):
        raise HTTPException(status_code=400, detail="Shopify callback HMAC validation failed")
    if not _verify_state(params.get("state", ""), shop):
        raise HTTPException(status_code=400, detail="OAuth state is invalid or expired")
    code = params.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Shopify authorization code is missing")

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"https://{shop}/admin/oauth/access_token",
            data={
                "client_id": _env("SHOPIFY_API_KEY"),
                "client_secret": secret,
                "code": code,
                "expiring": "1",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Shopify token exchange failed")
    token_data = response.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(status_code=502, detail="Shopify did not return an access token")

    db = await _db()
    try:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS shopify_connections (
                shop_domain TEXT PRIMARY KEY,
                encrypted_access_token TEXT NOT NULL,
                encrypted_refresh_token TEXT,
                access_token_expires_at TIMESTAMPTZ,
                refresh_token_expires_at TIMESTAMPTZ,
                granted_scopes TEXT NOT NULL DEFAULT '',
                connected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        encrypted_access = _fernet().encrypt(access_token.encode()).decode()
        refresh = token_data.get("refresh_token")
        encrypted_refresh = _fernet().encrypt(refresh.encode()).decode() if refresh else None
        await db.execute("""
            INSERT INTO shopify_connections
              (shop_domain, encrypted_access_token, encrypted_refresh_token,
               access_token_expires_at, refresh_token_expires_at, granted_scopes, updated_at)
            VALUES ($1, $2, $3, NOW() + ($4 * INTERVAL '1 second'),
                    CASE WHEN $5::double precision IS NULL THEN NULL
                         ELSE NOW() + ($5 * INTERVAL '1 second') END, $6, NOW())
            ON CONFLICT (shop_domain) DO UPDATE SET
              encrypted_access_token = EXCLUDED.encrypted_access_token,
              encrypted_refresh_token = EXCLUDED.encrypted_refresh_token,
              access_token_expires_at = EXCLUDED.access_token_expires_at,
              refresh_token_expires_at = EXCLUDED.refresh_token_expires_at,
              granted_scopes = EXCLUDED.granted_scopes,
              updated_at = NOW()
        """, shop, encrypted_access, encrypted_refresh, int(token_data.get("expires_in", 3600)),
             token_data.get("refresh_token_expires_in"), token_data.get("scope", ""))
    finally:
        await db.close()

    return JSONResponse({"status": "connected", "shop": shop, "scopes": token_data.get("scope", ""),
                         "message": "Shopify connected to AABOP. Tokens are encrypted at rest."})


@router.get("/status")
async def shopify_status(shop: str = Query(..., min_length=5, max_length=255)):
    shop = shop.lower().strip()
    if not SHOP_RE.fullmatch(shop):
        raise HTTPException(status_code=400, detail="Invalid Shopify shop domain")
    db = await _db()
    try:
        row = await db.fetchrow(
            "SELECT shop_domain, granted_scopes, connected_at, access_token_expires_at FROM shopify_connections WHERE shop_domain=$1",
            shop,
        )
    finally:
        await db.close()
    if not row:
        return {"connected": False, "shop": shop}
    return {"connected": True, "shop": row["shop_domain"], "scopes": row["granted_scopes"],
            "connected_at": row["connected_at"].isoformat(),
            "access_token_expires_at": row["access_token_expires_at"].isoformat()}


async def _shopify_graphql(shop: str, query: str) -> dict:
    """Call Shopify Admin GraphQL using the encrypted token saved for this shop."""
    db = await _db()
    try:
        row = await db.fetchrow(
            "SELECT encrypted_access_token FROM shopify_connections WHERE shop_domain=$1",
            shop,
        )
    finally:
        await db.close()
    if not row:
        raise HTTPException(status_code=404, detail="This Shopify store is not connected to AABOP.")
    try:
        access_token = _fernet().decrypt(row["encrypted_access_token"].encode()).decode()
    except (InvalidToken, ValueError):
        raise HTTPException(status_code=500, detail="Could not decrypt the stored Shopify token.")
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post(
            f"https://{shop}/admin/api/{SHOPIFY_API_VERSION}/graphql.json",
            json={"query": query},
            headers={"X-Shopify-Access-Token": access_token, "Content-Type": "application/json"},
        )
    if response.status_code == 401:
        raise HTTPException(status_code=502, detail="Shopify rejected the saved token. Reconnect the store.")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Shopify API returned HTTP {response.status_code}.")
    payload = response.json()
    if payload.get("errors"):
        # Return safe error messages only; never include credentials or request headers.
        messages = [item.get("message", "Shopify GraphQL error") for item in payload["errors"]]
        raise HTTPException(status_code=502, detail={"shopify_errors": messages})
    return payload.get("data", {})


@router.get("/data-check")
async def shopify_data_check(shop: str = Query(..., min_length=5, max_length=255)):
    """Read-only connectivity check for store, products, orders, locations, inventory and customers."""
    shop = shop.lower().strip()
    if not SHOP_RE.fullmatch(shop):
        raise HTTPException(status_code=400, detail="Invalid Shopify shop domain")

    query = """
    query AABOPReadOnlyDataCheck {
      shop { name myshopifyDomain }
      products(first: 5) {
        edges { node { id title status vendor totalInventory } }
      }
      orders(first: 5, sortKey: CREATED_AT, reverse: true) {
        edges { node { id name displayFinancialStatus createdAt
          totalPriceSet { shopMoney { amount currencyCode } } } }
      }
      locations(first: 10) {
        edges { node { id name isActive } }
      }
      inventoryItems(first: 5) {
        edges { node { id tracked inventoryLevels(first: 5) {
          edges { node { quantities(names: ["available"]) { name quantity }
            location { name } } }
        } } }
      }
      customers(first: 5) {
        edges { node { id displayName createdAt } }
      }
    }
    """
    data = await _shopify_graphql(shop, query)

    products = [edge["node"] for edge in data.get("products", {}).get("edges", [])]
    orders = [edge["node"] for edge in data.get("orders", {}).get("edges", [])]
    locations = [edge["node"] for edge in data.get("locations", {}).get("edges", [])]
    inventory_items = [edge["node"] for edge in data.get("inventoryItems", {}).get("edges", [])]
    customers = [edge["node"] for edge in data.get("customers", {}).get("edges", [])]

    return {
        "status": "success",
        "shop": data.get("shop"),
        "read_only": True,
        "resources": {
            "products": {"sample_count": len(products), "sample": products},
            "orders": {"sample_count": len(orders), "sample": orders},
            "locations": {"sample_count": len(locations), "sample": locations},
            "inventory_items": {"sample_count": len(inventory_items), "sample": inventory_items},
            "customers": {
                "sample_count": len(customers),
                "sample": customers,
                "note": "Customer fields depend on Shopify protected customer data access.",
            },
        },
        "note": "This endpoint only reads data. It does not change Shopify records.",
    }
