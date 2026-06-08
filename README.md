# Binance Futures Testnet Trading Bot

A robust, structured, and modular Python trading bot designed to place orders (`MARKET`, `LIMIT`, and `STOP_LIMIT`) on the **Binance Futures Testnet (USDT-M)**. It features a modern CLI with both standard arguments and an interactive setup wizard (Enhanced CLI UX), full validation, and detailed logging.

---

## Features

- **Order Types Supported:**
  - `MARKET` (BUY/SELL)
  - `LIMIT` (BUY/SELL with `price` and `GTC` time-in-force)
  - `STOP_LIMIT` (BUY/SELL with `price`, trigger `stopPrice`, and `GTC` time-in-force)
- **Enhanced CLI UX:**
  - Launching without arguments starts an interactive wizard guiding you step-by-step.
  - Formatted tables displaying live asset balances and detailed order response parameters.
  - Automatic credential wizard that can save your API keys to a `.env` file safely.
- **Robust Validation & Error Handling:**
  - Prevents malformed inputs (invalid symbols, negative values, missing conditional parameters) from making network requests.
  - Captures and details API issues (insufficient margin, filter errors) and network failures.
- **Structured Logging:**
  - Writes API requests, request signing, raw responses, and exception traces to `trading_bot.log`.
  - Suppresses noisy HTTP library logs to keep CLI execution clean.

---

## Project Structure

```text
trading_bot/
  bot/
    __init__.py
    client.py          # Binance REST client with HMAC-SHA256 request signing
    orders.py          # Order payloads mapping & execution handlers
    validators.py      # Input constraint validation logic
    logging_config.py  # Logger configurations for trading_bot.log
  cli.py               # Main CLI Entrypoint (CLI Arguments & Interactive Wizard)
  requirements.txt     # Python packages needed
  README.md            # Documentation and Guide
  trading_bot.log      # Output log containing API activity
```

---

## Setup Instructions

### 1. Prerequisites
- **Python 3.8+** installed.
- Binance Futures Testnet account. If you do not have one:
  1. Register at [Binance Futures Testnet](https://testnet.binancefuture.com/).
  2. Generate your **API Key** and **API Secret** from the API Key tab.

### 2. Install Dependencies
Clone/unzip this repository, navigate to the folder, and install requirements:
```bash
pip install -r requirements.txt
```

### 3. API Keys Configuration
Create a `.env` file in the root directory:
```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```
*Tip: If no `.env` is found, the interactive CLI mode will prompt you for keys and offer to write this file automatically.*

---

## How to Run Examples

### 1. Interactive Wizard Mode (Recommended)
Simply execute `cli.py` without arguments:
```bash
python cli.py
```
This starts the step-by-step interactive CLI menu.

### 2. Command Line Arguments Mode
Run with arguments for automated scripts or direct placing:

#### Test Connectivity & Fetch Balances
```bash
python cli.py --test-connection
```

#### Place a MARKET Buy Order
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

#### Place a LIMIT Sell Order
```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 98000
```

#### Place a STOP_LIMIT Buy Order
```bash
python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.001 --price 95000 --stop-price 94500
```

---

## Technical Assumptions

1. **Testnet URL:** All requests target the USDT-Margined Futures testnet endpoint: `https://testnet.binancefuture.com`.
2. **Order Constraints:** User must specify quantities and prices that comply with Binance symbol filters (e.g. step sizes, tick sizes, minimum notional values).
3. **Time-in-Force (TIF):** For `LIMIT` and `STOP_LIMIT` (Binance `STOP`) orders, `GTC` (Good Till Cancel) is hardcoded as it is the standard execution constraint.
4. **Signature Epoch:** Local system time must be synchronized with the Binance server time. If synchronization errors occur, adjust your system time or use NTP synchronization.
