# --- Watchlist Configuration ---
# Set DYNAMIC_WATCHLIST to True to fetch the watchlist from the specified NSE index.
# Set to False to use the STATIC_WATCHLIST below for manual testing.
DYNAMIC_WATCHLIST = True
DYNAMIC_WATCHLIST_INDEX = "NIFTY 50"  # e.g., "NIFTY 50", "NIFTY BANK", "NIFTY IT"

# Static list of NSE stock symbols used only if DYNAMIC_WATCHLIST is False.
STATIC_WATCHLIST = ['SBIN', 'RELIANCE', 'TCS', 'INFY', 'HDFCBANK']

# --- Strategy Configuration ---
# Parameters for the trading strategies.
STRATEGY_PARAMS = {
    'sma': {
        'short_window': 20,
        'long_window': 50,
    },
    'rsi': {
        'window': 14,
        'oversold_threshold': 30,
        'overbought_threshold': 70,
    },
    'fno': {
        # Number of strikes out-of-the-money to sell the option.
        # NIFTY strike interval is 50, so 2 * 50 = 100.
        'otm_strikes': 2,
    },
    'trade': {
        # Default quantity of shares to trade for stock strategies.
        'quantity': 5,
    }
}