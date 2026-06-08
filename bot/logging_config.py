import logging
import os

def setup_logging(log_filename="trading_bot.log"):
    """
    Configures logging to write all debug, info, warning, and error logs
    to a file, keeping the console output clean for the CLI UX.
    """
    logger = logging.getLogger("trading_bot")
    logger.setLevel(logging.DEBUG)
    
    # Prevent duplicate handlers
    if not logger.handlers:
        # Create file handler
        file_handler = logging.FileHandler(log_filename, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        
        # Format: timestamp [LEVEL] filename:line_num - message
        formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] (%(filename)s:%(lineno)d) - %(message)s'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # Disable propagation so root logger doesn't print to console
        logger.propagate = False
        
    return logger

# Get default logger instance
logger = logging.getLogger("trading_bot")
