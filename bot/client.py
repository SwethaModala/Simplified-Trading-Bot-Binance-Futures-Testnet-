import hmac
import hashlib
import time
import requests
from urllib.parse import urlencode
from bot.logging_config import logger

class BinanceAPIError(Exception):
    """Exception raised for errors returned by the Binance API."""
    def __init__(self, status_code: int, error_code: int, message: str, response_body: str = None):
        super().__init__(f"Binance API Error {status_code} (Code: {error_code}): {message}")
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.response_body = response_body

class BinanceNetworkError(Exception):
    """Exception raised for network connectivity errors."""
    pass

class BinanceClient:
    """
    A direct REST client for the Binance Futures Testnet (USDT-M).
    Handles authentication, request signing, logging, and exception wrapper.
    """
    def __init__(self, api_key: str, api_secret: str, base_url: str = "https://testnet.binancefuture.com"):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip('/')
        
        # Initialize session for connection pooling
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "trading-bot/python"
        })
        if self.api_key:
            self.session.headers.update({"X-MBX-APIKEY": self.api_key})
            
        self.time_offset = 0
        self._sync_time()

    def _sync_time(self):
        """Fetches server time and calculates time offset against local clock to avoid timestamp drift issues."""
        try:
            url = f"{self.base_url}/fapi/v1/time"
            res = self.session.get(url, timeout=10)
            if res.ok:
                server_time = res.json().get("serverTime")
                local_time = int(time.time() * 1000)
                self.time_offset = server_time - local_time
                logger.info(f"Time synchronized with Binance server. Local offset: {self.time_offset}ms")
        except Exception as e:
            logger.warning(f"Failed to synchronize time offset with server: {e}")

    def _sign(self, query_string: str) -> str:
        """Generates HMAC-SHA256 signature for signed requests."""
        if not self.api_secret:
            raise ValueError("API Secret is required for signed requests.")
        return hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    def _request(self, method: str, path: str, params: dict = None, signed: bool = False) -> dict:
        """
        Sends requests to the Binance Futures API, signing them if needed,
        logging all details, and parsing JSON responses.
        """
        url = f"{self.base_url}{path}"
        req_params = params.copy() if params else {}
        
        if signed:
            # Inject current synchronized timestamp in milliseconds
            req_params['timestamp'] = int(time.time() * 1000) + self.time_offset
            # Generate query string for signature (Binance signature covers query parameters)
            query_string = urlencode(req_params)
            signature = self._sign(query_string)
            req_params['signature'] = signature
        
        # Log request details (avoid logging secret, but log URL/params)
        masked_params = {k: "******" if k in ("signature", "api_secret", "secret") else v for k, v in req_params.items()}
        logger.info(f"API Request: {method} {path} | Params: {masked_params}")
        
        try:
            if method.upper() == 'POST':
                # Binance Futures POST endpoints take params in the query string or URL encoded body.
                # Standard Binance python-binance connector sends them in query params or request body.
                # Let's send in data (url encoded body) or params.
                # Actually, sending as params (in URL) is extremely reliable on Binance.
                response = self.session.request(method, url, params=req_params, timeout=15)
            else:
                response = self.session.request(method, url, params=req_params, timeout=15)
            
            status_code = response.status_code
            response_text = response.text
            
            # Log raw response
            logger.info(f"API Response: {method} {path} | Status Code: {status_code} | Body: {response_text}")
            
            if not response.ok:
                # Try to parse Binance API error JSON
                try:
                    error_json = response.json()
                    error_code = error_json.get('code', -1)
                    error_msg = error_json.get('msg', 'Unknown Binance Error')
                except Exception:
                    error_code = -1
                    error_msg = response_text
                
                raise BinanceAPIError(
                    status_code=status_code,
                    error_code=error_code,
                    message=error_msg,
                    response_body=response_text
                )
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Network Error during request to {url}: {e}")
            raise BinanceNetworkError(f"Network error connecting to Binance API: {e}")

    def ping(self) -> dict:
        """Test connectivity to the Futures Testnet. Returns empty dict {} if successful."""
        return self._request("GET", "/fapi/v1/ping")

    def get_server_time(self) -> dict:
        """Get the current server time."""
        return self._request("GET", "/fapi/v1/time")

    def get_exchange_info(self) -> dict:
        """Get trading rules and symbol information."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_balances(self) -> list:
        """Get user account balances. Requires signed request."""
        return self._request("GET", "/fapi/v3/balance", signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Query order details. Requires signed request."""
        params = {
            "symbol": symbol,
            "orderId": order_id
        }
        return self._request("GET", "/fapi/v1/order", params=params, signed=True)
