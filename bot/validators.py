import re

def validate_symbol(symbol: str) -> str:
    """
    Validates Binance USDT-M/BUSD-M symbol (e.g., BTCUSDT, ETHUSDT).
    Must be alphanumeric, uppercase, and at least 3 characters.
    """
    if not symbol:
        raise ValueError("Symbol cannot be empty.")
    
    cleaned = symbol.strip().upper()
    # Binance Futures symbols are typically alphanumeric, e.g. BTCUSDT, 1000SHIBUSDT
    if not re.match(r'^[A-Z0-9]{3,20}$', cleaned):
        raise ValueError(f"Invalid symbol format: '{symbol}'. Must be alphanumeric, e.g., BTCUSDT.")
    
    return cleaned

def validate_side(side: str) -> str:
    """
    Validates side. Must be BUY or SELL.
    """
    if not side:
        raise ValueError("Side cannot be empty.")
    
    cleaned = side.strip().upper()
    if cleaned not in ('BUY', 'SELL'):
        raise ValueError(f"Invalid side: '{side}'. Must be BUY or SELL.")
    
    return cleaned

def validate_order_type(order_type: str) -> str:
    """
    Validates order type. Must be MARKET, LIMIT, or STOP_LIMIT.
    """
    if not order_type:
        raise ValueError("Order type cannot be empty.")
    
    cleaned = order_type.strip().upper()
    if cleaned not in ('MARKET', 'LIMIT', 'STOP_LIMIT'):
        raise ValueError(f"Invalid order type: '{order_type}'. Must be MARKET, LIMIT, or STOP_LIMIT.")
    
    return cleaned

def validate_quantity(quantity: str) -> float:
    """
    Validates quantity. Must be a positive float.
    """
    if not quantity:
        raise ValueError("Quantity is required.")
    
    try:
        val = float(quantity)
    except ValueError:
        raise ValueError(f"Quantity must be a valid number, got '{quantity}'.")
    
    if val <= 0:
        raise ValueError("Quantity must be greater than zero.")
    
    return val

def validate_price(price: str, order_type: str) -> float | None:
    """
    Validates price. Required for LIMIT and STOP_LIMIT. Must be a positive float.
    """
    if order_type in ('LIMIT', 'STOP_LIMIT'):
        if not price:
            raise ValueError(f"Price is required for {order_type} orders.")
        try:
            val = float(price)
        except ValueError:
            raise ValueError(f"Price must be a valid number, got '{price}'.")
        
        if val <= 0:
            raise ValueError("Price must be greater than zero.")
        return val
    
    if price and price.strip():
        # MARKET order should not have price, warning or ignore is fine
        pass
    
    return None

def validate_stop_price(stop_price: str, order_type: str) -> float | None:
    """
    Validates stopPrice. Required for STOP_LIMIT. Must be a positive float.
    """
    if order_type == 'STOP_LIMIT':
        if not stop_price:
            raise ValueError("Stop price is required for STOP_LIMIT orders.")
        try:
            val = float(stop_price)
        except ValueError:
            raise ValueError(f"Stop price must be a valid number, got '{stop_price}'.")
        
        if val <= 0:
            raise ValueError("Stop price must be greater than zero.")
        return val
    
    return None

def validate_all_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str = None,
    stop_price: str = None
) -> dict:
    """
    Validates all parameters and returns clean validated values as a dict.
    Raises ValueError on validation failure.
    """
    valid_symbol = validate_symbol(symbol)
    valid_side = validate_side(side)
    valid_type = validate_order_type(order_type)
    valid_qty = validate_quantity(quantity)
    valid_price = validate_price(price, valid_type)
    valid_stop_price = validate_stop_price(stop_price, valid_type)
    
    return {
        'symbol': valid_symbol,
        'side': valid_side,
        'type': valid_type,
        'quantity': valid_qty,
        'price': valid_price,
        'stopPrice': valid_stop_price
    }
