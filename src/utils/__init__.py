import re
from urllib.parse import urlparse


from engine.helper import sizeof_fmt

import time
import psutil

def get_system_stats() -> dict:
    """Get system resource usage statistics."""
    def safe(func, *args):
        try:
            return func(*args)
        except Exception:
            return None

    cpu_usage = safe(psutil.cpu_percent)
    disk_usage = safe(psutil.disk_usage, "/")
    swap = safe(psutil.swap_memory)
    memory = safe(psutil.virtual_memory)
    net_io = safe(psutil.net_io_counters)
    boot_time = safe(psutil.boot_time)

    # Cores
    try:
        p_cores = psutil.cpu_count(logical=False) or "N/A"
        t_cores = psutil.cpu_count(logical=True) or "N/A"
    except Exception:
        p_cores = t_cores = "N/A"

    return {
        "cpu_usage": f"{cpu_usage}%" if cpu_usage is not None else "N/A",
        "disk": disk_usage,
        "swap": swap,
        "memory": memory,
        "net_io": net_io,
        "boot_time": boot_time,
        "p_cores": p_cores,
        "t_cores": t_cores,
    }


def format_system_stats(bot_start_time=None) -> tuple[str, str]:
    """
    Format system stats into strings.
    Returns: (owner_stats_str, user_stats_str)
    """
    stats = get_system_stats()
    
    # Disk
    if stats["disk"]:
        total, used, free, disk_percent = stats["disk"]
        total_str = sizeof_fmt(total)
        used_str = sizeof_fmt(used)
        free_str = sizeof_fmt(free)
        disk_percent_str = f"{disk_percent}%"
    else:
        total_str = used_str = free_str = disk_percent_str = "N/A"

    # Memory
    if stats["memory"]:
        mem_total = sizeof_fmt(stats["memory"].total)
        mem_free = sizeof_fmt(stats["memory"].available)
        mem_used = sizeof_fmt(stats["memory"].used)
        mem_percent = f"{stats['memory'].percent}%"
    else:
        mem_total = mem_free = mem_used = mem_percent = "N/A"

    # Swap
    if stats["swap"]:
        swap_total = sizeof_fmt(stats["swap"].total)
        swap_percent = f"{stats['swap'].percent}%"
    else:
        swap_total = swap_percent = "N/A"

    # Net IO
    if stats["net_io"]:
        sent = sizeof_fmt(stats["net_io"].bytes_sent)
        recv = sizeof_fmt(stats["net_io"].bytes_recv)
    else:
        sent = recv = "N/A"

    # Uptime
    bot_uptime = timeof_fmt(time.time() - bot_start_time) if bot_start_time else "N/A"
    os_uptime = timeof_fmt(time.time() - stats["boot_time"]) if stats["boot_time"] else "N/A"

    # Base top info
    base_info = (
        f"<b>╭🖥️ **استخدام المعالج »**</b>  __{stats['cpu_usage']}__\n"
        f"<b>├💾 **استخدام الذاكرة »**</b>  __{mem_percent}__\n"
        f"<b>╰🗃️ **استخدام القرص »**</b>  __{disk_percent_str}__\n\n"
        f"<b>╭📤الرفع:</b> {sent}\n"
        f"<b>╰📥التنزيل:</b> {recv}\n\n\n"
        f"<b>إجمالي الذاكرة:</b> {mem_total}\n"
        f"<b>الذاكرة المتاحة:</b> {mem_free}\n"
        f"<b>الذاكرة المستخدمة:</b> {mem_used}\n"
    )

    owner_stats = (
        "\n\n⌬─────「 الإحصائيات 」─────⌬\n\n" +
        base_info +
        f"<b>إجمالي SWAP:</b> {swap_total} | <b>استخدام SWAP:</b> {swap_percent}\n\n"
        f"<b>إجمالي مساحة القرص:</b> {total_str}\n"
        f"<b>المستخدم:</b> {used_str} | <b>المتاح:</b> {free_str}\n\n"
        f"<b>الأنوية الفعلية:</b> {stats['p_cores']}\n"
        f"<b>إجمالي الأنوية:</b> {stats['t_cores']}\n\n"
        f"<b>🤖مدة تشغيل البوت:</b> {bot_uptime}\n"
        f"<b>⏲️مدة تشغيل النظام:</b> {os_uptime}\n"
    )

    user_stats = (
        "\n\n⌬─────「 الإحصائيات 」─────⌬\n\n" +
        base_info +
        f"<b>إجمالي مساحة القرص:</b> {total_str}\n"
        f"<b>المستخدم:</b> {used_str} | <b>المتاح:</b> {free_str}\n\n"
        f"<b>🤖مدة تشغيل البوت:</b> {bot_uptime}\n"
    )

    return owner_stats, user_stats

def timeof_fmt(seconds: int | float):
    periods = [("d", 86400), ("h", 3600), ("m", 60), ("s", 1)]
    result = ""
    for period_name, period_seconds in periods:
        if seconds >= period_seconds:
            period_value, seconds = divmod(seconds, period_seconds)
            result += f"{int(period_value)}{period_name}"
    return result


def is_youtube(url: str) -> bool:
    try:
        if not url or not isinstance(url, str):
            return False

        parsed = urlparse(url)
        return parsed.netloc.lower() in {'youtube.com', 'www.youtube.com', 'youtu.be', 'music.youtube.com'}

    except Exception:
        return False


def is_dailymotion(url: str) -> bool:
    try:
        if not url or not isinstance(url, str):
            return False

        parsed = urlparse(url)
        return parsed.netloc.lower() in {'dailymotion.com', 'www.dailymotion.com', 'dai.ly'}

    except Exception:
        return False



def extract_url_and_name(message_text):
    # Regular expression to match the URL
    url_pattern = r"(https?://[^\s]+)"
    # Regular expression to match the new name after '-n'
    name_pattern = r"-n\s+(.+)$"

    # Find the URL in the message_text
    url_match = re.search(url_pattern, message_text)
    url = url_match.group(0) if url_match else None

    # Find the new name in the message_text
    name_match = re.search(name_pattern, message_text)
    new_name = name_match.group(1) if name_match else None

    return url, new_name

