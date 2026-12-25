"""Download and resample Binance candles. No GUI code."""

import time
from datetime import datetime
from typing import Dict, List

import pandas as pd
import requests


def fetch_binance_data(symbol: str, interval: str, start_date: datetime, end_date: datetime) -> List[Dict]:
    """Fetch 1-minute data and aggregate to desired timeframe"""
    try:
        # Always fetch 1-minute data first
        start_time = int(start_date.timestamp() * 1000)
        end_time = int(end_date.timestamp() * 1000)

        print(f"Fetching 1-minute data for {symbol} from {start_date} to {end_date}")

        # Calculate how many 1-minute candles we need
        total_seconds = (end_time - start_time) / 1000
        total_1m_candles = int(total_seconds / 60)  # 60 seconds per 1-minute candle

        # Calculate number of API calls needed (1000 candles per call)
        limit = 1000
        num_calls = max(1, (total_1m_candles + limit - 1) // limit)

        print(f"Need {total_1m_candles} 1-minute candles in {num_calls} API calls...")

        # Divide the time range into chunks
        time_chunks = divide_time_range(start_time, end_time, num_calls)

        all_1m_data = []

        for i in range(len(time_chunks) - 1):
            chunk_start = time_chunks[i]
            chunk_end = time_chunks[i + 1]

            url = "https://api.binance.com/api/v3/klines"
            params = {
                "symbol": symbol,
                "interval": "1m",  # Always fetch 1-minute data
                "startTime": chunk_start,
                "endTime": chunk_end,
                "limit": limit,
            }

            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()

            chunk_data = response.json()

            # Convert to our format
            for kline in chunk_data:
                all_1m_data.append(
                    {
                        "openTime": kline[0],
                        "open": float(kline[1]),
                        "high": float(kline[2]),
                        "low": float(kline[3]),
                        "close": float(kline[4]),
                        "volume": float(kline[5]),
                        "closeTime": kline[6],
                        "quoteAssetVolume": float(kline[7]),
                        "trades": kline[8],
                        "takerBaseAssetVolume": float(kline[9]),
                        "takerQuoteAssetVolume": float(kline[10]),
                        "ignored": kline[11],
                    }
                )

            # Small delay to respect rate limits
            time.sleep(0.1)

        print(f"Fetched {len(all_1m_data)} 1-minute candles")

        return all_1m_data

    except Exception as e:
        print(f"Error fetching Binance data: {e}")
        return []


def divide_time_range(start_time: int, end_time: int, num_divisions: int) -> List[int]:
    """Divide time range into equal chunks"""
    if num_divisions <= 1:
        return [start_time, end_time]

    interval = (end_time - start_time) / num_divisions
    divisions = []

    for i in range(num_divisions + 1):
        divisions.append(int(start_time + interval * i))

    return divisions


def aggregate_timeframe(df: pd.DataFrame, target_tf: str) -> pd.DataFrame:
    """Aggregate 1-minute data to target timeframe"""
    try:
        # Define timeframe mapping
        tf_mapping = {
            "3m": "3min",
            "5m": "5min",
            "15m": "15min",
            "30m": "30min",
            "1h": "1h",
            "2h": "2h",
            "4h": "4h",
            "6h": "6h",
            "8h": "8h",
            "12h": "12h",
            "1d": "1D",
        }

        if target_tf not in tf_mapping:
            print(f"Unknown timeframe: {target_tf}, using 1m")
            return df

        freq = tf_mapping[target_tf]

        # Resample the data
        resampled = (
            df.resample(freq)
            .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
            .dropna()
        )

        return resampled

    except Exception as e:
        print(f"Error aggregating timeframe: {e}")
        return df
