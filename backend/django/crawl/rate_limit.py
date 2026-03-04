"""
Rate limiting utilities for preventing abuse.
Uses Redis to track attempts by IP address.
"""
import logging
from django.core.cache import cache
from django.core.mail import mail_admins
from django.conf import settings

logger = logging.getLogger(__name__)

# Configuration
SIGNUP_MAX_ATTEMPTS = 3
SIGNUP_TIME_WINDOW = 3600  # 1 hour in seconds
ALERT_THRESHOLD = 10  # Send admin alert after 10 blocks in 1 hour


def get_client_ip(request):
    """
    Extract client IP address from request.
    Handles proxies and load balancers correctly.
    """
    # Check for proxy headers first (e.g., Nginx, Cloudflare)
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        # X-Forwarded-For can be: "client, proxy1, proxy2"
        # Take the first IP (actual client)
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        # Direct connection
        ip = request.META.get('REMOTE_ADDR')
    
    return ip


def check_rate_limit(request, action='signup'):
    """
    Check if IP has exceeded rate limit for given action.
    
    Args:
        request: Django request object
        action: Type of action ('signup', 'login', etc.)
    
    Returns:
        tuple: (is_allowed: bool, attempts_left: int, reset_time: int)
    """
    ip = get_client_ip(request)
    cache_key = f'{action}_attempts:{ip}'
    
    # Get current attempt count
    attempts = cache.get(cache_key, 0)
    
    if attempts >= SIGNUP_MAX_ATTEMPTS:
        # Rate limit exceeded
        logger.warning(f'[RATE_LIMIT] IP {ip} blocked for {action} (attempt {attempts + 1}/{SIGNUP_MAX_ATTEMPTS})')
        
        # Track total blocks for admin alerting
        _track_rate_limit_block(ip, action)
        
        # Calculate time until reset
        ttl = SIGNUP_TIME_WINDOW
        
        return False, 0, ttl
    
    # Within limits
    attempts_left = SIGNUP_MAX_ATTEMPTS - attempts - 1
    return True, attempts_left, SIGNUP_TIME_WINDOW


def increment_rate_limit(request, action='signup'):
    """
    Increment rate limit counter for IP.
    Call this AFTER successful validation but BEFORE processing.
    """
    ip = get_client_ip(request)
    cache_key = f'{action}_attempts:{ip}'
    
    # Get current count
    attempts = cache.get(cache_key, 0)
    
    # Increment
    new_count = attempts + 1
    cache.set(cache_key, new_count, SIGNUP_TIME_WINDOW)
    
    logger.info(f'[RATE_LIMIT] IP {ip} {action} attempt {new_count}/{SIGNUP_MAX_ATTEMPTS}')
    
    return new_count


def _track_rate_limit_block(ip, action):
    """
    Track rate limit blocks for admin alerting.
    Sends email if too many blocks occur.
    """
    alert_key = f'rate_limit_blocks:{action}'
    
    # Get current block count in last hour
    blocks = cache.get(alert_key, 0)
    blocks += 1
    cache.set(alert_key, blocks, 3600)  # Track for 1 hour
    
    # Send alert if threshold exceeded
    if blocks == ALERT_THRESHOLD:
        subject = f'[SiteIntel] High Rate Limit Activity Detected'
        message = f"""
High rate limiting activity detected:

Action: {action}
Blocks in last hour: {blocks}
Latest blocked IP: {ip}

This may indicate:
- Bot attack
- Brute force attempt
- Legitimate traffic spike

Review logs for details.
        """
        
        try:
            mail_admins(subject, message, fail_silently=True)
            logger.warning(f'[ALERT] Sent admin alert for high {action} rate limit blocks')
        except Exception as e:
            logger.error(f'[ALERT] Failed to send admin email: {e}')


def check_honeypot(request, field_name='website'):
    """
    Check if honeypot field was filled (indicates bot).
    
    Args:
        request: Django request object
        field_name: Name of honeypot field
    
    Returns:
        bool: True if bot detected (honeypot filled), False if human
    """
    honeypot_value = request.POST.get(field_name, '').strip()
    
    if honeypot_value:
        ip = get_client_ip(request)
        logger.warning(f'[HONEYPOT] Bot detected from IP {ip}: filled "{field_name}" with "{honeypot_value}"')
        return True
    
    return False


def format_time_remaining(seconds):
    """
    Convert seconds to human-readable time.
    
    Examples:
        45 -> "45 seconds"
        90 -> "2 minutes"
        3700 -> "1 hour"
    """
    if seconds < 60:
        return f"{seconds} seconds"
    elif seconds < 3600:
        minutes = seconds // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        if minutes > 0:
            return f"{hours} hour{'s' if hours != 1 else ''} and {minutes} minute{'s' if minutes != 1 else ''}"
        return f"{hours} hour{'s' if hours != 1 else ''}"