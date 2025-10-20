# 🚀 Binance SL/TP Detection System - Testing Guide

## 📋 Prerequisites

1. **Binance Futures Account** with API access
2. **API Keys** with futures trading permissions
3. **Python Environment** (already set up)

## 🔧 Setup Steps

### 1. Configure API Keys
```bash
# Copy the example environment file
copy env_example.txt .env

# Edit .env file with your actual API keys
# BINANCE_API_KEY=your_actual_api_key_here
# BINANCE_SECRET_KEY=your_actual_secret_key_here
```

### 2. Install Dependencies
```bash
# Activate virtual environment
venv\Scripts\activate

# Install required packages (if not already installed)
pip install aiohttp websockets python-dotenv plyer
```

## 🧪 Testing Methods

### Method 1: Real-Time Testing (Recommended)
```bash
# Run the complete system
python run_system.py
```

This will start:
- 🔌 WebSocket listener (connects to Binance)
- 🖥️ Popup UI (shows notifications)
- 📊 Database tracking (stores positions/orders)

### Method 2: Connection Test Only
```bash
# Test API connection and system status
python test_real_time.py
```

### Method 3: Individual Components
```bash
# Run listener only
python listener.py

# Run UI only (in separate terminal)
python ui.py
```

## 📈 How to Test with Real Trading

### Step 1: Start the System
```bash
python run_system.py
```

### Step 2: Place a Test Trade
1. Open Binance Futures in your browser
2. Go to BTCUSDT trading pair
3. Place a **small test trade** (e.g., 0.001 BTC)
4. **Important**: Set both Stop Loss AND Take Profit orders

### Step 3: Monitor the Console
You should see output like:
```
📈 New position opened: 1
📋 STOP_LOSS order tracked
📋 TAKE_PROFIT order tracked
```

### Step 4: Trigger SL or TP
- **To test Stop Loss**: Move price below your SL level
- **To test Take Profit**: Move price above your TP level
- You should see: `🛑 SL triggered` or `🚀 TP triggered`
- **Popup notification** will appear on your screen

## 🔍 What to Look For

### ✅ Success Indicators
- Console shows "WebSocket connected"
- Position tracking messages appear
- SL/TP orders are correctly identified
- Popup notifications work
- Database stores all data

### ❌ Common Issues
- **"API connection failed"**: Check your .env file and API keys
- **"No open positions"**: Make sure you placed a trade
- **No popups**: Check if notifications are enabled in Windows

## 📊 Database Verification

Check the database to see stored data:
```bash
# The system creates trading.db automatically
# You can view it with any SQLite browser
```

## 🎯 Test Scenarios

### Scenario 1: Long Position
1. **Buy** 0.001 BTC at market price
2. Set **Stop Loss** below entry price
3. Set **Take Profit** above entry price
4. Trigger either SL or TP
5. Verify correct detection

### Scenario 2: Short Position
1. **Sell** 0.001 BTC at market price
2. Set **Stop Loss** above entry price
3. Set **Take Profit** below entry price
4. Trigger either SL or TP
5. Verify correct detection

## 🛠️ Troubleshooting

### API Connection Issues
```bash
# Check your .env file
type .env

# Test API connection
python test_real_time.py
```

### Database Issues
```bash
# Delete and recreate database
del trading.db
python listener.py
```

### WebSocket Issues
- Check internet connection
- Verify API key permissions
- Check Binance server status

## 📝 Expected Output

### Normal Operation
```
🔌 Starting Binance WebSocket listener...
✅ WebSocket connected (gkDPe2PO…)
📈 New position opened: 1
📋 STOP_LOSS order tracked
📋 TAKE_PROFIT order tracked
🛑 SL triggered
```

### Popup Notifications
- **Stop Loss**: "Stop Loss Triggered 🛑"
- **Take Profit**: "Take Profit Triggered 💰"

## 🎉 Success Criteria

The system is working correctly when:
1. ✅ WebSocket connects to Binance
2. ✅ Positions are tracked automatically
3. ✅ SL/TP orders are identified correctly
4. ✅ Triggers are detected in real-time
5. ✅ Popup notifications appear
6. ✅ Database stores all events

## 🔄 Continuous Testing

For ongoing testing:
1. Keep the system running
2. Place small test trades regularly
3. Monitor console output
4. Verify popup notifications
5. Check database for stored events

## 📞 Support

If you encounter issues:
1. Check the console output for error messages
2. Verify your API keys and permissions
3. Ensure you have futures trading enabled
4. Check Windows notification settings for popups





