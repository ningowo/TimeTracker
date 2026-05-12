# TimeTracker

个人时间追踪工具，自动记录桌面活动并生成分析报告。

## 功能

- **自动追踪**：每5分钟记录当前活跃应用和窗口标题
- **屏幕截图**：保存当前屏幕状态
- **智能分析**：识别浏览器标签页、应用分类
- **定时报告**：每2小时简报 + 每日深度分析

## 项目结构

```
QoderWork/
├── src/                    # 源代码
│   ├── time_tracker_v2.py  # 追踪主程序
│   └── analyze_time.py     # 分析脚本
├── data/                   # 运行时数据（不提交到Git）
│   ├── time_data.json      # 追踪记录
│   ├── screenshots/        # 屏幕截图
│   ├── reports/            # 分析报告
│   └── logs/               # 运行日志
├── docs/                   # 设计文档
└── .gitignore
```

## 使用

### 手动运行

```bash
# 记录当前活动
python3 src/time_tracker_v2.py

# 分析今天数据
python3 src/analyze_time.py

# 分析昨天数据
python3 src/analyze_time.py yesterday

# 分析过去2小时
python3 src/analyze_time.py last2h

# 每日深度分析
python3 src/analyze_time.py daily
```

### 自动运行（crontab）

```bash
# 每5分钟记录
*/5 * * * * python3 /path/to/src/time_tracker_v2.py

# 每2小时分析
0 */2 * * * python3 /path/to/src/analyze_time.py last2h --notify

# 每日9:40生成报告
40 9 * * * python3 /path/to/src/analyze_time.py daily --notify
```

## 应用分类

| 分类 | 包含应用 |
|------|---------|
| 会议 | 钉钉会议、腾讯会议、Zoom、Teams |
| 沟通答疑 | 钉钉、微信、Slack、Telegram |
| 深度工作 | IntelliJ、VS Code、Terminal、Xcode |
| 文档知识 | 语雀、Notion、Obsidian、Typora |
| 信息浏览 | Chrome、Safari、Firefox、Edge |
| 辅助工具 | Snipaste、Finder、预览 |

## 数据存储

- 原始数据：`data/time_data.json`
- 截图：`data/screenshots/YY-MM-DD/HH-MM.png`
- 每日报告：`data/reports/daily_report_YYMMDD.txt`

## 依赖

- Python 3.8+
- macOS（使用 `lsappinfo` 和 `osascript`）
- terminal-notifier（可选，用于推送通知）

## 安装通知工具

```bash
brew install terminal-notifier
```
