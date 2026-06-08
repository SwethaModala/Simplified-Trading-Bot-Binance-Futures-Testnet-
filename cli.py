import os
import sys
import argparse
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import box

# Add current directory to path if needed (standard practice)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from bot.logging_config import setup_logging, logger
from bot.client import BinanceClient, BinanceAPIError, BinanceNetworkError
from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
    validate_all_params
)
from bot.orders import execute_order

console = Console()

def print_banner():
    banner = """
[bold magenta]=======================================================[/bold magenta]
[bold cyan]      Binance Futures Testnet Trading Bot CLI[/bold cyan]
[bold magenta]=======================================================[/bold magenta]
    """
    console.print(banner)

def get_env_credentials(is_interactive: bool = False):
    """Loads API credentials from environment/dotenv or prompts if in interactive mode."""
    # Load .env file
    load_dotenv()
    
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    
    if not api_key or not api_secret:
        console.print("\n[yellow][!] API Credentials (BINANCE_API_KEY/BINANCE_API_SECRET) not found in environment or .env file.[/yellow]")
        if is_interactive:
            setup_now = Confirm.ask("Would you like to enter your credentials now?", default=True)
            if setup_now:
                api_key = Prompt.ask("[bold cyan]Enter Binance Testnet API Key[/bold cyan]").strip()
                api_secret = Prompt.ask("[bold cyan]Enter Binance Testnet API Secret[/bold cyan]").strip()
                
                save = Confirm.ask("Save these credentials to a '.env' file in current directory?", default=True)
                if save:
                    try:
                        with open(".env", "w", encoding="utf-8") as f:
                            f.write(f"BINANCE_API_KEY={api_key}\n")
                            f.write(f"BINANCE_API_SECRET={api_secret}\n")
                        console.print("[green][OK] Credentials saved to .env file successfully![/green]")
                    except Exception as e:
                        console.print(f"[red]Error saving .env file: {e}[/red]")
            else:
                console.print("[red]Missing credentials. Exiting.[/red]")
                sys.exit(1)
        else:
            console.print("[bold red]Error: API Key and API Secret are required. Please set BINANCE_API_KEY and BINANCE_API_SECRET in your environment or a .env file.[/bold red]")
            sys.exit(1)
            
    return api_key, api_secret

def run_connection_test(client: BinanceClient):
    """Checks and prints API connectivity and balances."""
    console.print("\n[bold yellow][*] Checking connection to Binance Futures Testnet...[/bold yellow]")
    try:
        # 1. Ping test
        client.ping()
        console.print("[bold green][OK] Ping: Connection Successful.[/bold green]")
        
        # 2. Server time check
        time_res = client.get_server_time()
        server_time_ms = time_res.get("serverTime", 0)
        console.print(f"[bold green][OK] Server Time synchronized (MS): {server_time_ms}[/bold green]")
        
        # 3. Fetch Balances
        balances = client.get_balances()
        
        # We only display assets with non-zero balance to keep it neat
        non_zero_balances = [
            b for b in balances 
            if float(b.get("balance", 0)) > 0 or float(b.get("availableBalance", 0)) > 0
        ]
        
        if non_zero_balances:
            table = Table(title="Account Asset Balances (Non-zero)", box=box.ROUNDED, header_style="bold magenta")
            table.add_column("Asset", justify="center")
            table.add_column("Total Balance", justify="right")
            table.add_column("Available Balance", justify="right")
            table.add_column("Max Withdraw", justify="right")
            
            for b in non_zero_balances:
                table.add_row(
                    b.get("asset"),
                    f"{float(b.get('balance', 0)):.4f}",
                    f"{float(b.get('availableBalance', 0)):.4f}",
                    f"{float(b.get('maxWithdrawAmount', 0)):.4f}"
                )
            console.print(table)
        else:
            console.print("[yellow]No active asset balances found. Ensure your testnet account is funded.[/yellow]")
            
    except BinanceAPIError as e:
        console.print(f"[bold red][FAIL] API Authentication Failure:[/bold red] {e.message} (Binance Code: {e.error_code})")
        logger.error(f"API Connection Test Failed: {e}")
    except BinanceNetworkError as e:
        console.print(f"[bold red][FAIL] Network Connection Failure:[/bold red] {e}")
        logger.error(f"Network Connection Test Failed: {e}")
    except Exception as e:
        console.print(f"[bold red][FAIL] Unexpected Error:[/bold red] {e}")
        logger.error(f"Unexpected Error during connection test: {e}")

def display_order_result(response: dict):
    """Formatively displays order execution response."""
    # Handle Algo Order response (e.g. for STOP_LIMIT orders)
    if "algoId" in response:
        algo_id = response.get("algoId")
        client_algo_id = response.get("clientAlgoId", "N/A")
        summary_text = (
            f"[bold green][OK] Algo Order Created Successfully![/bold green]\n\n"
            f"[bold]Algo Order ID:[/bold] {algo_id}\n"
            f"[bold]Client Algo ID:[/bold] {client_algo_id}\n"
            f"[bold]Status:[/bold] NEW (Trigger Pending)\n"
            f"[bold]Type:[/bold] STOP_LIMIT\n\n"
            f"[yellow]Note: Conditional orders trigger automatically when the stop condition is met.[/yellow]"
        )
        console.print(Panel(summary_text, title="Algo Order Response Details", border_style="green", expand=False))
        return

    status = response.get("status")
    symbol = response.get("symbol")
    side = response.get("side")
    order_type = response.get("type")
    order_id = response.get("orderId")
    executed_qty = response.get("executedQty", "0.0")
    orig_qty = response.get("origQty", "0.0")
    
    # Binance returns average price in avgPrice, but it might be "0.00000" for limit unfilled.
    # Let's inspect fields to display the price.
    price = response.get("price", "0.0")
    avg_price = response.get("avgPrice", "0.0")
    
    # If avgPrice is zero or empty, try calculating from cumQuote / executedQty
    if (not avg_price or float(avg_price) == 0.0) and "cumQuote" in response:
        try:
            cum_quote = float(response.get("cumQuote", 0.0))
            exec_qty = float(response.get("executedQty", 0.0))
            if exec_qty > 0:
                avg_price = f"{cum_quote / exec_qty:.2f}"
        except Exception:
            pass
    
    # Check if executed or filled status
    is_success = status in ("NEW", "FILLED", "PARTIALLY_FILLED")
    color = "green" if is_success else "red"
    icon = "[OK]" if is_success else "[FAIL]"
    
    summary_text = (
        f"[bold {color}]{icon} Order {status} Successfully![/bold {color}]\n\n"
        f"[bold]Symbol:[/bold] {symbol}\n"
        f"[bold]Side:[/bold] {side}\n"
        f"[bold]Type:[/bold] {order_type}\n"
        f"[bold]Order ID:[/bold] {order_id}\n"
        f"[bold]Requested Qty:[/bold] {orig_qty}\n"
        f"[bold]Executed Qty:[/bold] {executed_qty}\n"
        f"[bold]Limit Price:[/bold] {price}\n"
        f"[bold]Average Execution Price:[/bold] {avg_price}"
    )
    
    console.print(Panel(summary_text, title="Order Response Details", border_style=color, expand=False))

def interactive_cli(client: BinanceClient):
    """Guides the user through placing an order or testing connectivity in an interactive loop."""
    print_banner()
    
    while True:
        action = Prompt.ask(
            "[bold yellow]Select Action[/bold yellow]",
            choices=["Place Order", "Test Connection", "Exit"],
            default="Place Order"
        )
        
        if action == "Exit":
            console.print("[cyan]Goodbye![/cyan]")
            break
            
        if action == "Test Connection":
            run_connection_test(client)
            console.print("\n" + "-" * 50 + "\n")
            continue
            
        # Place Order workflow
        console.print("\n[bold cyan]--- Place a New Order ---[/bold cyan]")
        
        # 1. Symbol input & validation
        while True:
            symbol_raw = Prompt.ask("Enter Symbol (e.g. BTCUSDT)", default="BTCUSDT").strip()
            try:
                symbol = validate_symbol(symbol_raw)
                break
            except ValueError as e:
                console.print(f"[bold red]Validation Error:[/bold red] {e}")
                
        # 2. Side input & validation
        side = Prompt.ask("Select Side", choices=["BUY", "SELL"], default="BUY").strip().upper()
        
        # 3. Order Type input & validation
        order_type = Prompt.ask(
            "Select Order Type",
            choices=["MARKET", "LIMIT", "STOP_LIMIT"],
            default="MARKET"
        ).strip().upper()
        
        # 4. Quantity input & validation
        while True:
            qty_raw = Prompt.ask("Enter Quantity").strip()
            try:
                quantity = validate_quantity(qty_raw)
                break
            except ValueError as e:
                console.print(f"[bold red]Validation Error:[/bold red] {e}")
                
        # 5. Price (for LIMIT and STOP_LIMIT)
        price = None
        if order_type in ("LIMIT", "STOP_LIMIT"):
            while True:
                price_raw = Prompt.ask(f"Enter Price (Required for {order_type})").strip()
                try:
                    price = validate_price(price_raw, order_type)
                    break
                except ValueError as e:
                    console.print(f"[bold red]Validation Error:[/bold red] {e}")
                    
        # 6. Stop Price (for STOP_LIMIT)
        stop_price = None
        if order_type == "STOP_LIMIT":
            while True:
                stop_raw = Prompt.ask("Enter Stop Trigger Price (Required for STOP_LIMIT)").strip()
                try:
                    stop_price = validate_stop_price(stop_raw, order_type)
                    break
                except ValueError as e:
                    console.print(f"[bold red]Validation Error:[/bold red] {e}")
                    
        # Build validated parameters dictionary
        params = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
            "price": price,
            "stopPrice": stop_price
        }
        
        # Confirm details
        console.print("\n[bold yellow]Please Confirm Order Details:[/bold yellow]")
        confirm_table = Table(show_header=False, box=box.SIMPLE)
        confirm_table.add_row("Symbol", symbol)
        confirm_table.add_row("Side", side)
        confirm_table.add_row("Type", order_type)
        confirm_table.add_row("Quantity", str(quantity))
        if price:
            confirm_table.add_row("Limit Price", str(price))
        if stop_price:
            confirm_table.add_row("Stop Price", str(stop_price))
            
        console.print(confirm_table)
        
        confirm = Confirm.ask("Place this order on Binance Futures Testnet?", default=True)
        if not confirm:
            console.print("[yellow]Order cancelled.[/yellow]\n")
            continue
            
        console.print("[yellow]Placing order...[/yellow]")
        try:
            res = execute_order(client, params)
            display_order_result(res)
        except BinanceAPIError as e:
            console.print(f"\n[bold red][FAIL] Order Placement Failed (Binance API Error):[/bold red] {e.message} (Binance Code: {e.error_code})")
        except BinanceNetworkError as e:
            console.print(f"\n[bold red][FAIL] Order Placement Failed (Network Error):[/bold red] {e}")
        except Exception as e:
            console.print(f"\n[bold red][FAIL] Unexpected Error Placed Order:[/bold red] {e}")
            
        console.print("\n" + "-" * 50 + "\n")

def main():
    setup_logging()
    
    # If no arguments are passed, default to interactive mode
    if len(sys.argv) == 1:
        # Prompt for environment vars interactively if not set
        api_key, api_secret = get_env_credentials(is_interactive=True)
        client = BinanceClient(api_key, api_secret)
        try:
            interactive_cli(client)
        except KeyboardInterrupt:
            console.print("\n[cyan]Session terminated by user. Goodbye![/cyan]")
        return

    # Standard CLI Parser
    parser = argparse.ArgumentParser(
        description="Place orders on Binance Futures Testnet (USDT-M). Runs interactively if launched with no arguments."
    )
    parser.add_argument("--symbol", type=str, help="Trading symbol (e.g. BTCUSDT)")
    parser.add_argument("--side", type=str, choices=["BUY", "SELL", "buy", "sell"], help="Order side")
    parser.add_argument("--type", type=str, choices=["MARKET", "LIMIT", "STOP_LIMIT", "market", "limit", "stop_limit"], help="Order type")
    parser.add_argument("--quantity", type=str, help="Order quantity")
    parser.add_argument("--price", type=str, help="Price (required for LIMIT / STOP_LIMIT)")
    parser.add_argument("--stop-price", type=str, help="Stop price (required for STOP_LIMIT)")
    parser.add_argument("--test-connection", action="store_true", help="Run self-test to check connectivity and balances")
    
    args = parser.parse_args()
    
    # Load API credentials from environment/dotenv
    api_key, api_secret = get_env_credentials(is_interactive=False)
    client = BinanceClient(api_key, api_secret)
    
    if args.test_connection:
        run_connection_test(client)
        return
        
    # Check for missing arguments in command line execution
    required_args = ["symbol", "side", "type", "quantity"]
    missing = [arg for arg in required_args if getattr(args, arg) is None]
    if missing:
        parser.print_usage()
        console.print(f"[bold red]Error: Missing required arguments: {', '.join('--' + m for m in missing)}[/bold red]")
        console.print("[cyan]Tip: Run with no arguments to enter interactive step-by-step menu mode![/cyan]")
        sys.exit(1)
        
    # Validate and process
    try:
        validated = validate_all_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price
        )
    except ValueError as e:
        console.print(f"[bold red]Input Validation Error:[/bold red] {e}")
        sys.exit(1)
        
    # Request summary
    console.print(Panel(
        f"[bold]Symbol:[/bold] {validated['symbol']}\n"
        f"[bold]Side:[/bold] {validated['side']}\n"
        f"[bold]Type:[/bold] {validated['type']}\n"
        f"[bold]Quantity:[/bold] {validated['quantity']}\n"
        f"[bold]Limit Price:[/bold] {validated['price']}\n"
        f"[bold]Stop Price:[/bold] {validated['stopPrice']}",
        title="Order Request Summary",
        border_style="cyan",
        expand=False
    ))
    
    console.print("[yellow]Placing order...[/yellow]")
    try:
        res = execute_order(client, validated)
        display_order_result(res)
    except BinanceAPIError as e:
        console.print(f"\n[bold red][FAIL] Order Placement Failed (Binance API Error):[/bold red] {e.message} (Binance Code: {e.error_code})")
        sys.exit(1)
    except BinanceNetworkError as e:
        console.print(f"\n[bold red][FAIL] Order Placement Failed (Network Error):[/bold red] {e}")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n[bold red][FAIL] Unexpected Error Placed Order:[/bold red] {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
