"""
PSX SIGNAL BOT - RENDER DEPLOYMENT VERSION
With webhook support for free tier
"""

import requests
import pandas as pd
import numpy as np
import time
import json
import os
import asyncio
from datetime import datetime, timedelta
from flask import Flask, request, jsonify

# ========== FLASK FOR RENDER WEBHOOK ==========
app = Flask(__name__)

# ========== CONFIGURATION ==========
TELEGRAM_BOT_TOKEN = os.environ.get("8532335898:AAEsrXo2Omp5a2rHEMSXG2WMBXkYyaCGlvA", "8532335898:AAEsrXo2Omp5a2rHEMSXG2WMBXkYyaCGlvA")
BOT_API_URL = f"https://api.telegram.org/bot{8532335898:AAEsrXo2Omp5a2rHEMSXG2WMBXkYyaCGlvA}"

# Bot State
bot_running = True
auto_signal_enabled = False

# User data
user_watchlists = {}
accuracy_data = {'total': 0, 'correct': 0, 'pending': 0}
signal_cache = {}
cache_timeout = 60

# ========== KEY SYSTEM ==========
user_access = {}

VALID_KEYS = {
    'PSX2024_01': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_02': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_03': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_04': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_05': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_06': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_07': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_08': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_09': {'valid_for': 1, 'type': 'Daily'},
    'PSX2024_10': {'valid_for': 1, 'type': 'Daily'},
}

ADMIN_USER_ID = "5922988818"

# ========== ACCESS FUNCTIONS ==========
def check_access(user_id):
    if user_id in user_access:
        access = user_access[user_id]
        expiry = access['expiry']
        if isinstance(expiry, str):
            expiry = datetime.fromisoformat(expiry)
        if datetime.now() < expiry:
            return True, access['key_type'], expiry
    return False, None, None

def activate_key(user_id, key):
    key = key.upper().strip()
    
    if key in VALID_KEYS:
        key_info = VALID_KEYS[key]
        days_valid = key_info['valid_for']
        expiry = datetime.now() + timedelta(days=days_valid)
        
        user_access[user_id] = {
            'key': key,
            'key_type': key_info['type'],
            'expiry': expiry,
            'activated_at': datetime.now()
        }
        return True, f"✅ Key activated! Access for {days_valid} day(s)."
    else:
        return False, "❌ Invalid key!"

def get_remaining_time(user_id):
    if user_id in user_access:
        expiry = user_access[user_id]['expiry']
        if isinstance(expiry, str):
            expiry = datetime.fromisoformat(expiry)
        remaining = expiry - datetime.now()
        if remaining.total_seconds() > 0:
            days = remaining.days
            hours = remaining.seconds // 3600
            if days > 0:
                return f"{days}d {hours}h remaining"
            elif hours > 0:
                return f"{hours}h remaining"
            else:
                return "Less than 1 hour"
    return "No active access"

# ========== SECTORS & STOCKS ==========
SECTORS = {
    '🛢️ Energy & Power': ['OGDC', 'PPL', 'MARI', 'POL', 'HUBC', 'KAPCO', 'PSO', 'SHEL', 'ATRL', 'NRL', 'PRL', 'SNGP', 'SSGC'],
    '🏦 Banking': ['UBL', 'MCB', 'HBL', 'NBP', 'BAHL', 'BAFL', 'ABL', 'MEBL', 'FABL', 'AKBL', 'BOP'],
    '🏗️ Cement': ['LUCK', 'DGKC', 'MLCF', 'PIOC', 'KOHC', 'CHCC', 'FCCL', 'BWCL'],
    '🌾 Fertilizer': ['FFC', 'EFERT', 'FATIMA'],
    '💻 Technology': ['SYS', 'TRG', 'NETSOL', 'AVN', 'PTC', 'WTL'],
    '🚗 Automobile': ['INDU', 'PSMC', 'HCAR', 'SAZEW', 'GHNL', 'ATLH', 'MTL', 'AGTL'],
    '👕 Textile': ['NCL', 'NML', 'GATM', 'ILP', 'KTML'],
    '🍜 Food & Consumer': ['NESTLE', 'UPFL', 'RMPL', 'PAKT', 'COLG', 'PKGS', 'FCEPL'],
    '💊 Pharma': ['HALEON', 'AGP', 'SEARL', 'ABOT', 'GLAXO', 'HINOON'],
    '📦 Others': ['KEL', 'DCR', 'PNSC', 'AHCL', 'THALL', 'SRVI', 'LCI']
}

ALL_SYMBOLS = []
for sector_symbols in SECTORS.values():
    ALL_SYMBOLS.extend(sector_symbols)
ALL_SYMBOLS = list(set(ALL_SYMBOLS))

PSX_NAMES = {
    'OGDC': 'Oil & Gas Dev Co', 'PPL': 'Pakistan Petroleum', 'MARI': 'Mari Energies',
    'POL': 'Pakistan Oilfields', 'HUBC': 'Hub Power Co', 'KAPCO': 'Kot Addu Power',
    'PSO': 'Pakistan State Oil', 'SHEL': 'Shell Pakistan', 'ATRL': 'Attock Refinery',
    'NRL': 'National Refinery', 'PRL': 'Pakistan Refinery', 'SNGP': 'Sui Northern Gas',
    'SSGC': 'Sui Southern Gas', 'UBL': 'United Bank', 'MCB': 'MCB Bank', 'HBL': 'Habib Bank',
    'NBP': 'National Bank', 'BAHL': 'Bank Al Habib', 'BAFL': 'Bank Alfalah', 'ABL': 'Allied Bank',
    'MEBL': 'Meezan Bank', 'FABL': 'Faysal Bank', 'AKBL': 'Askari Bank', 'BOP': 'Bank of Punjab',
    'LUCK': 'Lucky Cement', 'DGKC': 'D.G. Khan Cement', 'MLCF': 'Maple Leaf Cement',
    'PIOC': 'Pioneer Cement', 'KOHC': 'Kohat Cement', 'CHCC': 'Cherat Cement', 'FCCL': 'Fauji Cement',
    'BWCL': 'Bestway Cement', 'FFC': 'Fauji Fertilizer', 'EFERT': 'Engro Fertilizer', 'FATIMA': 'Fatima Fertilizer',
    'SYS': 'Systems Limited', 'TRG': 'TRG Pakistan', 'NETSOL': 'Netsol Technologies', 'AVN': 'Avanceon',
    'PTC': 'PTCL', 'WTL': 'WorldCall Telecom', 'INDU': 'Indus Motor', 'PSMC': 'Pak Suzuki',
    'HCAR': 'Honda Atlas', 'SAZEW': 'Sazgar Engineering', 'GHNL': 'Ghandhara Nissan', 'ATLH': 'Atlas Honda',
    'MTL': 'Millat Tractors', 'AGTL': 'Al-Ghazi Tractors', 'NCL': 'Nishat Chunian', 'NML': 'Nishat Mills',
    'GATM': 'Gul Ahmed Textile', 'ILP': 'Interloop Limited', 'KTML': 'Kohinoor Textile', 'NESTLE': 'Nestle Pakistan',
    'UPFL': 'Unilever Foods', 'RMPL': 'Rafhan Maize', 'PAKT': 'Pakistan Tobacco', 'COLG': 'Colgate-Palmolive',
    'PKGS': 'Packages Limited', 'FCEPL': 'FrieslandCampina', 'HALEON': 'Haleon Pakistan', 'AGP': 'AGP Limited',
    'SEARL': 'Searle Company', 'ABOT': 'Abbott Labs', 'GLAXO': 'GlaxoSmithKline', 'HINOON': 'Highnoon Labs',
    'KEL': 'K-Electric', 'DCR': 'Dolmen City REIT', 'PNSC': 'Pakistan Shipping', 'AHCL': 'Arif Habib Corp',
    'THALL': 'Thal Limited', 'SRVI': 'Service Industries', 'LCI': 'Lucky Core Industries'
}

# ========== DATA FUNCTIONS ==========
def fetch_psx_data_fast(symbol, limit=25):
    url = f"https://psxterminal.com/api/klines/{symbol}/1d?limit={limit}"
    try:
        response = requests.get(url, timeout=15)
        result = response.json()
        
        if result.get('success') and result.get('data'):
            data = result['data']
            df = pd.DataFrame(data)
            df.rename(columns={
                'timestamp': 'date', 'open': 'open', 'high': 'high',
                'low': 'low', 'close': 'close', 'volume': 'volume'
            }, inplace=True)
            df['date'] = pd.to_datetime(df['date'], unit='ms')
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            return df
        return None
    except:
        return None

def calculate_rsi_fast(prices, period=14):
    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def get_signal_fast(symbol):
    global signal_cache
    
    if symbol in signal_cache:
        cached_time, cached_data = signal_cache[symbol]
        if (datetime.now() - cached_time).seconds < cache_timeout:
            return cached_data
    
    df = fetch_psx_data_fast(symbol, limit=25)
    
    if df is None or len(df) < 20:
        return None
    
    df['RSI'] = calculate_rsi_fast(df['close'])
    df['MA20'] = df['close'].rolling(window=20).mean()
    df['MA50'] = df['close'].rolling(window=50).mean()
    
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest
    
    score = 0
    reasons = []
    
    if latest['RSI'] < 30:
        score += 3
        reasons.append(f"🔥 Oversold RSI: {latest['RSI']:.1f}")
    elif latest['RSI'] < 35:
        score += 2
        reasons.append(f"📉 Near Oversold: {latest['RSI']:.1f}")
    elif latest['RSI'] < 45:
        score += 1
        reasons.append(f"📊 RSI: {latest['RSI']:.1f}")
    
    if latest['MA20'] > latest['MA50']:
        score += 1
        if prev['MA20'] <= prev['MA50']:
            score += 1
            reasons.append("✅ Golden Cross")
        else:
            reasons.append("📈 Uptrend")
    
    avg_volume = df['volume'].tail(10).mean()
    volume_ratio = latest['volume'] / avg_volume if avg_volume > 0 else 1
    if volume_ratio > 1.5:
        score += 1
        reasons.append("🔊 High Volume")
    
    if score >= 4:
        signal = "🟢 STRONG BUY"
        confidence = 90
        action = "Aggressive Buy - Good entry point"
    elif score >= 3:
        signal = "🟡 MODERATE BUY"
        confidence = 75
        action = "Consider buying on dips"
    elif score >= 2:
        signal = "🔵 WEAK BUY"
        confidence = 60
        action = "Watch closely, wait for confirmation"
    elif score >= 1:
        signal = "⚪ CAUTIOUS BUY"
        confidence = 45
        action = "Wait for better entry"
    else:
        signal = "⚪ HOLD"
        confidence = 30
        action = "No buying opportunity"
        reasons = ["⏸️ No strong signals"]
    
    atr = latest['close'] * 0.02
    if len(df) >= 14:
        high_low = df['high'] - df['low']
        high_close = abs(df['high'] - df['close'].shift())
        low_close = abs(df['low'] - df['close'].shift())
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr_calc = tr.rolling(window=14).mean().iloc[-1]
        atr = atr_calc if not pd.isna(atr_calc) else latest['close'] * 0.02
    
    current_price = latest['close']
    stop_loss = round(current_price - (atr * 1.5), 2)
    take_profit_1 = round(current_price + (atr * 2), 2)
    take_profit_2 = round(current_price + (atr * 3), 2)
    
    risk = current_price - stop_loss
    rr_ratio = round((take_profit_2 - current_price) / risk, 1) if risk > 0 else 0
    risk_amount = 2000
    shares = int(risk_amount / risk) if risk > 0 else 0
    
    result = {
        'symbol': symbol,
        'name': PSX_NAMES.get(symbol, symbol),
        'price': round(current_price, 2),
        'rsi': round(latest['RSI'], 1),
        'signal': signal,
        'confidence': confidence,
        'score': score,
        'reasons': reasons[:3],
        'volume_ratio': round(volume_ratio, 1),
        'change_1d': round(((latest['close'] - df.iloc[-2]['close']) / df.iloc[-2]['close']) * 100, 2) if len(df) >= 2 else 0,
        'change_5d': round(((latest['close'] - df.iloc[-5]['close']) / df.iloc[-5]['close']) * 100, 2) if len(df) >= 5 else 0,
        'entry': round(current_price, 2),
        'stop_loss': stop_loss,
        'take_profit_1': take_profit_1,
        'take_profit_2': take_profit_2,
        'rr_ratio': rr_ratio,
        'suggested_shares': shares,
        'position_value': round(shares * current_price, 2),
        'trend': "BULLISH" if latest['MA20'] > latest['MA50'] else "BEARISH",
        'action': action,
        'timestamp': datetime.now().strftime('%H:%M:%S')
    }
    
    signal_cache[symbol] = (datetime.now(), result)
    return result

def get_all_buy_signals():
    top_symbols = [
        'HUBC', 'MARI', 'OGDC', 'SYS', 'FCCL', 'ENGR', 'LUCK', 'PPL', 'POL',
        'UBL', 'MCB', 'HBL', 'NBP', 'BAHL', 'FFC', 'EFERT', 'NESTLE', 'PSO',
        'KEL', 'ATRL', 'DGKC', 'MLCF', 'PIOC', 'KOHC', 'TRG', 'INDU', 'PSMC',
        'HCAR', 'MTL', 'NCL', 'COLG', 'PKGS', 'SEARL', 'AGP', 'ABOT'
    ]
    
    buy_signals = {}
    for symbol in top_symbols:
        signal = get_signal_fast(symbol)
        if signal and signal['score'] >= 1:
            buy_signals[symbol] = signal
    return dict(sorted(buy_signals.items(), key=lambda x: x[1]['score'], reverse=True))

def get_top_buy_signals(limit=10):
    all_buy = get_all_buy_signals()
    return dict(list(all_buy.items())[:limit])

# ========== MESSAGE FORMATTING ==========
def format_signal_message(data):
    change_emoji = "📈" if data['change_5d'] > 0 else "📉" if data['change_5d'] < 0 else "➡️"
    reasons_text = "\n".join([f"   • {r}" for r in data['reasons'][:3]])
    
    return f"""
<b>📊 {data['symbol']} - {data['name']}</b>
⏰ <i>{data['timestamp']}</i>

💰 <b>Price:</b> Rs. {data['price']:.2f}
{change_emoji} <b>1-Day:</b> {data['change_1d']:+.2f}% | <b>5-Day:</b> {data['change_5d']:+.2f}%

🎯 <b>{data['signal']}</b>
📊 <b>Confidence:</b> {data['confidence']}%
📊 <b>Trend:</b> {data['trend']}

📉 <b>Indicators:</b>
• RSI: {data['rsi']:.1f}
• Volume: {'🔊 High' if data['volume_ratio'] > 1.5 else '🔇 Normal'}

💡 <b>Signals:</b>
{reasons_text}

━━━━━━━━━━━━━━━━━━━━━
📊 <b>SL/TP (BUY)</b>
━━━━━━━━━━━━━━━━━━━━━

📌 Entry: Rs. {data['entry']:.2f}
🛑 Stop Loss: Rs. {data['stop_loss']:.2f}
🎯 TP1: Rs. {data['take_profit_1']:.2f}
🎯 TP2: Rs. {data['take_profit_2']:.2f} (1:{data['rr_ratio']})

━━━━━━━━━━━━━━━━━━━━━
📊 <b>Position Sizing</b> (Rs. 100k Account)
━━━━━━━━━━━━━━━━━━━━━

• Shares: {data['suggested_shares']:,}
• Value: Rs. {data['position_value']:,.2f}

✅ {data['action']}

<code>#PSX #{data['symbol']} #BUY</code>
"""

def format_buy_list_message(buy_signals, title="BUYING OPPORTUNITIES"):
    if not buy_signals:
        return "🟢 <b>No BUY signals at the moment.</b>"
    
    message = f"🟢 <b>{title}</b> 🟢\n\n"
    for symbol, data in list(buy_signals.items())[:15]:
        if data['score'] >= 4:
            emoji = "🔥🔥🔥"
        elif data['score'] >= 3:
            emoji = "🔥🔥"
        elif data['score'] >= 2:
            emoji = "🔥"
        else:
            emoji = "⭐"
        
        message += f"{emoji} <b>{symbol}</b> - {data['signal']}\n"
        message += f"   💰 Rs.{data['price']:.2f} | RSI: {data['rsi']:.1f}\n"
        message += f"   🛑 SL: Rs.{data['stop_loss']:.2f} | 🎯 TP: Rs.{data['take_profit_1']:.2f}\n\n"
    return message

# ========== KEYBOARDS ==========
def create_main_keyboard():
    keyboard = [
        [{"text": "📊 All Stocks", "callback_data": "all_stocks"}],
        [{"text": "📂 Sector Wise", "callback_data": "sector_menu"}],
        [{"text": "🟢 BUY Signals", "callback_data": "buy_signals"}],
        [{"text": "🔥 Top BUY", "callback_data": "top_buy"}],
        [{"text": "🔍 Search", "callback_data": "search_stock"}],
        [{"text": "📋 Watchlist", "callback_data": "show_watchlist"}],
        [{"text": "🤖 Controls", "callback_data": "bot_controls"}],
        [{"text": "❓ Help", "callback_data": "help_menu"}]
    ]
    return {"inline_keyboard": keyboard}

# ========== TELEGRAM MESSAGE SENDER ==========
def send_telegram_message(chat_id, text, reply_markup=None):
    """Send message via Telegram API"""
    url = f"{BOT_API_URL}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': text,
        'parse_mode': 'HTML'
    }
    if reply_markup:
        payload['reply_markup'] = json.dumps(reply_markup)
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        return response.ok
    except Exception as e:
        print(f"Error sending message: {e}")
        return False

# ========== FLASK WEBHOOK HANDLER ==========
@app.route('/webhook', methods=['POST'])
def webhook():
    """Handle incoming Telegram updates"""
    try:
        update = request.get_json()
        
        if not update:
            return jsonify({'status': 'ok'}), 200
        
        # Handle message
        if 'message' in update:
            message = update['message']
            chat_id = str(message['chat']['id'])
            text = message.get('text', '')
            
            # Process commands
            if text == '/start':
                handle_start(chat_id)
            elif text == '/menu':
                handle_menu(chat_id)
            elif text == '/buy':
                handle_buy(chat_id)
            elif text == '/top':
                handle_top(chat_id)
            elif text.startswith('/search'):
                symbol = text.replace('/search', '').strip().upper()
                handle_search(chat_id, symbol)
            elif text.startswith('/add'):
                symbol = text.replace('/add', '').strip().upper()
                handle_add(chat_id, symbol)
            elif text == '/watchlist':
                handle_watchlist(chat_id)
            elif text.startswith('/key'):
                key = text.replace('/key', '').strip().upper()
                handle_key(chat_id, key)
            elif text == '/status':
                handle_status(chat_id)
            elif text == '/help':
                handle_help(chat_id)
            else:
                send_telegram_message(chat_id, "❌ Unknown command. Use /help")
        
        # Handle callback queries (button clicks)
        elif 'callback_query' in update:
            callback = update['callback_query']
            chat_id = str(callback['message']['chat']['id'])
            data = callback['data']
            
            # Answer callback
            requests.post(f"{BOT_API_URL}/answerCallbackQuery", 
                         json={'callback_query_id': callback['id']})
            
            handle_callback(chat_id, data)
        
        return jsonify({'status': 'ok'}), 200
        
    except Exception as e:
        print(f"Webhook error: {e}")
        return jsonify({'status': 'error'}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint for Render"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()}), 200

@app.route('/', methods=['GET'])
def index():
    """Root endpoint"""
    return jsonify({'status': 'PSX Signal Bot is running', 'version': '1.0'}), 200

# ========== COMMAND HANDLERS ==========
def handle_start(chat_id):
    has_access, key_type, expiry = check_access(chat_id)
    
    if not has_access:
        send_telegram_message(chat_id, 
            "🔒 <b>PSX SIGNAL BOT</b>\n\n"
            "Access required. Use:\n<code>/key PSX2024_01</code>\n\n"
            "Available keys: PSX2024_01 to PSX2024_10",
            parse_mode='HTML')
        return
    
    remaining = get_remaining_time(chat_id)
    welcome_msg = f"""
🤖 <b>PSX SIGNAL BOT - LIVE</b>

✅ Active: {key_type}
⏰ {remaining}

📌 Commands:
/menu - Main menu
/buy - BUY signals
/top - Top picks
/search SYM - Search stock
/add SYM - Add to watchlist
/watchlist - View
/status - Check access
"""
    send_telegram_message(chat_id, welcome_msg, reply_markup=create_main_keyboard())

def handle_menu(chat_id):
    send_telegram_message(chat_id, "📊 Main Menu:", reply_markup=create_main_keyboard())

def handle_buy(chat_id):
    send_telegram_message(chat_id, "🟢 Fetching BUY signals...")
    buy_signals = get_all_buy_signals()
    message = format_buy_list_message(buy_signals)
    send_telegram_message(chat_id, message)

def handle_top(chat_id):
    send_telegram_message(chat_id, "🔥 Fetching top picks...")
    top_buys = get_top_buy_signals(10)
    
    if not top_buys:
        send_telegram_message(chat_id, "No strong BUY signals.")
        return
    
    message = "🔥 <b>TOP BUY PICKS</b> 🔥\n\n"
    for i, (symbol, data) in enumerate(top_buys.items(), 1):
        message += f"{i}. <b>{symbol}</b> - {data['signal']}\n"
        message += f"   💰 Rs.{data['price']:.2f} | SL: Rs.{data['stop_loss']:.2f}\n\n"
    send_telegram_message(chat_id, message)

def handle_search(chat_id, symbol):
    if not symbol:
        send_telegram_message(chat_id, "Usage: /search HUBC")
        return
    
    if symbol not in PSX_NAMES:
        send_telegram_message(chat_id, f"❌ '{symbol}' not found!")
        return
    
    send_telegram_message(chat_id, f"📊 Analyzing {symbol}...")
    signal = get_signal_fast(symbol)
    if signal:
        send_telegram_message(chat_id, format_signal_message(signal))
    else:
        send_telegram_message(chat_id, f"❌ No data for {symbol}")

def handle_add(chat_id, symbol):
    if not symbol:
        send_telegram_message(chat_id, "Usage: /add HUBC")
        return
    
    if symbol not in PSX_NAMES:
        send_telegram_message(chat_id, f"❌ '{symbol}' not found!")
        return
    
    if chat_id not in user_watchlists:
        user_watchlists[chat_id] = []
    
    if symbol in user_watchlists[chat_id]:
        send_telegram_message(chat_id, f"⚠️ {symbol} already in watchlist!")
    else:
        user_watchlists[chat_id].append(symbol)
        send_telegram_message(chat_id, f"✅ {symbol} added to watchlist!")

def handle_watchlist(chat_id):
    watchlist = user_watchlists.get(chat_id, [])
    
    if not watchlist:
        send_telegram_message(chat_id, "📭 Watchlist empty! Use /add")
        return
    
    message = "📋 <b>YOUR WATCHLIST</b>\n\n"
    for symbol in watchlist:
        signal = get_signal_fast(symbol)
        if signal:
            message += f"<b>{symbol}</b>: {signal['signal']}\n"
            message += f"   💰 Rs.{signal['price']:.2f}\n\n"
    send_telegram_message(chat_id, message)

def handle_key(chat_id, key):
    if not key:
        has_access, key_type, expiry = check_access(chat_id)
        if has_access:
            remaining = get_remaining_time(chat_id)
            send_telegram_message(chat_id, f"🔓 Active: {key_type}\n⏰ {remaining}")
        else:
            send_telegram_message(chat_id, "🔒 No access. Use: /key PSX2024_01")
        return
    
    success, msg = activate_key(chat_id, key)
    send_telegram_message(chat_id, msg)

def handle_status(chat_id):
    has_access, key_type, expiry = check_access(chat_id)
    
    if has_access:
        send_telegram_message(chat_id, f"✅ Active: {key_type}\n⏰ {get_remaining_time(chat_id)}")
    else:
        send_telegram_message(chat_id, "❌ No active access. Use /key")

def handle_help(chat_id):
    help_msg = """
📚 <b>HELP</b>

<b>Signals:</b>
🔥🔥🔥 STRONG - Aggressive Buy
🔥🔥 MODERATE - Buy on dips
🔥 WEAK - Watch closely
⭐ CAUTIOUS - Wait

<b>Commands:</b>
/menu - Main menu
/buy - BUY signals
/top - Top picks
/search SYM - Search
/add SYM - Add to watchlist
/watchlist - View
/key KEY - Activate
/status - Check

<b>Admin:</b>
/genkey 7 NAME - New key
/delkey NAME - Delete
/listkeys - List
/users - Active users
"""
    send_telegram_message(chat_id, help_msg)

def handle_callback(chat_id, data):
    """Handle button callbacks"""
    if data == "main_menu":
        send_telegram_message(chat_id, "📊 Main Menu:", reply_markup=create_main_keyboard())
    
    elif data == "all_stocks":
        send_telegram_message(chat_id, f"📊 {len(ALL_SYMBOLS)} stocks available.\nUse /search SYMBOL")
    
    elif data == "sector_menu":
        sector_list = "\n".join([f"• {s}" for s in SECTORS.keys()])
        send_telegram_message(chat_id, f"📂 Sectors:\n{sector_list}\n\nUse /search SYMBOL")
    
    elif data == "buy_signals":
        buys = get_all_buy_signals()
        send_telegram_message(chat_id, format_buy_list_message(buys))
    
    elif data == "top_buy":
        tops = get_top_buy_signals(10)
        if tops:
            msg = "🔥 TOP BUY PICKS 🔥\n\n"
            for i, (s, d) in enumerate(tops.items(), 1):
                msg += f"{i}. {s}: {d['signal']} @ Rs.{d['price']:.2f}\n"
            send_telegram_message(chat_id, msg)
        else:
            send_telegram_message(chat_id, "No strong signals.")
    
    elif data == "search_stock":
        send_telegram_message(chat_id, "🔍 Send /search SYMBOL")
    
    elif data == "show_watchlist":
        handle_watchlist(chat_id)
    
    elif data == "help_menu":
        handle_help(chat_id)
    
    elif data == "bot_controls":
        send_telegram_message(chat_id, "🤖 Bot is running on Render cloud.\n24/7 active!")

# ========== MAIN ==========
if __name__ == "__main__":
    # Set webhook on startup
    port = int(os.environ.get("PORT", 5000))
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "")
    
    if render_url:
        webhook_url = f"{render_url}/webhook"
        response = requests.post(f"{BOT_API_URL}/setWebhook", json={'url': webhook_url})
        print(f"Webhook set: {response.json()}")
    
    print(f"Starting Flask server on port {port}")
    app.run(host='0.0.0.0', port=port)