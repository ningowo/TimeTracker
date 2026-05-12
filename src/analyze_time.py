#!/usr/bin/env python3
"""
桌面时间报告 - 统计分析脚本
用法:
  python3 analyze_time.py              # 分析今天的数据
  python3 analyze_time.py yesterday    # 分析昨天的数据
  python3 analyze_time.py last2h       # 分析过去2小时的数据
  python3 analyze_time.py daily        # 每日深度分析（含建议和对比）
  python3 analyze_time.py --notify     # 加上此参数推送通知
"""

import json
import re
import sys
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path("/Users/huaihu/QoderWork")
DATA_DIR = BASE_DIR / "data"
DATA_FILE = DATA_DIR / "time_data.json"
REPORT_FILE = DATA_DIR / "reports" / "daily_report.txt"

# 零宽/不可见Unicode字符的正则（钉钉文档等会在标题中嵌入这类水印字符）
_INVISIBLE_RE = re.compile(
    '[\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\u00ad\u034f\u180e]'
)

def strip_invisible(text):
    """移除零宽/不可见Unicode字符"""
    return _INVISIBLE_RE.sub('', text).strip() if text else text


def fmt_hours(h):
    """格式化小时数为小时或分钟"""
    if h >= 1:
        return f'{h:.1f}小时'
    elif h > 0:
        return f'{round(h * 60)}分钟'
    else:
        return '0分钟'


def fmt_h(h):
    """格式化小时数为缩写格式"""
    if h >= 1:
        return f'{h:.1f}h'
    elif h > 0:
        return f'{round(h * 60)}min'
    else:
        return '0min'

# 报告文件目录
REPORT_DIR_DAILY = DATA_DIR / "reports" / "daily"
REPORT_DIR_2H = DATA_DIR / "reports" / "2h"

# 应用分类规则
APP_CATEGORIES = {
    '会议': ['钉钉会议', '腾讯会议', 'zoom', 'teams', 'meet'],
    '沟通答疑': ['阿里钉', '钉钉', '微信', 'slack', 'telegram'],
    '深度工作': ['intellij', 'idea', 'vscode', 'code', 'qoder', 'qoderwork', 'xcode', 'terminal', 'iterm'],
    '文档知识': ['阿里语雀', '语雀', 'notion', 'obsidian', 'typora', 'pages', 'word'],
    '信息浏览': ['chrome', 'safari', 'firefox', 'edge', 'arc'],
    '辅助工具': ['snipaste', 'snip', 'finder', '预览', 'preview'],
}

def categorize_app(app_name):
    """将应用归类"""
    name_lower = app_name.lower().strip('"')
    for category, keywords in APP_CATEGORIES.items():
        for kw in keywords:
            if kw in name_lower:
                return category
    return '其他'

def get_time_period(hour):
    """根据小时数判断时间段"""
    if 5 <= hour < 12:
        return "上午"
    elif 12 <= hour < 18:
        return "下午"
    else:
        return "晚上"

def send_notification(title, message, open_report=True, report_path=None):
    """发送 macOS 通知，并自动打开报告文件"""
    try:
        subprocess.run([
            '/opt/homebrew/bin/terminal-notifier',
            '-title', title,
            '-message', message,
            '-sound', 'default'
        ], capture_output=True, timeout=5)
    except Exception as e:
        print(f"通知发送失败: {e}")
    # 自动打开报告文件
    if open_report and report_path:
        try:
            subprocess.run(['open', str(report_path)], capture_output=True, timeout=5)
        except Exception:
            pass

def parse_record_time(record):
    """从记录中解析时间"""
    ts = record.get('timestamp')
    if ts:
        try:
            return datetime.fromisoformat(ts)
        except:
            pass
    screenshot = record.get('screenshot', '')
    if screenshot:
        try:
            parts = screenshot.split('/')
            date_part = parts[-2]
            time_part = parts[-1].replace('.png', '')
            return datetime.strptime(f'{date_part} {time_part}', '%y-%m-%d %H-%M')
        except:
            pass
    return None

def enrich_periods(records):
    """为记录填充时间段"""
    for r in records:
        if 'period' not in r:
            screenshot = r.get('screenshot', '')
            if screenshot:
                time_str = screenshot.split('/')[-1].replace('.png', '')
                try:
                    hour = int(time_str.split('-')[0])
                    r['period'] = get_time_period(hour)
                except:
                    r['period'] = '未知'

def get_records_by_date(data, target_date):
    """按日期筛选记录"""
    date_str = target_date.strftime("%y-%m-%d")
    return [r for r in data if date_str in r.get('screenshot', '')]

def compute_category_stats(records):
    """计算分类统计"""
    cat_counts = Counter()
    for r in records:
        cat = categorize_app(r.get('app', ''))
        cat_counts[cat] += 1
    return cat_counts

def format_report(records, title, notify=False, report_path=None):
    """通用报告生成（用于 last2h 和普通日期查看）"""
    if not records:
        print("该时段暂无数据")
        return

    enrich_periods(records)

    total_hours = len(records) * 5 / 60
    lines = []
    lines.append(f'📊 {title}')
    lines.append(f'总记录: {len(records)} 条')
    lines.append(f'总时长: {fmt_hours(total_hours)}')
    lines.append('')

    # 应用统计
    lines.append('【应用使用】')
    apps = Counter([r['app'] for r in records])
    summary_apps = []
    for app, count in apps.most_common():
        hours = count * 5 / 60
        pct = count / len(records) * 100
        lines.append(f'  {app}: {fmt_hours(hours)} ({pct:.1f}%)')
        if len(summary_apps) < 3:
            summary_apps.append(f'{app} {fmt_h(hours)}')
    lines.append('')

    # 浏览器标签页统计
    browser_records = [r for r in records if r.get('window_title') and any(x in r['app'].lower() for x in ['chrome', 'safari', 'firefox', 'edge'])]
    if browser_records:
        lines.append('【浏览器活动】')
        tabs = Counter([strip_invisible(r['window_title']) for r in browser_records if r['window_title']])
        for tab, count in tabs.most_common(10):
            hours = count * 5 / 60
            lines.append(f'  {tab[:50]}: {fmt_hours(hours)}')
        lines.append('')

    # 活动时间线
    lines.append('【活动时间线】')
    for r in records[-10:]:
        time_label = r['screenshot'].split('/')[-1].replace('.png', '') if r.get('screenshot') else 'unknown'
        period = r.get('period', '')
        app = r['app']
        t = strip_invisible(r.get('window_title', ''))
        if t:
            lines.append(f'  [{period}] {time_label} - {app}: {t[:40]}')
        else:
            lines.append(f'  [{period}] {time_label} - {app}')

    report = '\n'.join(lines)
    print(report)

    # 确定报告文件路径
    target_path = report_path if report_path else REPORT_FILE
    # 确保目录存在
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with open(target_path, 'w', encoding='utf-8') as f:
        f.write(report)

    if notify:
        # 收集窗口标题摘要（浏览器tab名、聊天对象等）
        details = []
        for r in records:
            wt = strip_invisible(r.get('window_title', ''))
            if wt:
                # 去掉应用名本身作为标题的情况
                app_clean = r.get('app', '').strip('"')
                if wt != app_clean:
                    details.append(wt[:30])
        # 去重保持顺序
        seen = set()
        unique_details = []
        for d in details:
            if d not in seen:
                seen.add(d)
                unique_details.append(d)
        detail_str = '、'.join(unique_details[:4])
        if detail_str:
            summary = f'总时长{fmt_hours(total_hours)} | {", ".join(summary_apps)}\n{detail_str}'
        else:
            summary = f'总时长{fmt_hours(total_hours)} | {", ".join(summary_apps)}\n点击查看详情'
        send_notification(title, summary, report_path=target_path)
        print('\n✅ 通知已推送')

def analyze_daily(notify=False):
    """每日深度分析：含分类统计、日对比、使用建议"""
    if not DATA_FILE.exists():
        print("暂无数据")
        return

    with open(DATA_FILE, 'r') as f:
        data = json.load(f)

    yesterday = datetime.now() - timedelta(days=1)
    day_before = datetime.now() - timedelta(days=2)
    display_date = yesterday.strftime("%-m月%-d日")

    y_records = get_records_by_date(data, yesterday)
    if not y_records:
        print(f"{display_date}暂无数据")
        return

    enrich_periods(y_records)
    db_records = get_records_by_date(data, day_before)
    enrich_periods(db_records)

    total_hours = len(y_records) * 5 / 60

    # 分类统计
    y_cats = compute_category_stats(y_records)
    cat_order = ['会议', '沟通答疑', '深度工作', '文档知识', '信息浏览', '辅助工具', '其他']

    # 前日对比
    db_cats = compute_category_stats(db_records) if db_records else None
    db_total = len(db_records) if db_records else 0

    lines = []
    lines.append(f'📊 桌面时间报告 · 每日分析 ({display_date})')
    lines.append(f'总时长: {fmt_hours(total_hours)}')
    if db_total:
        db_hours = db_total * 5 / 60
        diff = total_hours - db_hours
        arrow = '↑' if diff > 0 else '↓' if diff < 0 else '→'
        lines.append(f'对比前日: {arrow} {fmt_hours(abs(diff))} (前日 {fmt_hours(db_hours)})')
    lines.append('')

    # 核心指标：低价值 vs 高价值时间
    low_value = (y_cats.get('会议', 0) + y_cats.get('沟通答疑', 0)) * 5 / 60
    low_pct = low_value / total_hours * 100 if total_hours else 0
    high_value = (y_cats.get('深度工作', 0) + y_cats.get('文档知识', 0)) * 5 / 60
    high_pct = high_value / total_hours * 100 if total_hours else 0

    lines.append('═══ 核心指标 ═══')
    lines.append(f'  🔴 会议+沟通答疑: {fmt_hours(low_value)} ({low_pct:.0f}%)')
    lines.append(f'  🟢 深度工作+文档: {fmt_hours(high_value)} ({high_pct:.0f}%)')
    lines.append('')

    # 各分类详情
    lines.append('═══ 时间分类 ═══')
    for cat in cat_order:
        count = y_cats.get(cat, 0)
        if count == 0:
            continue
        hours = count * 5 / 60
        pct = count / len(y_records) * 100

        change_str = ''
        if db_cats and db_total:
            old_pct = db_cats.get(cat, 0) / db_total * 100
            diff_pct = pct - old_pct
            if abs(diff_pct) >= 5:
                arrow = '↑' if diff_pct > 0 else '↓'
                change_str = f'  {arrow}{abs(diff_pct):.0f}%'

        lines.append(f'  {cat}: {fmt_hours(hours)} ({pct:.0f}%){change_str}')
    lines.append('')

    # 应用明细
    lines.append('═══ 应用明细 ═══')
    apps = Counter([r['app'] for r in y_records])
    for app, count in apps.most_common():
        hours = count * 5 / 60
        pct = count / len(y_records) * 100
        lines.append(f'  {app}: {fmt_hours(hours)} ({pct:.0f}%)')
    lines.append('')

    # 时间段分布
    lines.append('═══ 时间段分布 ═══')
    period_stats = defaultdict(list)
    for r in y_records:
        period_stats[r.get('period', '未知')].append(r)
    for period in ['上午', '下午', '晚上']:
        if period in period_stats:
            precs = period_stats[period]
            ph = len(precs) * 5 / 60
            lines.append(f'  {period}: {fmt_hours(ph)}')
            pcats = compute_category_stats(precs)
            meeting_h = pcats.get('会议', 0) * 5 / 60
            comm_h = pcats.get('沟通答疑', 0) * 5 / 60
            if meeting_h > 0 or comm_h > 0:
                lines.append(f'    └ 其中 会议{fmt_h(meeting_h)} + 沟通答疑{fmt_h(comm_h)}')
    lines.append('')

    # 浏览器活动
    browser_records = [r for r in y_records if r.get('window_title') and any(x in r['app'].lower() for x in ['chrome', 'safari', 'firefox', 'edge'])]
    if browser_records:
        lines.append('═══ 浏览器活动 ═══')
        tabs = Counter([strip_invisible(r['window_title']) for r in browser_records if r['window_title']])
        for tab, count in tabs.most_common(8):
            hours = count * 5 / 60
            lines.append(f'  {tab[:50]}: {fmt_hours(hours)}')
        lines.append('')

    # 分析与建议
    lines.append('═══ 分析与建议 ═══')

    meeting_h = y_cats.get('会议', 0) * 5 / 60
    comm_h = y_cats.get('沟通答疑', 0) * 5 / 60

    if meeting_h >= 2:
        lines.append(f'  ⚠️  会议时间较长 ({fmt_hours(meeting_h)})，建议：')
        lines.append(f'     - 评估哪些会议可以用文档/异步沟通替代')
        lines.append(f'     - 尝试将会议控制在30分钟内')
    elif meeting_h >= 1:
        lines.append(f'  📌 会议占用 {fmt_hours(meeting_h)}，尚在合理范围')
    else:
        lines.append(f'  ✅ 会议时间控制良好 ({fmt_hours(meeting_h)})')

    if comm_h >= 2:
        lines.append(f'  ⚠️  沟通答疑时间较长 ({fmt_hours(comm_h)})，建议：')
        lines.append(f'     - 设置固定的"答疑时段"，集中处理消息')
        lines.append(f'     - 将常见问题整理成文档，减少重复回答')
    elif comm_h >= 1:
        lines.append(f'  📌 沟通答疑 {fmt_hours(comm_h)}，可以尝试进一步压缩')
    else:
        lines.append(f'  ✅ 沟通答疑时间不多 ({fmt_hours(comm_h)})')

    if high_pct < 30:
        lines.append(f'  ⚠️  深度工作占比偏低 ({high_pct:.0f}%)，大部分时间被碎片化消耗')
        lines.append(f'     - 建议上午预留2小时以上的完整时间块用于核心工作')
    elif high_pct >= 50:
        lines.append(f'  ✅ 深度工作占比不错 ({high_pct:.0f}%)，继续保持')
    else:
        lines.append(f'  📌 深度工作占比 {high_pct:.0f}%，有提升空间')

    # 前日变动
    if db_cats and db_total:
        lines.append('')
        lines.append('  📈 与前日对比变动较大项:')
        has_change = False
        for cat in cat_order:
            y_pct = y_cats.get(cat, 0) / len(y_records) * 100 if len(y_records) else 0
            db_pct = db_cats.get(cat, 0) / db_total * 100 if db_total else 0
            diff_pct = y_pct - db_pct
            if abs(diff_pct) >= 10:
                arrow = '↑' if diff_pct > 0 else '↓'
                y_h = y_cats.get(cat, 0) * 5 / 60
                db_h = db_cats.get(cat, 0) * 5 / 60
                lines.append(f'     {cat}: {fmt_h(db_h)} → {fmt_h(y_h)} ({arrow}{abs(diff_pct):.0f}%)')
                has_change = True
        if not has_change:
            lines.append(f'     各分类占比与前日基本持平')

    report = '\n'.join(lines)
    print(report)

    # 生成日报文件路径
    report_path = REPORT_DIR_DAILY / f"daily_{yesterday.strftime('%Y%m%d')}.txt"
    # 确保目录存在
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)

    if notify:
        summary = f'{display_date} | {fmt_hours(total_hours)}\n会议+沟通{fmt_h(low_value)}({low_pct:.0f}%) 深度工作{fmt_h(high_value)}({high_pct:.0f}%)\n点击查看详情'
        send_notification('桌面时间报告 · 每日分析', summary, report_path=report_path)
        print('\n✅ 通知已推送')

def analyze(mode='today', notify=False):
    """通用分析入口：根据 mode 筛选记录并生成报告
    mode: 'today' | 'yesterday' | 'last2h'
    """
    if not DATA_FILE.exists():
        print("暂无数据")
        return

    with open(DATA_FILE, 'r') as f:
        data = json.load(f)

    now = datetime.now()

    if mode == 'last2h':
        cutoff = now - timedelta(hours=2)
        records = [r for r in data if (rt := parse_record_time(r)) and rt >= cutoff]
        title = f'桌面时间报告 ({cutoff.strftime("%H:%M")}~{now.strftime("%H:%M")})'
        # 生成带时间戳的文件路径
        report_path = REPORT_DIR_2H / f"2h_{now.strftime('%Y%m%d_%H%M')}.txt"
        format_report(records, title, notify=notify, report_path=report_path)
    else:
        target = now - timedelta(days=1) if mode == 'yesterday' else now
        records = get_records_by_date(data, target)
        title = f'桌面时间报告 ({target.strftime("%-m月%-d日")})'
        # today/yesterday 模式使用临时报告文件（不覆盖日报）
        report_path = REPORT_DIR_2H / f"view_{target.strftime('%Y%m%d')}.txt"
        format_report(records, title, notify=notify, report_path=report_path)

if __name__ == "__main__":
    args = sys.argv[1:]
    notify = '--notify' in args

    if 'daily' in args:
        analyze_daily(notify=notify)
    elif 'last2h' in args:
        analyze(mode='last2h', notify=notify)
    elif 'yesterday' in args:
        analyze(mode='yesterday', notify=notify)
    else:
        analyze(mode='today', notify=notify)
