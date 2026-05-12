#!/usr/bin/env python3
"""
时间追踪系统 V2 - 记录活跃窗口信息
"""

import os
import re
import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path

# 零宽/不可见Unicode字符的正则（钉钉文档等会在标题中嵌入这类水印字符）
_INVISIBLE_RE = re.compile(
    '[\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\u00ad\u034f\u180e]'
)

def strip_invisible(text):
    """移除零宽/不可见Unicode字符"""
    return _INVISIBLE_RE.sub('', text).strip() if text else text

# 配置
BASE_DIR = Path("/Users/huaihu/QoderWork")
DATA_DIR = BASE_DIR / "data"
DATA_FILE = DATA_DIR / "time_data.json"

def get_active_app_name():
    """获取当前活跃应用名称"""
    # 方法1: 使用 lsappinfo
    try:
        result = subprocess.run(
            ['lsappinfo', 'front'],
            capture_output=True,
            text=True,
            timeout=3
        )
        if result.returncode == 0:
            output = result.stdout.strip()
            # 获取应用名称
            info_result = subprocess.run(
                ['lsappinfo', 'info', '-only', 'name', output],
                capture_output=True,
                text=True,
                timeout=3
            )
            if info_result.returncode == 0:
                # 解析 "LSDisplayName"="AppName"
                name_line = info_result.stdout.strip()
                if 'LSDisplayName' in name_line:
                    # 提取引号中的名称
                    start = name_line.find('"="') + 2
                    end = name_line.rfind('"')
                    if start > 1 and end > start:
                        return name_line[start:end]
    except Exception:
        pass

    return "Unknown"

def get_window_title():
    """获取当前窗口标题（适用于浏览器等）"""
    script = '''
    tell application "System Events"
        set frontApp to first application process whose frontmost is true
        tell frontApp
            try
                return name of front window
            on error
                return ""
            end try
        end tell
    end tell
    '''
    try:
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True,
            timeout=3
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return ""

def get_browser_tab_title(app_name):
    """获取浏览器当前标签页标题"""
    app_lower = app_name.lower()

    # Chrome
    if 'chrome' in app_lower and 'canary' not in app_lower:
        script = '''
        tell application "Google Chrome"
            try
                return title of active tab of front window
            on error
                return ""
            end try
        end tell
        '''
    # Chrome Canary
    elif 'canary' in app_lower:
        script = '''
        tell application "Google Chrome Canary"
            try
                return title of active tab of front window
            on error
                return ""
            end try
        end tell
        '''
    # Safari
    elif 'safari' in app_lower:
        script = '''
        tell application "Safari"
            try
                return name of front document
            on error
                return ""
            end try
        end tell
        '''
    # Firefox
    elif 'firefox' in app_lower:
        script = '''
        tell application "Firefox"
            try
                return name of front window
            on error
                return ""
            end try
        end tell
        '''
    # Edge
    elif 'edge' in app_lower:
        script = '''
        tell application "Microsoft Edge"
            try
                return title of active tab of front window
            on error
                return ""
            end try
        end tell
        '''
    else:
        return ""

    try:
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True,
            timeout=3
        )
        if result.returncode == 0:
            title = result.stdout.strip()
            # 移除常见的后缀，让标题更简洁
            suffixes = [' - Google Chrome', ' - Chrome', ' - Safari', ' - Firefox', ' - Microsoft Edge']
            for suffix in suffixes:
                if title.endswith(suffix):
                    title = title[:-len(suffix)]
            return strip_invisible(title)
    except Exception:
        pass
    return ""

def take_screenshot():
    """截取屏幕 - 按 日期/小时/分钟 组织"""
    now = datetime.now()
    # 新格式：26-03-24/21-07.png
    date_str = now.strftime("%y-%m-%d")
    time_str = now.strftime("%H-%M")

    # 创建文件夹结构：data/screenshots/YY-MM-DD/
    screenshot_dir = DATA_DIR / "screenshots" / date_str
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    # 文件名：HH-MM.png
    screenshot_path = screenshot_dir / f"{time_str}.png"

    # macOS 截屏
    cmd = ["/usr/sbin/screencapture", "-x", str(screenshot_path)]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        return screenshot_path
    except subprocess.CalledProcessError as e:
        print(f"截屏失败: {e}")
        return None

def get_time_period(hour):
    """根据小时数判断时间段：上午/下午/晚上"""
    if 5 <= hour < 12:
        return "上午"
    elif 12 <= hour < 18:
        return "下午"
    else:
        return "晚上"

def save_record(app_name, window_title, screenshot_path):
    """保存记录"""
    now = datetime.now()
    record = {
        "timestamp": now.isoformat(),
        "period": get_time_period(now.hour),
        "app": app_name,
        "window_title": window_title if window_title else None,
        "content_tags": [],
        "screenshot": str(screenshot_path) if screenshot_path else None
    }
    
    # 读取现有数据
    data = []
    if DATA_FILE.exists():
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = []
    
    data.append(record)
    
    # 保存
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    return record

# 忽略的应用列表（锁屏、登录界面等）
IGNORED_APPS = ['loginwindow', 'LockScreen', 'ScreenSaver']

def should_ignore(app_name):
    """检查是否应该忽略该应用"""
    app_lower = app_name.lower()
    for ignored in IGNORED_APPS:
        if ignored.lower() in app_lower:
            return True
    return False

def main():
    """主函数"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始记录...")

    # 1. 获取活跃应用
    app_name = get_active_app_name()
    print(f"活跃应用: {app_name}")

    # 2. 检查是否应该忽略
    if should_ignore(app_name):
        print(f"⏭️  忽略: {app_name} 是锁屏/登录界面")
        return

    # 3. 获取窗口/标签页标题
    window_title = ""
    if any(x in app_name.lower() for x in ['chrome', 'safari', 'firefox', 'edge']):
        window_title = get_browser_tab_title(app_name)
        if window_title:
            print(f"标签页: {window_title}")
    else:
        window_title = get_window_title()
        if window_title:
            print(f"窗口标题: {window_title}")

    # 4. 截屏
    screenshot_path = take_screenshot()
    if screenshot_path:
        print(f"截图已保存: {screenshot_path}")

    # 5. 保存记录
    record = save_record(app_name, window_title, screenshot_path)

    # 6. 不再发送通知

    print(f"\n✅ 记录完成: {app_name}")

if __name__ == "__main__":
    main()
