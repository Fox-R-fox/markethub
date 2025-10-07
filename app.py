import os
from flask import Flask, render_template, jsonify
from flask_sqlalchemy import SQLAlchemy
from apscheduler.schedulers.background import BackgroundScheduler
import atexit
from datetime import datetime

# --- App Configuration ---
app = Flask(__name__)
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'portfolio.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Import trading logic and config after db is initialized
import trading_logic
from config import DYNAMIC_WATCHLIST, DYNAMIC_WATCHLIST_INDEX, STATIC_WATCHLIST

# --- Database Models ---
class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    total_capital = db.Column(db.Float, default=1000000.0)
    available_funds = db.Column(db.Float, default=1000000.0)
    total_pnl = db.Column(db.Float, default=0.0)

class Holding(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    buy_price = db.Column(db.Float, nullable=False)
    ltp = db.Column(db.Float, nullable=False, default=0.0)
    pnl = db.Column(db.Float, nullable=False, default=0.0)

class OrderHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(50), nullable=False)
    order_type = db.Column(db.String(10), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class FnoHolding(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(50), nullable=False)
    instrument_type = db.Column(db.String(10), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    strike_price = db.Column(db.Float)
    option_type = db.Column(db.String(5))
    quantity = db.Column(db.Integer, nullable=False)
    buy_price = db.Column(db.Float, nullable=False)
    ltp = db.Column(db.Float, default=0.0)
    pnl = db.Column(db.Float, default=0.0)

# --- Routes ---
@app.route('/')
def dashboard():
    return render_template('index.html')

@app.route('/api/portfolio')
def get_portfolio_data():
    portfolio = Portfolio.query.first()
    return jsonify({
        'total_capital': portfolio.total_capital,
        'available_funds': portfolio.available_funds,
        'total_pnl': portfolio.total_pnl
    })

@app.route('/api/holdings')
def get_holdings():
    holdings = Holding.query.all()
    return jsonify([{'symbol': h.symbol, 'quantity': h.quantity, 'buy_price': h.buy_price, 'ltp': h.ltp, 'pnl': h.pnl} for h in holdings])

@app.route('/api/fno_holdings')
def get_fno_holdings():
    holdings = FnoHolding.query.all()
    return jsonify([{'symbol': h.symbol, 'quantity': h.quantity, 'buy_price': h.buy_price, 'ltp': h.ltp, 'pnl': h.pnl, 'expiry_date': h.expiry_date.strftime('%d-%b-%Y')} for h in holdings])

@app.route('/api/order_history')
def get_order_history():
    orders = OrderHistory.query.order_by(OrderHistory.timestamp.desc()).all()
    return jsonify([{'symbol': o.symbol, 'order_type': o.order_type, 'quantity': o.quantity, 'price': o.price, 'timestamp': o.timestamp.strftime('%Y-%m-%d %H:%M:%S')} for o in orders])

@app.route('/api/watchlist_data')
def get_watchlist_data():
    """API endpoint to get data for the watchlist, respecting config settings."""
    # CHANGE: Corrected the function call to the new name 'get_watchlist'
    watchlist = trading_logic.get_watchlist()
    data = trading_logic.get_watchlist_prices(watchlist)
    return jsonify(data)

# --- Scheduler Setup ---
def scheduled_task():
    print(f"\n--- Running Scheduled Task at {datetime.now()} ---")
    with app.app_context():
        trading_logic.run_strategies()
    print("--- Scheduled Task Finished ---\n")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not Portfolio.query.first():
            db.session.add(Portfolio())
            db.session.commit()

    scheduler = BackgroundScheduler()
    scheduler.add_job(func=scheduled_task, trigger="interval", minutes=5)
    scheduler.start()
    atexit.register(lambda: scheduler.shutdown())
    app.run(debug=True, use_reloader=False)