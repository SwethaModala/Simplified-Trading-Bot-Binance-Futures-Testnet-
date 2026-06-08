import time
from bot.client import BinanceClient
from bot.logging_config import logger

def format_value(val: float | None) -> str | None:
    """Formats float value as a clean string representation to avoid API parsing issues."""
    if val is None:
        return None
    # Formatting to 8 decimal places and stripping trailing zeros/dots
    # e.g., 0.00100000 -> 0.001, 100.00 -> 100
    formatted = f"{val:.8f}".rstrip('0')
    if formatted.endswith('.'):
        formatted = formatted[:-1]
    return formatted

def place_market_order(client: BinanceClient, symbol: str, side: str, quantity: float) -> dict:
    """Places a Market order (BUY/SELL) on Binance Futures Testnet."""
    params = {
        "symbol": symbol,
        "side": side,
        "type": "MARKET",
        "quantity": format_value(quantity),
        "newOrderRespType": "RESULT"
    }
    logger.info(f"Preparing MARKET order: {side} {quantity} {symbol}")
    return client._request("POST", "/fapi/v1/order", params=params, signed=True)

def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    time_in_force: str = "GTC"
) -> dict:
    """Places a Limit order (BUY/SELL) on Binance Futures Testnet."""
    params = {
        "symbol": symbol,
        "side": side,
        "type": "LIMIT",
        "quantity": format_value(quantity),
        "price": format_value(price),
        "timeInForce": time_in_force,
        "newOrderRespType": "RESULT"
    }
    logger.info(f"Preparing LIMIT order: {side} {quantity} {symbol} @ {price}")
    return client._request("POST", "/fapi/v1/order", params=params, signed=True)

def place_stop_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    stop_price: float,
    time_in_force: str = "GTC"
) -> dict:
    """
    Places a Stop-Limit order on Binance Futures Testnet.
    Uses the new Algo Order API endpoint (/fapi/v1/algoOrder) required by Binance.
    """
    params = {
        "algoType": "CONDITIONAL",
        "symbol": symbol,
        "side": side,
        "type": "STOP",
        "quantity": format_value(quantity),
        "price": format_value(price),
        "triggerPrice": format_value(stop_price),
        "timeInForce": time_in_force,
    }
    logger.info(f"Preparing STOP_LIMIT algo order: {side} {quantity} {symbol} Trigger: {stop_price} Limit: {price}")
    return client._request("POST", "/fapi/v1/algoOrder", params=params, signed=True)

def execute_order(client: BinanceClient, validated_params: dict) -> dict:
    """
    Dispatches order execution based on the order type in validated_params.
    For MARKET orders, we wait briefly and query the order details to ensure
    we get the actual executed qty and average price.
    """
    order_type = validated_params['type']
    symbol = validated_params['symbol']
    side = validated_params['side']
    quantity = validated_params['quantity']
    price = validated_params['price']
    stop_price = validated_params['stopPrice']

    if order_type == 'MARKET':
        res = place_market_order(client, symbol, side, quantity)
        order_id = res.get("orderId")
        if order_id:
            # Wait briefly for execution matching engine
            time.sleep(0.3)
            try:
                updated_res = client.get_order(symbol, order_id)
                return updated_res
            except Exception as e:
                logger.warning(f"Could not retrieve updated market order details: {e}")
        return res
    elif order_type == 'LIMIT':
        return place_limit_order(client, symbol, side, quantity, price)
    elif order_type == 'STOP_LIMIT':
        return place_stop_limit_order(client, symbol, side, quantity, price, stop_price)
    else:
        raise ValueError(f"Unsupported order type for execution: {order_type}")
