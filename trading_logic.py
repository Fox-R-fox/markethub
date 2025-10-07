from nsepython import nse_quote_ltp, option_chain
import yfinance as yf
from app import db, Portfolio, Holding, OrderHistory, FnoHolding
from datetime import datetime

# Import configurations
from config import DYNAMIC_WATCHLIST, STATIC_WATCHLIST, STRATEGY_PARAMS

def get_watchlist():
    """
    Returns the appropriate watchlist based on the config.
    The NIFTY 50 list is now a robust internal list.
    """
    if DYNAMIC_WATCHLIST:
        print("Using the robust internal NIFTY 50 list for the watchlist.")
        return [
            'ADANIENT', 'ADANIPORTS', 'APOLLOHOSP', 'ASIANPAINT', 'AXISBANK', 'BAJAJ-AUTO',
            'BAJFINANCE', 'BAJAJFINSV', 'BPCL', 'BHARTIARTL', 'BRITANNIA', 'CIPLA',
            'COALINDIA', 'DIVISLAB', 'DRREDDY', 'EICHERMOT', 'GRASIM', 'HCLTECH',
            'HDFCBANK', 'HDFCLIFE', 'HEROMOTOCO', 'HINDALCO', 'HINDUNILVR', 'ICICIBANK',
            'ITC', 'INDUSINDBK', 'INFY', 'JSWSTEEL', 'KOTAKBANK', 'LTIM', 'LT', 'M&M',
            'MARUTI', 'NTPC', 'NESTLEIND', 'ONGC', 'POWERGRID', 'RELIANCE', 'SBILIFE',
            'SBIN', 'SUNPHARMA', 'TCS', 'TATACONSUM', 'TATAMOTORS', 'TATASTEEL',
            'TECHM', 'TITAN', 'UPL', 'ULTRACEMCO', 'WIPRO'
        ]
    else:
        print(f"Using the static watchlist: {STATIC_WATCHLIST}")
        return STATIC_WATCHLIST

def get_live_price(symbol):
    try:
        price = nse_quote_ltp(symbol)
        if price is not None and price > 0:
            return float(price)
        return None
    except Exception:
        return None

def get_last_close_price(symbol):
    try:
        ticker = yf.Ticker(f"{symbol}.NS")
        hist = ticker.history(period="2d")
        if not hist.empty:
            return hist['Close'].iloc[-1]
    except Exception:
        return None

def get_watchlist_prices(watchlist):
    data = []
    live_data_fetched = False
    try:
        if watchlist and isinstance(nse_quote_ltp(watchlist[0], live=True), dict):
            live_data_fetched = True
    except Exception:
        live_data_fetched = False

    if live_data_fetched:
        print("Market appears open. Fetching live prices.")
        for symbol in watchlist:
            try:
                stock_data = nse_quote_ltp(symbol, live=True)
                data.append({'symbol': symbol, 'lastPrice': stock_data.get('lastPrice', 0), 'change': stock_data.get('change', 0), 'pChange': stock_data.get('pChange', 0)})
            except Exception:
                price = get_last_close_price(symbol)
                if price: data.append({'symbol': symbol, 'lastPrice': price, 'change': 0, 'pChange': 0})
        return data
    else:
        print("Market closed or live data unavailable. Fetching last closing prices.")
        for symbol in watchlist:
            try:
                hist = yf.Ticker(f"{symbol}.NS").history(period="2d")
                if len(hist) >= 2:
                    last_price, prev_close = hist['Close'].iloc[-1], hist['Close'].iloc[-2]
                    change = last_price - prev_close
                    data.append({'symbol': symbol, 'lastPrice': last_price, 'change': change, 'pChange': (change / prev_close) * 100})
            except Exception:
                continue
        return data

def get_historical_data(symbol, period="1y"):
    return yf.Ticker(f"{symbol}.NS").history(period=period)

def sma_strategy(symbol):
    params = STRATEGY_PARAMS['sma']
    hist = get_historical_data(symbol)
    if len(hist) < params['long_window']: return None
    sma_short = hist['Close'].rolling(window=params['short_window']).mean().iloc[-1]
    sma_long = hist['Close'].rolling(window=params['long_window']).mean().iloc[-1]
    if sma_short > sma_long: return "BUY"
    elif sma_short < sma_long: return "SELL"
    return None

def rsi_strategy(symbol):
    params = STRATEGY_PARAMS['rsi']
    hist = get_historical_data(symbol)
    if len(hist) < params['window']: return None
    delta = hist['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=params['window']).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=params['window']).mean()
    if loss.iloc[-1] == 0: return None
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    current_rsi = rsi.iloc[-1]
    if current_rsi < params['oversold_threshold']: return "BUY"
    elif current_rsi > params['overbought_threshold']: return "SELL"
    return None

def execute_trade(symbol, signal, quantity):
    ltp = get_live_price(symbol) or get_last_close_price(symbol)
    if not ltp:
        print(f"Could not get any price for {symbol}. Trade aborted.")
        return

    portfolio = Portfolio.query.first()
    trade_value = ltp * quantity
    if signal == "BUY":
        if portfolio.available_funds >= trade_value:
            portfolio.available_funds -= trade_value
            existing_holding = Holding.query.filter_by(symbol=symbol).first()
            if existing_holding:
                new_avg_price = ((existing_holding.buy_price * existing_holding.quantity) + trade_value) / (existing_holding.quantity + quantity)
                existing_holding.quantity += quantity
                existing_holding.buy_price = new_avg_price
            else:
                db.session.add(Holding(symbol=symbol, quantity=quantity, buy_price=ltp, ltp=ltp))
            db.session.add(OrderHistory(symbol=symbol, order_type="BUY", quantity=quantity, price=ltp))
            db.session.commit()
            print(f"EXECUTED BUY: {quantity} {symbol} @ {ltp}")
        else:
            print(f"INSUFFICIENT FUNDS to buy {symbol}")
    elif signal == "SELL":
        holding_to_sell = Holding.query.filter_by(symbol=symbol).first()
        if holding_to_sell and holding_to_sell.quantity >= quantity:
            portfolio.available_funds += trade_value
            pnl = (ltp - holding_to_sell.buy_price) * quantity
            portfolio.total_pnl += pnl
            holding_to_sell.quantity -= quantity
            if holding_to_sell.quantity == 0: db.session.delete(holding_to_sell)
            db.session.add(OrderHistory(symbol=symbol, order_type="SELL", quantity=quantity, price=ltp))
            db.session.commit()
            print(f"EXECUTED SELL: {quantity} {symbol} @ {ltp}, P&L: {pnl}")
        else:
            print(f"NOT ENOUGH HOLDINGS to sell {symbol}")

def update_holdings_pnl():
    holdings = Holding.query.all()
    total_pnl_stocks = 0
    for holding in holdings:
        ltp = get_live_price(holding.symbol) or get_last_close_price(holding.symbol)
        if ltp:
            holding.ltp = ltp
            pnl = (ltp - holding.buy_price) * holding.quantity
            holding.pnl = pnl
            total_pnl_stocks += pnl
    portfolio = Portfolio.query.first()
    if portfolio: portfolio.total_pnl = total_pnl_stocks
    db.session.commit()
    print("Updated P&L for all stock holdings.")

def sell_otm_call_strategy():
    print("--- Running OTM Call Sell Strategy ---")
    params = STRATEGY_PARAMS['fno']
    nifty_price = get_live_price("NIFTY 50") or get_last_close_price("NIFTY")
    if not nifty_price:
        print("Could not get NIFTY 50 price.")
        return

    oc_data = option_chain("NIFTY")
    if not oc_data or 'records' not in oc_data or 'data' not in oc_data['records']:
        print("Could not fetch or parse option chain data.")
        return

    try:
        strike_prices = [r['strikePrice'] for r in oc_data['records']['data']]
        closest_strike = min(strike_prices, key=lambda x: abs(x - nifty_price))
        target_strike = closest_strike + (params['otm_strikes'] * 50)
        target_option = next((r['CE'] for r in oc_data['records']['data'] if r.get('strikePrice') == target_strike and 'CE' in r), None)
        
        if target_option and target_option.get('identifier'):
            print(f"F&O SIGNAL: Sell {target_option['identifier']} at {target_option['lastPrice']}")
        else:
            print(f"No suitable OTM Call option found for strike {target_strike}.")
    except (KeyError, TypeError) as e:
        print(f"Error processing option chain data: {e}")

def run_strategies():
    """Runs all defined trading strategies based on the configuration."""
    watchlist = get_watchlist()
    
    print(f"Running strategies for {len(watchlist)} symbols...")
    update_holdings_pnl()
    
    trade_quantity = STRATEGY_PARAMS['trade']['quantity']
    
    # To avoid excessive API calls, let's scan the first 15 stocks from the list.
    for symbol in watchlist[:15]:
        sma_signal = sma_strategy(symbol)
        if sma_signal:
            print(f"SMA Signal for {symbol}: {sma_signal}")
            execute_trade(symbol, sma_signal, quantity=trade_quantity)

        rsi_signal = rsi_strategy(symbol)
        if rsi_signal:
            print(f"RSI Signal for {symbol}: {rsi_signal}")
            execute_trade(symbol, rsi_signal, quantity=trade_quantity)
            
    sell_otm_call_strategy()