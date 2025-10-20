"""
Production Configuration Module for CO-TRADER
Handles environment detection and optimization settings
"""

import os
import sys
import logging
from pathlib import Path

class ProductionConfig:
    """Production configuration and optimization settings"""
    
    def __init__(self):
        self.is_production = self._detect_production_environment()
        self.setup_logging()
        self.setup_performance_optimizations()
    
    def _detect_production_environment(self) -> bool:
        """
        Detect if running in production (frozen executable) or development
        """
        # Check if running as frozen executable (PyInstaller)
        if getattr(sys, 'frozen', False):
            return True
        
        # Check for production environment variable
        if os.getenv('CO_TRADER_ENV', '').lower() == 'production':
            return True
        
        # Check if running from exe file
        if sys.executable.endswith('.exe') and 'python' not in sys.executable.lower():
            return True
            
        return False
    
    def setup_logging(self):
        """Configure logging based on environment"""
        if self.is_production:
            # Production: Minimal logging, only errors and critical
            log_level = logging.ERROR
            log_format = "%(levelname)s: %(message)s"
            
            # Create logs directory if it doesn't exist
            log_dir = Path.cwd() / "logs"
            log_dir.mkdir(exist_ok=True)
            
            # Configure file logging for production
            log_file = log_dir / "co_trader_errors.log"
            
            logging.basicConfig(
                level=log_level,
                format=log_format,
                handlers=[
                    logging.FileHandler(log_file, mode='a'),
                    # Only show critical errors in production
                    logging.StreamHandler(sys.stderr)
                ]
            )
            
            # Suppress verbose library logging
            logging.getLogger('matplotlib').setLevel(logging.ERROR)
            logging.getLogger('PIL').setLevel(logging.ERROR)
            logging.getLogger('urllib3').setLevel(logging.ERROR)
            logging.getLogger('requests').setLevel(logging.ERROR)
            
        else:
            # Development: Detailed logging
            log_level = logging.INFO
            log_format = "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
            
            logging.basicConfig(
                level=log_level,
                format=log_format,
                handlers=[logging.StreamHandler()]
            )
    
    def setup_performance_optimizations(self):
        """Apply performance optimizations"""
        if self.is_production:
            # Disable debug assertions
            if __debug__:
                import warnings
                warnings.filterwarnings('ignore')
            
            # Set matplotlib to use non-interactive backend
            try:
                import matplotlib
                matplotlib.use('Agg')  # Non-interactive backend
            except ImportError:
                pass
            
            # Optimize pandas settings
            try:
                import pandas as pd
                pd.set_option('mode.chained_assignment', None)  # Disable warnings
                pd.set_option('display.max_rows', 100)  # Limit display
            except ImportError:
                pass
    
    def get_config(self):
        """Get configuration dictionary"""
        return {
            'is_production': self.is_production,
            'log_level': logging.ERROR if self.is_production else logging.INFO,
            'enable_debug': not self.is_production,
            'enable_verbose_logging': not self.is_production,
            'optimize_memory': self.is_production,
            'cache_size': 100 if self.is_production else 50
        }

# Global configuration instance
config = ProductionConfig()

# Convenience functions
def is_production() -> bool:
    """Check if running in production mode"""
    return config.is_production

def get_logger(name: str) -> logging.Logger:
    """Get configured logger for the given name"""
    return logging.getLogger(name)

def log_error(message: str, exception: Exception = None):
    """Log error message with optional exception details"""
    logger = get_logger("CO-TRADER")
    if exception:
        logger.error(f"{message}: {str(exception)}")
    else:
        logger.error(message)

def log_info(message: str):
    """Log info message (only in development)"""
    if not is_production():
        logger = get_logger("CO-TRADER")
        logger.info(message)

def log_debug(message: str):
    """Log debug message (only in development)"""
    if not is_production():
        logger = get_logger("CO-TRADER")
        logger.debug(message)

# Performance monitoring decorator
def monitor_performance(func):
    """Decorator to monitor function performance in development"""
    import functools
    import time
    
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if not is_production():
            start_time = time.time()
            result = func(*args, **kwargs)
            end_time = time.time()
            log_debug(f"Function {func.__name__} took {end_time - start_time:.4f} seconds")
            return result
        else:
            return func(*args, **kwargs)
    
    return wrapper

# Memory optimization utilities
class MemoryOptimizer:
    """Memory optimization utilities for production"""
    
    @staticmethod
    def clear_matplotlib_cache():
        """Clear matplotlib font cache to save memory"""
        try:
            import matplotlib.pyplot as plt
            plt.close('all')
        except ImportError:
            pass
    
    @staticmethod
    def optimize_pandas_memory(df):
        """Optimize pandas DataFrame memory usage"""
        try:
            import pandas as pd
            import numpy as np
            
            for col in df.columns:
                col_type = df[col].dtype
                
                if col_type != 'object':
                    c_min = df[col].min()
                    c_max = df[col].max()
                    
                    if str(col_type)[:3] == 'int':
                        if c_min > np.iinfo(np.int8).min and c_max < np.iinfo(np.int8).max:
                            df[col] = df[col].astype(np.int8)
                        elif c_min > np.iinfo(np.int16).min and c_max < np.iinfo(np.int16).max:
                            df[col] = df[col].astype(np.int16)
                        elif c_min > np.iinfo(np.int32).min and c_max < np.iinfo(np.int32).max:
                            df[col] = df[col].astype(np.int32)
                    
                    elif str(col_type)[:5] == 'float':
                        if c_min > np.finfo(np.float32).min and c_max < np.finfo(np.float32).max:
                            df[col] = df[col].astype(np.float32)
                            
            return df
        except ImportError:
            return df
    
    @staticmethod
    def cleanup_temp_files():
        """Clean up temporary files"""
        import tempfile
        import shutil
        
        try:
            temp_dir = Path(tempfile.gettempdir()) / "co_trader_temp"
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass

# Initialize memory optimizer
memory_optimizer = MemoryOptimizer()

# Auto-cleanup on module import in production
if is_production():
    memory_optimizer.cleanup_temp_files()