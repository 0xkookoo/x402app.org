import os
from typing import Any, Dict

from dotenv import load_dotenv
from fastapi import FastAPI
from x402.fastapi.middleware import require_payment
from x402.types import EIP712Domain, TokenAmount, TokenAsset
from cdp.auth import generate_jwt, JwtOptions

# Configure logging
import logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Load environment variables
load_dotenv()

# Get configuration from environment
ADDRESS = os.getenv("ADDRESS")
CDP_API_KEY_ID = os.getenv("CDP_API_KEY_ID")
CDP_API_KEY_SECRET = os.getenv("CDP_API_KEY_SECRET")

print(f"🔍 Loading environment variables:")
print(f"   ADDRESS: {ADDRESS}")
print(f"   CDP_API_KEY_ID: {CDP_API_KEY_ID[:20] if CDP_API_KEY_ID else 'NOT SET'}...")
print(f"   CDP_API_KEY_SECRET: {'SET' if CDP_API_KEY_SECRET else 'NOT SET'} ({len(CDP_API_KEY_SECRET) if CDP_API_KEY_SECRET else 0} chars)")

if not ADDRESS:
    raise ValueError("Missing required environment variable: ADDRESS")

app = FastAPI()


# Coinbase Facilitator configuration
def create_cdp_auth_headers():
    """Create CDP authentication headers for Coinbase facilitator using official CDP SDK"""
    if not CDP_API_KEY_ID or not CDP_API_KEY_SECRET:
        # Fall back to default facilitator if no CDP credentials
        return None
    
    async def async_create_headers():
        request_host = "api.cdp.coinbase.com"
        
        # Use official CDP SDK to create JWT tokens
        verify_options = JwtOptions(
            api_key_id=CDP_API_KEY_ID,
            api_key_secret=CDP_API_KEY_SECRET,
            request_method="POST",
            request_host=request_host,
            request_path="/platform/v2/x402/verify",
        )
        verify_jwt = generate_jwt(verify_options)
        
        settle_options = JwtOptions(
            api_key_id=CDP_API_KEY_ID,
            api_key_secret=CDP_API_KEY_SECRET,
            request_method="POST",
            request_host=request_host,
            request_path="/platform/v2/x402/settle",
        )
        settle_jwt = generate_jwt(settle_options)
        
        # Add Correlation-Context header as required by CDP API
        correlation_context = "sdk_version=1.33.1,sdk_language=python,source=x402,source_version=0.6.6"
        
        return {
            "verify": {
                "Authorization": f"Bearer {verify_jwt}",
                "Correlation-Context": correlation_context,
            },
            "settle": {
                "Authorization": f"Bearer {settle_jwt}",
                "Correlation-Context": correlation_context,
            },
        }
    
    return async_create_headers


# Determine facilitator config
facilitator_config = None
if CDP_API_KEY_ID and CDP_API_KEY_SECRET:
    facilitator_config = {
        "url": "https://api.cdp.coinbase.com/platform/v2/x402",
        "create_headers": create_cdp_auth_headers(),
    }
    print("✅ Using Coinbase CDP Facilitator")
else:
    print("⚠️  Using default facilitator (x402.org) - may have issues with mainnet")
    print("   To use Coinbase facilitator, set CDP_API_KEY_ID and CDP_API_KEY_SECRET")


# Apply payment middleware to root route (for x402scan discovery)
app.middleware("http")(
    require_payment(
        path="/",
        price="$0.001",
        pay_to_address=ADDRESS,
        network="base",  # Base mainnet
        facilitator_config=facilitator_config,
        description="x402 API Directory - List all available paid endpoints",
        mime_type="application/json",
    )
)

# Apply payment middleware to specific routes
app.middleware("http")(
    require_payment(
        path="/weather",
        price="$0.001",
        pay_to_address=ADDRESS,
        network="base",  # Base mainnet
        facilitator_config=facilitator_config,
        description="Get current weather information including temperature and conditions",
        mime_type="application/json",
    )
)

# Apply payment middleware to mint route
app.middleware("http")(
    require_payment(
        path="/mint",
        price="$0.001",
        pay_to_address=ADDRESS,
        network="base",  # Base mainnet
        facilitator_config=facilitator_config,
        description="Second coin launched on x402, the internet-native payment protocol. No utility, no financial advice, just some early adopter $pong vibes 🏝️",
        mime_type="application/json",
    )
)

# Apply payment middleware to premium routes
app.middleware("http")(
    require_payment(
        path="/premium/*",
        price=TokenAmount(
            amount="10000",
            asset=TokenAsset(
                address="0x036CbD53842c5426634e7929541eC2318f3dCF7e",
                decimals=6,
                eip712=EIP712Domain(name="USDC", version="2"),
            ),
        ),
        pay_to_address=ADDRESS,
        network="base-sepolia",
    )
)


@app.api_route("/", methods=["GET", "POST"])
async def get_directory() -> Dict[str, Any]:
    return {
        "name": "x402 API Directory",
        "description": "Available paid endpoints on this server",
        "endpoints": [
            {
                "path": "/weather",
                "description": "Get current weather information including temperature and conditions",
                "price": "$0.001 USDC"
            },
            {
                "path": "/mint",
                "description": "Second coin launched on x402, the internet-native payment protocol. No utility, no financial advice, just some early adopter $pong vibes 🏝️",
                "price": "$0.001 USDC"
            }
        ],
        "network": "Base Mainnet",
        "protocol": "x402"
    }


@app.api_route("/weather", methods=["GET", "POST"])
async def get_weather() -> Dict[str, Any]:
    return {
        "report": {
            "weather": "sunny",
            "temperature": 70,
        }
    }


@app.api_route("/mint", methods=["GET", "POST"])
async def mint_pong() -> Dict[str, Any]:
    return {
        "message": "🏝️ $pong vibes unlocked! Welcome to the second coin on x402.",
        "token": "pong",
        "protocol": "x402",
        "utility": "none",
        "vibes": "early adopter",
        "advice": "not financial advice"
    }


@app.get("/premium/content")
async def get_premium_content() -> Dict[str, Any]:
    return {
        "content": "This is premium content",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=4021)
